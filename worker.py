"""Run one checked function in a fresh Python interpreter; no third-party packages."""
import ast, builtins, json, sys, signal, resource
from copy import deepcopy

FUNCTIONS = """abs all any bool chr dict divmod enumerate filter float int len list map max min
next ord pow range reversed round set sorted str sum tuple zip isinstance bin hex oct
ValueError IndexError KeyError TypeError ZeroDivisionError StopIteration""".split()
METHODS = set("""append clear copy count endswith extend find get index insert isalnum isalpha
isascii isdecimal isdigit islower isspace isupper items join keys lower lstrip pop remove
replace reverse rfind rindex rstrip setdefault sort split splitlines startswith strip upper
values add discard difference intersection union update partition rsplit capitalize title""".split())
class Limit(BaseException):
    pass

def limit(*args):
    raise Limit()

def prepare(code, name):
    tree = ast.parse(code)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef) or tree.body[0].name != name:
        raise ValueError("Expected one named function")
    for node in ast.walk(tree):
        if isinstance(node,(ast.Import,ast.ImportFrom,ast.Global,ast.Nonlocal,ast.ClassDef,ast.AsyncFunctionDef,
                            ast.With,ast.AsyncWith,ast.Try,ast.TryStar,ast.Yield,ast.YieldFrom)):
            raise ValueError("Unsupported statement")
        if isinstance(node,ast.FunctionDef) and node.decorator_list:
            raise ValueError("Decorator")
        if isinstance(node,ast.Attribute) and node.attr not in METHODS:
            raise ValueError("Unsupported attribute")
        if isinstance(node,ast.Name) and node.id.startswith("__"):
            raise ValueError("Private identifier")
    space = {"__builtins__": {k:getattr(builtins,k) for k in FUNCTIONS}}
    exec(compile(tree,"<candidate>","exec",dont_inherit=True),space)
    return space[name]

def run(code,name,inputs):
    try:
        fn=prepare(code,name)
    except BaseException as exc:
        return [dict(error="compile/"+type(exc).__name__) for _ in inputs]
    out=[]
    for args in inputs:
        try:
            signal.setitimer(signal.ITIMER_REAL,0.15)
            x=deepcopy(args)
            y=fn(*x)
            if x!=args:
                result=dict(error="InputMutation")
            elif len(repr(y))>2048 or type(y) not in [str,int,bool,list,type(None),float]:
                result=dict(error="ReturnType")
            else:
                result=dict(value=y)
                # preserve nested tuples as an invalid type instead of converting them to JSON arrays
                if json.loads(json.dumps(y,allow_nan=False))!=y:
                    result=dict(error="ReturnType")
        except BaseException as exc:
            result=dict(error=type(exc).__name__)
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
        out.append(result)
    return out

if __name__=="__main__":
    resource.setrlimit(resource.RLIMIT_CPU,(3,4))
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_DATA,(256*1024**2,256*1024**2))
    signal.signal(signal.SIGALRM,limit)
    print(json.dumps(run(**json.load(sys.stdin)),allow_nan=False))

