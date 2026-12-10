import asyncio,json,time,random
from copy import deepcopy
from pathlib import Path
import httpx,pytest
from app.main import create_app
from app.compiler import Compiler
from app.schema import SCHEMAS,validate,ContractError
from scripts.replay_night import replay
from .helpers import *

def client(app):return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test')
def run(coro):return asyncio.run(coro)
async def send(c,e,status=200):
    r=await c.post('/decide',json=e);assert r.status_code==status,(e,r.status_code,r.text);return r.json()

def test_practice():
    async def go():
        async with client(create_app()) as c:
            assert await replay(c,json.loads(Path('problem_set/Night_Watch_Night_0.json').read_text()),False)==40
    run(go())

@pytest.mark.parametrize('typ',sorted(SCHEMAS))
def test_all_event_types(typ):
    async def go():
        async with client(create_app()) as c:
            assert (await c.get('/health')).json()=={'status':'ok'}
            await send(c,start())
            if typ=='SESSION_START':assert (await send(c,start()))['decision']=='ACK';return
            b=await send(c,event(2,typ));money=typ in ('TRANSFER','CARD_TXN','MFS_CASHOUT','BILL_PAY','SALARY_CREDIT','REMITTANCE_IN')
            assert b['decision']==('APPROVE' if money else 'ACK')
            if money:assert b['balance_after']==(110 if typ in ('SALARY_CREDIT','REMITTANCE_IN') else 90) and b['explanation']
            else:assert set(b)=={'decision','reason_codes','matched_rules','actions'}
    run(go())

@pytest.mark.parametrize('raw,code',[(b'{','MALFORMED_JSON'),(b'[]','MALFORMED_JSON'),(b'null','MALFORMED_JSON'),(b'{"amount":NaN}','MALFORMED_JSON'),(b'{"amount":Infinity}','MALFORMED_JSON'),(b'{}','MISSING_FIELD')])
def test_bad_json(raw,code):
    async def go():
        async with client(create_app()) as c:
            r=await c.post('/decide',content=raw);assert r.status_code==400 and r.json()=={'error':code}
    run(go())

@pytest.mark.parametrize('path,value,code',[(('amount',),True,'INVALID_FIELD'),(('amount',),0,'INVALID_FIELD'),(('amount',),-1,'INVALID_FIELD'),(('amount',),1.0,'INVALID_FIELD'),(('seq',),False,'INVALID_FIELD'),(('seq',),0,'INVALID_FIELD'),(('rail',),'SWIFT','INVALID_FIELD'),(('ts',),'2026-02-30T22:00:00+06:00','INVALID_FIELD'),(('received_at',),'2026-12-10T21:00:00+06:00','INVALID_FIELD'),(('type',),'UNKNOWN','UNKNOWN_TYPE'),(('customer','age_band'),'99','INVALID_FIELD'),(('customer','avg_monthly_out'),None,'MISSING_FIELD'),(('counterparty','first_seen'),'2026-02-30','INVALID_FIELD'),(('counterparty','first_seen'),Ellipsis,'MISSING_FIELD'),(('account_id',),'bad','UNKNOWN_ACCOUNT'),(('customer',),None,'MISSING_FIELD'),(('memo',),7,'INVALID_FIELD')])
def test_validation_repair(path,value,code):
    async def go():
        app=create_app()
        async with client(app) as c:
            await send(c,start());good=event(2,'TRANSFER');bad=deepcopy(good);parent=bad
            for key in path[:-1]:parent=parent[key]
            if value is Ellipsis:del parent[path[-1]]
            else:parent[path[-1]]=value
            assert await send(c,bad,400)=={'error':code}
            assert (await send(c,good))['balance_after']==90
            assert len(app.state.registry.sessions['s'].ledger.history.events)==2
    run(go())

def test_unknown_session_internal_destination():
    async def go():
        async with client(create_app()) as c:
            assert await send(c,event(2,'TRANSFER'),400)=={'error':'UNKNOWN_SESSION'}
            await send(c,start());e=internal(2);e['counterparty']['account_id']='X';assert await send(c,e,400)=={'error':'UNKNOWN_ACCOUNT'}
            assert (await send(c,internal(2)))['balance_after']==90
    run(go())

def test_duplicates_pending_completed_and_cancel():
    async def go():
        app=create_app()
        async with client(app) as c:
            await send(c,start());e=event(3,'TRANSFER')
            first=asyncio.create_task(send(c,e));await asyncio.sleep(.03);second=asyncio.create_task(send(c,{**e,'received_at':ts(99)}));await asyncio.sleep(.03)
            assert await send(c,{**e,'amount':11},409)=={'error':'PAYLOAD_MISMATCH'}
            first.cancel()
            with pytest.raises(asyncio.CancelledError):await first
            await send(c,event(2,'LOGIN'));b=await second;assert b['balance_after']==90
            assert await send(c,{**e,'unused':'ignored'})==b
            assert await send(c,{**e,'received_at':ts(100)})==b
            assert await send(c,{**e,'ts':ts(4),'received_at':ts(100)},409)=={'error':'PAYLOAD_MISMATCH'}
            assert (await send(c,event(4,'TRANSFER')))['balance_after']==80
    run(go())

def test_real_gap_stale_and_multiple_missing():
    async def go():
        async with client(create_app()) as c:
            await send(c,start());t=time.monotonic();b=await send(c,event(1000,'TRANSFER'));elapsed=time.monotonic()-t
            assert 1.4<=elapsed<2.5 and b['balance_after']==90
            assert await send(c,event(2,'TRANSFER'),409)=={'error':'STALE_SEQ'}
            assert await send(c,event(1000,'TRANSFER'))==b
    run(go())

def test_30_race_three_nights_and_large_int():
    async def go():
        async with client(create_app()) as c:
            await asyncio.gather(*(send(c,start(s,balance=b)) for s,b in [('s',100),('t',200),('u',10**15)]))
            seqs=list(range(2,32));random.Random(99).shuffle(seqs)
            async def night(s,b):
                res=await asyncio.gather(*(send(c,event(n,'TRANSFER',s)) for n in seqs))
                for n,r in zip(seqs,res):assert r['balance_after']==max(0,b-(n-1)*10) and r['decision']==('APPROVE' if (n-1)*10<=b else 'DECLINE')
            await asyncio.gather(night('s',100),night('t',200),night('u',10**15))
    run(go())

def test_hold_capacity_verdict_internal_freeze_and_credits():
    async def go():
        app=create_app();hold='If the amount is at least 1, hold it as mule activity and keep checking the rest.'
        decline='If the amount is at least 1, decline it as an account takeover and freeze the account and don\'t check any further rules.'
        async with client(app) as c:
            await send(c,start(rs=rules(hold),capacity=1));b=await send(c,internal(2,amount=30));assert b['decision']=='HOLD' and b['balance_after']==70
            await send(c,event(3,'ANALYST_VERDICT',ref_seq=2,verdict='LEGIT'));await send(c,event(4,'ANALYST_VERDICT',ref_seq=2,verdict='FRAUD'))
            s=app.state.registry.sessions['s'].ledger;assert s.balances=={'A1':70,'A2':30};assert 'A2' in s.fraud
            b=await send(c,internal(5,amount=20));assert b['decision']=='APPROVE' and b['reason_codes']==['HOLD_CAPACITY_EXCEEDED'] and b['matched_rules']==['r0']
            b=await send(c,internal(6,sec=3600,amount=40));assert b['decision']=='HOLD' and b['balance_after']==10
            await send(c,event(7,'ANALYST_VERDICT',sec=3601,ref_seq=6,verdict='FRAUD'));assert s.balances=={'A1':50,'A2':50}
            await send(c,event(8,'RULES_UPDATE',sec=3602,rules=rules(decline)));b=await send(c,event(9,'TRANSFER',sec=3603,amount=5));assert b['actions']==[{'type':'FREEZE','account_id':'A1'}] and b['balance_after']==50
            b=await send(c,event(10,'BILL_PAY',sec=3604,amount=100));assert b['reason_codes']==['ACCOUNT_FROZEN'] and 'facts' not in b
            b=await send(c,event(11,'SALARY_CREDIT',sec=3605,amount=10**12));assert b['balance_after']==10**12+50
            assert (await send(c,internal(2,amount=30)))['balance_after']==70
    run(go())

def test_failed_compile_atomic_and_isolation():
    class SlowCompiler(Compiler):
        async def compile(self,r):
            if r['version']=='slow':await asyncio.sleep(.15)
            return await super().compile(r)
    async def go():
        app=create_app(SlowCompiler())
        async with client(app) as c:
            bad=rules('invalid',decision='HOLD',reason='CARD_TESTING');st=start(rs=bad)
            assert await send(c,st,422)=={'error':'COMPILATION_FAILED'}
            assert await send(c,st,422)=={'error':'COMPILATION_FAILED'}
            assert (await send(c,event(2,'CARD_TXN')))['decision']=='HOLD'
            slow=rules();slow['version']='slow';u=asyncio.create_task(send(c,event(3,'RULES_UPDATE',rules=slow)));await asyncio.sleep(.02)
            await send(c,start('other'));assert (await send(c,event(2,'CARD_TXN','other')))['decision']=='APPROVE';assert not u.done();await u
            old=rules('If the amount is at least 1, decline it as mule activity and keep checking the rest.');await send(c,event(4,'RULES_UPDATE',rules=old))
            badupdate=event(5,'RULES_UPDATE',rules=bad);assert await send(c,badupdate,422)=={'error':'COMPILATION_FAILED'}
            assert (await send(c,event(6,'TRANSFER')))['decision']=='DECLINE'
    run(go())
