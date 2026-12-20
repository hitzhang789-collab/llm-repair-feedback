"""Aggregate matched task outcomes. Never run any generated code in this step."""
from pathlib import Path
import json,csv,argparse,math
from core import ROOT,ARMS,SIZES,tasks
from grade import readraw,writecsv

def csvdata(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def exact(win,loss):
    # Doubled smaller binomial tail, conditional on discordant pairs.
    n=win+loss
    return min(1.0,2*sum(math.comb(n,i) for i in range(min(win,loss)+1))/2**n)

def analyse(raw,dest,sizes):
    ids=[t['id'] for t in tasks()]
    stages=[]; pairs=[]; policies=[]; paths=[]; common=[]; totals=[]; cats=[]; events=[]
    allrows={}
    validity=[]
    for s in sizes:
        scores={row['uid']:row for row in csvdata(dest/(s+'-scores.csv'))}
        gen=readraw(raw,s)
        assert len(scores)==len(gen)==360
        R={}
        for row in gen:
            k=row['uid']
            assert scores[k]['size']==s and scores[k]['id']==row['id']
            a=row['arm']; r=row['step']; i=row['id']
            R[i,a,r]=dict(h=int(scores[k]['hidden']),v=int(scores[k]['visible']),
                          code=row['code'],limit=row['finish']=='length',fresh=not row['cached_from'],
                          inp=row['input_tokens'],out=row['output_tokens'])
        for i in ids:
            for a in ARMS:R[i,a,0]=R[i,'A',0]
        allrows[s]=R
        def passed(a,r):return {i for i in ids if R[i,a,r]['h']==12}
        init=passed('A',0)
        unique=[x for x in gen if not x['cached_from']]
        totals.append(dict(size=s,rows=len(gen),generations=len(unique),reused=len(gen)-len(unique),
                           distinct_code=len({(x['id'],x['code']) for x in gen}),
                           limit_records=sum(v['finish']=='length' for v in gen),
                           limit_generated=sum(v['finish']=='length' for v in unique),
                           input_tokens=sum(v['input_tokens'] for v in unique),
                           output_tokens=sum(v['output_tokens'] for v in unique)))
        for r in range(4):
            for a in ARMS if r else 'A':
                cur=passed(a,r); prev=passed(a,max(0,r-1))
                ever=set().union(*(passed(a,j) for j in range(r+1)))
                vv={i for i in ids if R[i,a,r]['v']==3}
                stages.append(dict(size=s,arm=a,step=r,hidden_all=len(cur),hidden_cases=sum(R[i,a,r]['h'] for i in ids),
                    vs_init_gain=len(cur-init),vs_init_loss=len(init-cur),
                    vs_previous_gain=len(cur-prev),vs_previous_loss=len(prev-cur),
                    first_solves=len(cur-set().union(*(passed(a,j) for j in range(r)))),
                    ever=len(ever),ever_lost=len(ever-cur),visible_all=len(vv),false_accept=len(vv-cur),
                    changed=sum(R[i,a,r]['code']!=R[i,a,max(0,r-1)]['code'] for i in ids),
                    reached_limit=sum(R[i,a,r]['limit'] for i in ids),
                    gain_ids=' '.join(sorted(cur-prev)),loss_ids=' '.join(sorted(prev-cur))))
                for cat in ['N','S','L']:
                    subset=[i for i in ids if i[0]==cat]
                    cats.append(dict(size=s,arm=a,step=r,category=cat,hidden_all=len(cur&set(subset)),
                                     hidden_cases=sum(R[i,a,r]['h'] for i in subset)))
            if r:
                for l,b in [('C','B'),('C','D'),('D','B')]:
                    L=passed(l,r); B=passed(b,r)
                    w,d=len(L-B),len(B-L)
                    pairs.append(dict(size=s,step=r,comparison=l+'-'+b,both=len(L&B),win=w,loss=d,
                        neither=36-len(L|B),net=w-d,delta_pp=round(100*(w-d)/36,3),
                        p_exact=round(exact(w,d),6),wins=' '.join(sorted(L-B)),losses=' '.join(sorted(B-L))))
        for a in ARMS:
            seq={i:[R[i,a,r] for r in range(4)] for i in ids}
            # The selection rules below read visible scores only.
            stop={i:next((r for r in range(4) if seq[i][r]['v']==3),3) for i in ids}
            for i,vs in seq.items():
                paths.append(dict(size=s,id=i,arm=a,**{f'h{r}':v['h'] for r,v in enumerate(vs)},
                                 **{f'v{r}':v['v'] for r,v in enumerate(vs)},
                                 stop=stop[i],stop_hidden=vs[stop[i]]['h']))
            for policy in ['fixed','first_visible','first_visible_or_initial']:
                budget={i:(3 if policy=='fixed' else stop[i]) for i in ids}
                select={i:(0 if policy=='first_visible_or_initial' and seq[i][budget[i]]['v']!=3 else budget[i]) for i in ids}
                vpass={i for i in ids if seq[i][select[i]]['v']==3}
                full={i for i in ids if seq[i][select[i]]['h']==12}
                used=[v for i in ids for v in seq[i][:budget[i]+1]]
                policies.append(dict(size=s,arm=a,policy=policy,hidden_all=len(full),
                    hidden_cases=sum(seq[i][select[i]]['h'] for i in ids),gain=len(full-init),loss=len(init-full),
                    visible_all=len(vpass),false_accept=len(vpass-full),requests=len(used),rewrites=len(used)-36,
                    input_tokens=sum(v['inp'] for v in used),output_tokens=sum(v['out'] for v in used),
                    false_accept_ids=' '.join(sorted(vpass-full))))
                validity.append(dict(size=s,arm=a,policy=policy,both_all=len(full&vpass),hidden_only=len(full-vpass),
                                     visible_only=len(vpass-full),neither=36-len(full|vpass),hidden_all=len(full),
                                     visible_all=len(vpass),hidden_only_ids=' '.join(sorted(full-vpass))))
            for r in range(4):
                for i in ids:
                    v=R[i,a,r]
                    if v['v']==3 and v['h']<12:
                        events.append(dict(size=s,id=i,arm=a,step=r,hidden=v['h'],selected_by_early_stop=int(stop[i]==r)))
        print(s,' R0',len(init),' C trajectory',[(x['hidden_all'],x['hidden_cases']) for x in stages if x['size']==s and x['arm']=='C'],
              ' C3/B3',[(x['win'],x['loss']) for x in pairs if x['size']==s and x['comparison']=='C-B' and x['step']==3])
    subset=[i for i in ids if all(allrows[s][i,'A',0]['h']<12 for s in sizes)]
    for s in sizes:
        for a in ARMS:
            fixed=[i for i in subset if allrows[s][i,a,3]['h']==12]
            common.append(dict(size=s,arm=a,n=len(subset),fixed=len(fixed),
                               ids=' '.join(subset),fixed_ids=' '.join(fixed)))
    for name,rows in [('summary',stages),('paired',pairs),('policies',policies),('trajectories',paths),
                      ('common',common),('counts',totals),('validity',validity),('categories',cats),('false_accepts',events)]:
        if rows:writecsv(dest/(name+'.csv'),rows)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--raw',type=Path,default=ROOT/'raw')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('sizes',nargs='*')
    opt=ap.parse_args()
    analyse(opt.raw,opt.out,opt.sizes or SIZES)

