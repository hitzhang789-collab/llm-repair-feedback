"""Controlled repair study. Generation sees no hidden test and no reference code."""
from pathlib import Path
import hashlib, json, re, subprocess, sys, ast, time, platform, argparse
ROOT = Path(__file__).resolve().parent
TASK_SHA = "535cf7e1705937fad99616dea055314134e652f1896b8c714b98f4b3616730ed"
SYSTEM = ("You repair Python 3 functions. Return exactly one complete function in a single "
          "Python code block. Keep the function name and arguments. Use built-ins only. "
          "No imports, no tests, no explanation. Do not modify the inputs.")
MAX_TOKENS=256

def sha(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def tasks():
    path=ROOT/"tasks.json"
    assert sha(path)==TASK_SHA, "Task file changed"
    return json.loads(path.read_text(encoding="utf-8"))

def prompt(t, arm, draft=None, seen=None):
    if arm=='A':
        return ("Fix the logic error in the function to satisfy the specification.\n"
                f"Specification: {t['spec']}\nBuggy code:\n```python\n{t['buggy']}\n```")
    if arm=='B':
        msg="Not available."
    else:
        msg=f"{sum(x['ok'] for x in seen)}/{len(seen)} tests passed."
        if arm=='C':
            for x in seen:
                if not x["ok"]:
                    args=", ".join(repr(a) for a in x["args"])
                    msg+=f"\n{t['name']}({args}): expected {x['expected']!r}, got {x['actual']}."
    return (f"Specification: {t['spec']}\nYour previous solution:\n```python\n{draft}\n```\n"
            f"Unit test feedback: {msg}\nWrite a fresh implementation from scratch to solve the problem. "
            "Use a different algorithm or approach from the previous solution. "
            "Pay attention to edge cases. Return only the new function.")

def extract(answer):
    block=re.search(r"```(?:python3?|py)?[ \t]*\n([\s\S]*?)(?:```|$)",answer,re.I)
    return (block.group(1) if block else answer).strip()

def evaluate(t,code,split):
    cases=t[split]
    job=dict(code=code,name=t["name"],inputs=[c["args"] for c in cases])
    try:
        p=subprocess.run([sys.executable,"-I","-S","-B",str(ROOT/"worker.py")],
                         text=True,input=json.dumps(job),capture_output=True,timeout=5)
        if p.returncode: raise RuntimeError(p.stderr[:300] or f"worker code {p.returncode}")
        got=json.loads(p.stdout)
    except subprocess.TimeoutExpired:
        got=[dict(error="WorkerTimeout") for c in cases]
    assert len(got)==len(cases)
    result=[]
    for c,g in zip(cases,got):
        ok="value" in g and json.dumps(c["expected"])==json.dumps(g["value"])
        result.append(dict(**c,ok=ok,actual=repr(g["value"]) if "value" in g else g["error"]))
    return result

def validate():
    ts=tasks()
    assert len(ts)==len(set(t['id'] for t in ts))==36
    for t in ts:
        assert len({str(c['args']) for c in t['visible']+t['hidden']})==15
        for part,n in [('visible',3),('hidden',12)]:
            assert len(t[part])==n
            assert all(x["ok"] for x in evaluate(t,t["ref"],part)), t["id"]
            assert not all(x["ok"] for x in evaluate(t,t["buggy"],part)),t["id"]
    print("Validated all 36 tasks, 540 reference outputs and 72 faulty split checks.",flush=True)


SIZES=['0.5','1.5','3','7']
ARMS='BDC'
def jobs(step,ts,previous):
    for t in ts:
        for arm in (ARMS if step else 'A'):
            if step:
                prev=previous[t['id'],arm if step>1 else 'A']
                user=prompt(t,arm,prev['code'],prev['visible'])
            else:
                user=prompt(t,arm)
            yield t,arm,user

if __name__=='__main__':validate()
