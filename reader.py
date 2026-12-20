"""Build a standalone local HTML reader from the scores. No model, server or JS packages."""
from core import tasks,SIZES,ROOT
from grade import readraw
from analyze import csvdata
from pathlib import Path
import json,argparse

def build(raw,results,dest,sizes):
    labels=('分数取整 质因数个数 等车时长 数字出现次数 方砖覆盖 最大层数 最小因数 阶乘末尾零 只被一数整除 区间倍数 计数器回绕 数字各异的整数 '
            '最长相同前后缀 管道符分隔 连续字符段 最小循环移位 驼峰词分割 字母反序 字符排列 相邻字符消除 最长交替串 按词换行 字符一一映射 最长合法括号串 '
            '频率排序 和为目标值的连续段 无重复窗口 定长窗口和 连续值编码 交替升降段 环形后继 左右和相等 近期重复值 连续值区间 不超预算的配对 逐次删除').split()
    ts=tasks()
    assert len(labels)==len(ts)
    data={'sizes':sizes,'tasks':{},'runs':{},'codes':[]}
    for t,label in zip(ts,labels):
        cases=[[repr(c['args'])[1:-1],repr(c['expected'])] for c in t['visible']+t['hidden']]
        data['tasks'][t['id']]=[label,t['spec'],t['buggy'],cases]
    seen={}
    for s in sizes:
        data['runs'][s]={}
        cases={}
        for c in csvdata(results/(s+'-cases.csv')):
            cases.setdefault(c['uid'],[]).append(None if int(c['ok']) else c['actual'])
        for x in readraw(raw,s):
            code=x['code']
            if code not in seen:
                seen[code]=len(seen)
                data['codes'].append(code.splitlines())
            results_v=cases[x['uid']]
            assert len(results_v)==15
            data['runs'][s][x['uid']]=[seen[code],x['finish']=='length',results_v]
    js=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e')
    template=(ROOT/'reader.template.html').read_text()
    dest.write_text(template.replace('@@DATA@@',js),encoding='utf-8')
    print(dest,dest.stat().st_size,'bytes')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('dest',type=Path)
    ap.add_argument('--raw',type=Path,default=ROOT/'raw')
    ap.add_argument('--results',type=Path,default=ROOT/'results')
    ap.add_argument('--sizes',nargs='+',default=SIZES)
    args=ap.parse_args()
    build(args.raw,args.results,args.dest,args.sizes)

