"""Reconstruct every prompt, verify cache provenance, and independently grade code."""
from core import tasks,validate,sha,extract,evaluate,jobs,SIZES,ROOT,SYSTEM,TASK_SHA
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,json,csv

def writecsv(dest,rows):
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def readraw(folder,s):
    return [json.loads(line) for line in (folder/(s+'.jsonl')).read_text().splitlines()]

def check(s,ts,raw):
    a=readraw(raw,s)
    meta=json.loads((raw/(s+'.meta.json')).read_text())
    model=json.loads((ROOT/'models.json').read_text())[s]
    assert meta['rev']==model['sha'] and meta['model']==model['id']
    assert meta['system']==SYSTEM and meta['tasks_sha256']==TASK_SHA
    assert meta['temperature']==0 and meta['max_tokens']==256
    assert len(a)==len({v['uid'] for v in a})==360
    memo={}
    prev={}
    for step in range(4):
        cur={}
        group=[x for x in a if x['step']==step]
        expected=list(jobs(step,ts,prev))
        assert len(group)==len(expected)
        for v,(t,arm,p) in zip(group,expected):
            assert v['prompt']==p and v['size']==s and v['id']==t['id'] and v['arm']==arm
            assert v['uid']==f"{t['id']}-{arm}{step}" and v['code']==extract(v['answer'])
            assert 0<v['output_tokens']<=256 and v['finish'] in ('length','stop')
            if p in memo:
                other=memo[p]
                assert v['cached_from']==other['uid']
                for k in ['answer','code','visible','input_tokens','output_tokens','finish']:
                    assert v[k]==other[k]
            else:
                assert v['cached_from'] is None
                memo[p]=v
            cur[t['id'],arm]=v
        unique=[x for x in group if x['cached_from'] is None]
        r=meta['rounds'][step]
        assert r['generated']==len(unique) and r['rows']==len(group)
        assert r['output']==sum(v['output_tokens'] for v in unique)
        assert r['input']==sum(v['input_tokens'] for v in unique)
        prev=cur
    print(s,'validated all prompts,',len(memo),'distinct requests',flush=True)
    return a

def grade(s,raw,out):
    ts=tasks()
    table={t['id']:t for t in ts}
    rows=check(s,ts,raw)
    cache={}
    records=[]
    results=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for v in rows:
            for split in ('visible','hidden'):
                key=(v['id'],v['code'],split)
                if key not in cache:cache[key]=pool.submit(evaluate,table[key[0]],key[1],split)
        for v in rows:
            rec={k:v[k] for k in ['size','uid','id','arm','step','cached_from','finish','input_tokens','output_tokens']}
            for part in ('visible','hidden'):
                outcomes=cache[v['id'],v['code'],part].result()
                if part=='visible':
                    assert outcomes==v['visible'],(v['uid'],outcomes,v['visible'])
                rec[part]=sum(x['ok'] for x in outcomes)
                for ix,x in enumerate(outcomes,1):
                    results.append(dict(size=s,uid=v['uid'],split=part,case=ix,
                                        args=repr(x['args']),expected=repr(x['expected']),
                                        actual=x['actual'],ok=int(x['ok'])))
            records.append(rec)
    assert len(results)==5400
    out.mkdir(parents=True,exist_ok=True)
    writecsv(out/(s+'-cases.csv'),results)
    writecsv(out/(s+'-scores.csv'),records)
    print(s,'checked',len(cache)//2,'distinct task/code pairs,',len(results),'case records',flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--raw',type=Path,default=ROOT/'raw')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('sizes',nargs='*')
    args=ap.parse_args()
    validate()
    for s in args.sizes or SIZES:
        assert s in SIZES
        grade(s,args.raw,args.out)

