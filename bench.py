"""Run paired, fixed-horizon greedy repair. Only visible tests enter the loop."""
from core import ROOT,SIZES,MAX_TOKENS,SYSTEM,TASK_SHA,sha,jobs,tasks,extract,evaluate
from download import verified
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from importlib.metadata import version
import argparse,json,time,platform

def batch(model,tok,prompts,stop,compact=False):
    from mlx_lm.generate import BatchGenerator
    if not prompts:return []
    streams=[]
    for p in prompts:
        messages=[dict(role='system',content=SYSTEM),dict(role='user',content=p)]
        chat=tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
        streams.append(tok.encode(chat,add_special_tokens=False))
    gen=BatchGenerator(model,max_tokens=MAX_TOKENS,stop_tokens=stop,
                       completion_batch_size=16 if compact else 32,prefill_batch_size=2 if compact else 8,prefill_step_size=256 if compact else 512)
    if compact:
        import mlx.core as mx
        mx.set_wired_limit(5*1024**3)
    keys=gen.insert(streams)
    tokens={u:[] for u in keys}
    finishes={}
    try:
        last=-1
        while (rs:=gen.next()):
            for r in rs:
                tokens[r.uid].append(r.token)
                if r.finish_reason is not None:finishes[r.uid]=r.finish_reason
            if compact and len(finishes)!=last:
                last=len(finishes)
                print('Generated',last,'of',len(keys),flush=True)
    finally:
        gen.close()
    out=[]
    for u,inp in zip(keys,streams):
        ids=tokens[u]
        if finishes[u]=='stop':
            assert ids[-1] in stop
            ids=ids[:-1]
        answer=tok.decode(ids)
        out.append(dict(answer=answer,code=extract(answer),input_tokens=len(inp),
                        output_tokens=len(tokens[u]),finish=finishes[u]))
    return out

def run(size,weights,out,resume=False):
    import mlx.core as mx,mlx_lm
    ts=tasks()
    model_dir=weights/size
    manifest=json.loads((ROOT/'models.json').read_text())[size]
    for n,m in manifest['files'].items():assert verified(model_dir/n,m),n
    mx.random.seed(42)
    model,tok=mlx_lm.load(str(model_dir))
    stop=set(tok.eos_token_ids)|{tok.convert_tokens_to_ids('<|im_end|>'),tok.convert_tokens_to_ids('<|endoftext|>')}
    info=dict(size=size,model=manifest['id'],rev=manifest['sha'],tasks_sha256=TASK_SHA,
              device=mx.device_info()["device_name"],platform=platform.platform(),
              python=platform.python_version(),versions={k:version(k) for k in
              ["mlx","mlx-lm","transformers","tokenizers"]},max_tokens=MAX_TOKENS,
              temperature=0.0,seed=42,system=SYSTEM,stop=sorted(stop),rounds=[])
    print('Loaded',info,flush=True)
    out.mkdir(exist_ok=True,parents=True)
    cache={}
    first={}
    seen={}
    prev={}
    start_step=0
    if resume:
        # Restore only the previous three complete stages, before R3 of the 7B model.
        assert size=='7'
        from grade import readraw
        rows=readraw(out,size)
        info0=json.loads((out/(size+'.meta.json')).read_text())
        assert len(rows)==252 and len(info0['rounds'])==3
        assert all(info[k]==info0[k] for k in ['model','rev','stop','system','tasks_sha256','versions'])
        for row in rows:
            p=row['prompt']
            first.setdefault(p,row['uid'])
            cache[p]={k:row[k] for k in ['answer','code','input_tokens','output_tokens','finish']}
            if row['step']==2:prev[row['id'],row['arm']]=row
        assert len(prev)==108
        info['rounds']=info0['rounds']
        info['resumed_before_step']=3
        start_step=3
    with (out/(size+'.jsonl')).open('a' if resume else 'x',encoding='utf-8') as f, ThreadPoolExecutor(4) as pool:
        for step in range(start_step,4):
            start=time.monotonic()
            items=list(jobs(step,ts,prev))
            new=list(dict.fromkeys(p for _,_,p in items if p not in cache))
            print(size,'R',step,'distinct new prompts',len(new),flush=True)
            compact=size=='7' and step==3
            if compact:
                mx.clear_cache()
                mx.set_cache_limit(96*1024**2)
            results=batch(model,tok,new,stop,compact)
            cache.update(zip(new,results))
            for t,a,p in items:
                key=(t['id'],cache[p]['code'])
                if key not in seen:seen[key]=pool.submit(evaluate,t,key[1],'visible')
            prev={}
            for t,a,p in items:
                uid=f"{t['id']}-{a}{step}"
                key=(t['id'],cache[p]['code'])
                row=dict(uid=uid,size=size,id=t['id'],arm=a,step=step,prompt=p,
                         cached_from=first.get(p),**cache[p],visible=seen[key].result())
                first.setdefault(p,uid)
                prev[t['id'],a]=row
                f.write(json.dumps(row,ensure_ascii=False)+'\n')
            f.flush()
            stats=dict(step=step,prefill_batch=2 if compact else 8,completion_batch=16 if compact else 32,rows=len(items),generated=len(new),
                       output=sum(x['output_tokens'] for x in results),
                       input=sum(x['input_tokens'] for x in results),
                       seconds=round(time.monotonic()-start,3),peak=mx.get_peak_memory())
            info['rounds'].append(stats)
            (out/(size+'.meta.json')).write_text(json.dumps(info,indent=2)+'\n')
            print('Saved',size,stats,flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('size',choices=SIZES)
    ap.add_argument('weights',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--resume-7-r3',action='store_true')
    args=ap.parse_args()
    run(args.size,args.weights.resolve(),args.out.resolve(),args.resume_7_r3)
