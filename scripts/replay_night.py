"""Replay official delivery order, including out-of-order waves, via HTTP."""
import argparse,asyncio,json,time
from pathlib import Path
import httpx

def strict(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(strict(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(strict(x,y) for x,y in zip(a,b))
    return a==b

async def replay(client,fixture,verbose=True):
    rows=fixture['deliveries']; checks=0; latencies=[];i=0
    async def send(d):
        nonlocal checks
        e=d['event'];start=time.perf_counter();r=await client.post('/decide',json=e);latencies.append((time.perf_counter()-start)*1000)
        b=r.json();expected=d['body'];assert r.status_code==d['status'],(e['seq'],r.status_code,b);checks+=1
        for k,v in expected.items():
            if k=='explanation':assert type(b.get(k)) is str and b[k];continue
            assert k in b and strict(b[k],v),(e['seq'],k,b.get(k),v);checks+=len(v) if k=='facts' else 1
        assert set(b)==set(expected),(e['seq'],set(b),set(expected))
        if verbose:print(f"seq={e['seq']} status={r.status_code} decision={b.get('decision')} OK")
    while i<len(rows):
        d=rows[i]
        if d['wave']=='ooo':
            block=d['block'];chunk={}
            while i<len(rows) and rows[i]['wave']=='ooo' and rows[i]['block']==block:
                chunk[rows[i]['event']['seq']]=rows[i];i+=1
            tasks=[]
            for seq in fixture['waves'][block]['order']:
                tasks.append(asyncio.create_task(send(chunk[seq])));await asyncio.sleep(.03)
            await asyncio.gather(*tasks)
        else:await send(d);i+=1
    if verbose:print(f'{len(rows)}/{len(rows)} deliveries; {checks} graded field/status checks; max client latency {max(latencies):.2f} ms')
    return checks

async def main(args):
    fixture=json.loads(Path(args.fixture).read_text());
    if args.base:
        async with httpx.AsyncClient(base_url=args.base,timeout=8) as c:await replay(c,fixture)
    else:
        from app.main import create_app
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()),base_url='http://test',timeout=8) as c:await replay(c,fixture)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base');p.add_argument('--fixture',default='problem_set/Night_Watch_Night_0.json');asyncio.run(main(p.parse_args()))
