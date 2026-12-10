"""Load-test a service you own. Defaults to localhost, no organizer traffic."""
import argparse
import asyncio
import json
import random
import statistics
import time
import uuid
from collections import Counter
from pathlib import Path

import httpx
from tests.helpers import start, event, rules


def percentile(values, p):
    values=sorted(values)
    return values[min(len(values)-1, max(0, int((len(values)-1)*p+.5)))]


async def benchmark(base, rounds, nights, burst, pid=None):
    tag='bench-'+uuid.uuid4().hex[:12]
    rng=random.Random(2026)
    times=[];start_times=[];statuses=Counter();memory=[];decisions=Counter()
    rule='If the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from this account in the 10 minutes before this event is at least 100, hold it as mule activity and keep checking the rest.'
    async with httpx.AsyncClient(base_url=base,timeout=8,limits=httpx.Limits(max_connections=max(100,nights*burst),max_keepalive_connections=max(100,nights*burst))) as client:
        assert (await client.get('/health')).json()=={'status':'ok'}
        began=time.perf_counter()
        async def send(e, init=False):
            t=time.perf_counter()
            try:r=await client.post('/decide',json=e)
            except httpx.TimeoutException:statuses['timeout']+=1;raise
            ms=(time.perf_counter()-t)*1000
            (start_times if init else times).append(ms);statuses[str(r.status_code)]+=1
            assert r.status_code==200,(r.status_code,r.text)
            return r.json()
        async def night(sid):
            balance=(burst//2)*10
            assert (await send(start(sid,rs=rules(rule),balance=balance),True))['decision']=='ACK'
            seqs=list(range(2,burst+2));rng.shuffle(seqs)
            replies=await asyncio.gather(*(send(event(n,'TRANSFER',sid)) for n in seqs))
            for n,r in zip(seqs,replies):
                expected=max(0,balance-(n-1)*10)
                assert r['balance_after']==expected,(n,r,expected)
                assert r['decision']==('APPROVE' if (n-1)*10<=balance else 'DECLINE')
                if r['decision']=='APPROVE':assert r['facts']=={'f.out_count_10m':n-2}
                decisions[r['decision']]+=1
        for j in range(rounds):
            await asyncio.gather(*(night(f'{tag}-{j}-{i}') for i in range(nights)))
            if pid:
                try:
                    line=next(l for l in Path(f'/proc/{pid}/status').read_text().splitlines() if l.startswith('VmHWM:'))
                    memory.append(int(line.split()[1])/1024)
                except (OSError,StopIteration):pass
        elapsed=time.perf_counter()-began
    return {'base':base,'nights':rounds*nights,'burst_per_night':burst,'simultaneous_nights':nights,'money_requests':len(times),'start_requests':len(start_times),'status_counts':dict(statuses),'decisions':dict(decisions),'elapsed_s':round(elapsed,3),'all_requests_per_s':round((len(times)+len(start_times))/elapsed,2),'money_latency_ms':{'p50':round(statistics.median(times),2),'p95':round(percentile(times,.95),2),'p99':round(percentile(times,.99),2),'max':round(max(times),2)},'start_latency_ms':{'first_observed':round(start_times[0],2),'p50':round(statistics.median(start_times),2),'max':round(max(start_times),2)},'server_peak_rss_mib':round(max(memory),2) if memory else None}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:8000');p.add_argument('--rounds',type=int,default=4);p.add_argument('--nights',type=int,default=3);p.add_argument('--burst',type=int,default=30);p.add_argument('--pid',type=int);p.add_argument('--output');args=p.parse_args()
    result=asyncio.run(benchmark(args.base,args.rounds,args.nights,args.burst,args.pid));raw=json.dumps(result,indent=2);print(raw)
    if args.output:Path(args.output).write_text(raw+'\n')
