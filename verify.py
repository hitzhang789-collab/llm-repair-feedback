"""Standalone audit of archived results. Does not import MLX or execute candidate code."""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import product
from hashlib import sha256
from core import ROOT,tasks,SIZES,ARMS
from grade import check
from analyze import csvdata
import argparse, json, math

def verify(raw,results,sizes):
    ts=tasks()
    ids=[t['id'] for t in ts]
    refs={t['id']:t for t in ts}
    def file(name):return csvdata(results/(name+'.csv'))
    def ind(row,**kwargs):
        for k,v in kwargs.items():assert int(row[k])==v,(row,k,v)
    def get(name,**kwargs):
        chosen=[x for x in tables[name] if all(x[k]==str(v) for k,v in kwargs.items())]
        assert len(chosen)==1,(name,kwargs)
        return chosen[0]
    tables={n:file(n) for n in ['counts','summary','paired','policies','trajectories','categories','validity','common']}
    records=0; N=0; sets={}
    for s in sizes:
        rows=check(s,ts,raw)
        scores={x['uid']:x for x in file(s+'-scores')}
        by_id={x['uid']:x for x in rows}
        cases=file(s+'-cases')
        assert len(cases)==5400
        done=set()
        for c in cases:
            key=(c['uid'],c['split'],int(c['case'])-1)
            assert key not in done
            done.add(key)
            v=by_id[c['uid']];t=refs[v['id']]
            assert c['size']==s and key[1] in ['visible','hidden'] and key[2]>=0
            expected=t[key[1]][key[2]]
            assert c['args']==repr(expected['args']) and c['expected']==repr(expected['expected'])
            if key[1]=='visible':
                assert c['actual']==v['visible'][key[2]]['actual']
            assert int(c['ok'])==int(c['expected']==c['actual']),(key,c)
        assert len(done)==5400
        totals=Counter((x['uid'],x['split']) for x in cases if int(x['ok']))
        for u in by_id:
            ind(scores[u],visible=totals[u,'visible'],hidden=totals[u,'hidden'])
        ind(get('counts',size=s),rows=len(rows),generations=len({x['prompt'] for x in rows}),
            reused=sum(bool(x['cached_from']) for x in rows))
        records+=len(rows);N+=len(cases)
        def obj(i,g,r):return i+'-'+(g if r else 'A')+str(r)
        def h(i,g,r):return totals[obj(i,g,r),'hidden']
        def v(i,g,r):return totals[obj(i,g,r),'visible']
        P={(a,r):{i for i in ids if h(i,a,r)==12} for a,r in product(ARMS,range(4))}
        sets[s]=P
        for a in ARMS:
            seen=set()
            for r in range(4):
                x=get('summary',size=s,arm=a if r else 'A',step=r)
                now=P[a,r];prev=P[a,max(0,r-1)]
                ind(x,hidden_all=len(now),hidden_cases=sum(h(i,a,r) for i in ids),
                    vs_init_gain=len(now-P[a,0]),vs_init_loss=len(P[a,0]-now),
                    vs_previous_gain=len(now-prev),vs_previous_loss=len(prev-now),
                    ever=len(now|seen),ever_lost=len(seen-now),first_solves=len(now-seen))
                seen|=now
                for letter in 'NSL':
                    ind(get('categories',size=s,arm=a if r else 'A',step=r,category=letter),
                        hidden_all=sum(i[0]==letter for i in now))
            for pol in ['fixed','first_visible','first_visible_or_initial']:
                total=0;inp=0;out=0
                chosen={}
                for i in ids:
                    for r in range(4):
                        row=by_id[obj(i,a,r)]
                        total+=1;inp+=row['input_tokens'];out+=row['output_tokens']
                        if pol!='fixed' and v(i,a,r)==3:break
                    if pol=='first_visible_or_initial' and v(i,a,r)!=3:r=0
                    if pol=='first_visible':
                        ind(get('trajectories',size=s,id=i,arm=a),stop=r,stop_hidden=h(i,a,r))
                    chosen[i]=r
                H={i for i,r in chosen.items() if h(i,a,r)==12}
                V={i for i,r in chosen.items() if v(i,a,r)==3}
                ind(get('policies',size=s,arm=a,policy=pol),hidden_all=len(H),visible_all=len(V),
                    false_accept=len(V-H),requests=total,input_tokens=inp,output_tokens=out,
                    hidden_cases=sum(h(i,a,r) for i,r in chosen.items()))
                ind(get('validity',size=s,arm=a,policy=pol),both_all=len(H&V),neither=36-len(H|V),
                    hidden_only=len(H-V),visible_only=len(V-H))
        for a,b in [('C','B'),('C','D'),('D','B')]:
            for r in range(1,4):
                w=P[a,r];l=P[b,r]
                x=get('paired',size=s,comparison=a+'-'+b,step=r)
                ind(x,win=len(w-l),loss=len(l-w),net=len(w)-len(l),both=len(w&l),neither=36-len(w|l))
                n=len(w^l)
                m=max(len(w-l),len(l-w))
                p=min(1,2*sum(math.comb(n,k)*0.5**n for k in range(m,n+1)))
                assert abs(float(x['p_exact'])-p)<0.00000051
    fail={i for i in ids if all(i not in sets[s]['B',0] for s in sizes)}
    for s in sizes:
        for a in ARMS:
            ind(get('common',size=s,arm=a),n=len(fail),fixed=len(fail&sets[s][a,3]))
    print('PASS:',records,'versions,',N,'case outcomes,',len(sizes)*9,'paired contrasts,',
          len(sizes)*9,'selection policies,',len(fail),'shared failures.')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--raw',type=Path,default=ROOT/'raw')
    ap.add_argument('--results',type=Path,default=ROOT/'results')
    ap.add_argument('sizes',nargs='*')
    opts=ap.parse_args()
    verify(opts.raw,opts.results,opts.sizes or SIZES)

