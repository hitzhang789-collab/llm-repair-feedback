"""Download pinned MLX models. Validate Git blob ids or the LFS sha256."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256,sha1,file_digest
import sys,subprocess,json
ROOT=Path(__file__).resolve().parent
def verified(p,meta):
    if not p.exists() or p.stat().st_size!=meta["size"]:return False
    if "sha256" in meta:
        with p.open("rb") as f:return file_digest(f,'sha256').hexdigest()==meta['sha256']
    return sha1(b'blob '+str(p.stat().st_size).encode()+b'\0'+p.read_bytes()).hexdigest()==meta['blob']
def fetch(item):
    size,model,name,meta,place=item
    directory=place/size
    directory.mkdir(parents=True,exist_ok=True)
    target=directory/name
    if verified(target,meta):return
    if target.exists():raise FileExistsError(target)
    part=target.with_suffix(target.suffix+'.part')
    url='https://huggingface.co/'+model['id']+'/resolve/'+model['sha']+'/'+name
    print("Fetching",size,name,flush=True)
    subprocess.run(['curl','-fsSL','--connect-timeout','25','--max-time','2400','--retry','4',
                    '--retry-delay','3','--speed-limit','1024','--speed-time','70','--continue-at','-',
                    url,'-o',str(part)],check=True)
    if not verified(part,meta):raise RuntimeError(str(part)+' checksum failed')
    part.rename(target)
    print("Verified",size,name,flush=True)
if __name__=='__main__':
    models=json.loads((ROOT/'models.json').read_text())
    place=Path(sys.argv[1]).resolve()
    sizes=sys.argv[2:] or list(models)
    files=[(s,models[s],n,m,place) for s in sizes for n,m in models[s]['files'].items()]
    files.sort(key=lambda item: item[2]!='model.safetensors')
    with ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(fetch,files))
