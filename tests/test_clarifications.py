"""Organizer Discord clarifications: winning reasons and delivery retries."""
import asyncio
import pytest
from app.evaluator import run_rules
from app.main import create_app
from .helpers import event, start, rules, ts, internal
from .test_http import client, send, run


@pytest.mark.parametrize('outcomes,expected', [
    ([('APPROVE','NONE'), ('HOLD','MULE_ACTIVITY'), ('DECLINE','CARD_TESTING')], ('DECLINE',['CARD_TESTING'])),
    ([('DECLINE','NONE'), ('HOLD','MULE_ACTIVITY')], ('DECLINE',['NONE'])),
    ([('HOLD','NONE'), ('APPROVE','CARD_TESTING'), ('HOLD','ACCOUNT_TAKEOVER'), ('HOLD','MULE_ACTIVITY')], ('HOLD',['ACCOUNT_TAKEOVER','MULE_ACTIVITY'])),
    ([('APPROVE','NONE'), ('APPROVE','CARD_TESTING')], ('APPROVE',['CARD_TESTING'])),
    ([('APPROVE','NONE'), ('APPROVE','NONE')], ('APPROVE',['NONE'])),
    ([('DECLINE','CARD_TESTING'), ('DECLINE','MULE_ACTIVITY'), ('DECLINE','CARD_TESTING')], ('DECLINE',['CARD_TESTING','MULE_ACTIVITY'])),
    ([('DECLINE','MULE_ACTIVITY'), ('HOLD','MULE_ACTIVITY'), ('APPROVE','CARD_TESTING')], ('DECLINE',['MULE_ACTIVITY'])),
    ([('HOLD','NONE'), ('APPROVE','MULE_ACTIVITY')], ('HOLD',['NONE'])),
])
def test_winning_decision_reasons(outcomes,expected):
    ast=[{'id':str(i),'when':{'all':[]},'then':{'decision':d,'reason':r,'freeze':False},'stop':False} for i,(d,r) in enumerate(outcomes)]
    decision,reasons,matched,freeze,facts=run_rules(ast,{'decision':'DECLINE','reason':'ACCOUNT_TAKEOVER'},lambda _:None)
    assert (decision,reasons)==expected
    assert matched==[str(i) for i in range(len(outcomes))]
    assert not freeze and facts=={}


def test_http_winning_reasons_capacity_and_freeze():
    async def go():
        rs=rules('If the amount is at least 1, approve it with no fraud reason and keep checking the rest.',
                 'If the amount is at least 1, hold it as mule activity and keep checking the rest.',
                 'If the amount is at least 1, decline it as card testing and freeze the account and keep checking the rest.',
                 'If the amount is at least 1, decline it as account takeover and keep checking the rest.')
        async with client(create_app()) as c:
            await send(c,start(rs=rs,capacity=0))
            b=await send(c,event(2,'TRANSFER'))
            assert b['decision']=='DECLINE' and b['reason_codes']==['CARD_TESTING','ACCOUNT_TAKEOVER']
            assert b['matched_rules']==['r0','r1','r2','r3'] and b['balance_after']==100
            assert b['actions']==[{'type':'FREEZE','account_id':'A1'}]
            assert (await send(c,event(3,'TRANSFER')))['reason_codes']==['ACCOUNT_FROZEN']
            await send(c,start('cap',rs=rules(*[r['text'] for r in rs['rules'][:2]]),capacity=0))
            b=await send(c,event(2,'TRANSFER','cap'))
            assert b['decision']=='APPROVE' and b['reason_codes']==['HOLD_CAPACITY_EXCEEDED']
            assert b['matched_rules']==['r0','r1'] and b['balance_after']==90 and b['facts']=={}
    run(go())


def test_delivery_retries_start_verdict_end_and_invalid_timestamp():
    async def go():
        app=create_app()
        async with client(app) as c:
            st=start(rs=rules('If the amount is at least 1, hold it as mule activity and keep checking the rest.'))
            assert await send(c,st)==await send(c,{**st,'received_at':ts(90)})
            hold=internal(2,amount=40)
            original=await send(c,hold)
            assert original['balance_after']==60
            assert await send(c,{**hold,'received_at':ts(1)},400)=={'error':'INVALID_FIELD'}
            assert await send(c,{**hold,'received_at':ts(91)})==original
            v=event(3,'ANALYST_VERDICT',ref_seq=2,verdict='LEGIT')
            assert await send(c,v)==await send(c,{**v,'received_at':ts(92)})
            end=event(4,'SESSION_END')
            assert await send(c,end)==await send(c,{**end,'received_at':ts(93)})
            ledger=app.state.registry.sessions['s'].ledger
            assert ledger.balances=={'A1':60,'A2':40} and ledger.used.total()==1
            assert len(ledger.history.events)==4 and ledger.history.events[2]['received_at']==hold['received_at']
    run(go())


def test_changed_delivery_timestamp_does_not_rescue_stale_sequence():
    async def go():
        async with client(create_app()) as c:
            await send(c,start(gap=20))
            b=await send(c,event(3,'TRANSFER'))
            assert await send(c,event(2,'TRANSFER',received_at=ts(100)),409)=={'error':'STALE_SEQ'}
            assert await send(c,event(3,'TRANSFER',received_at=ts(101)))==b
            assert await send(c,event(3,'TRANSFER',received_at=ts(102),amount=11),409)=={'error':'PAYLOAD_MISMATCH'}
    run(go())


def test_recovery_of_mixed_outcome_and_changed_delivery(tmp_path):
    async def go():
        path=str(tmp_path/'clarified.sqlite')
        rs=rules('If the amount is at least 1, approve it as card testing and keep checking the rest.',
                 'If the amount is at least 1, hold it as mule activity and keep checking the rest.')
        app=create_app(db_path=path)
        st=start(rs=rs);held=internal(2,amount=40)
        async with client(app) as c:
            await send(c,st)
            b=await send(c,held)
            assert b['decision']=='HOLD' and b['reason_codes']==['MULE_ACTIVITY'] and b['matched_rules']==['r0','r1']
        app.state.registry.journal.close()
        app=create_app(db_path=path)
        async with client(app) as c:
            assert await send(c,{**st,'received_at':ts(99)})=={'decision':'ACK','reason_codes':['NONE'],'matched_rules':[],'actions':[]}
            assert await send(c,{**held,'received_at':ts(100)})==b
            verdict=event(3,'ANALYST_VERDICT',ref_seq=2,verdict='LEGIT')
            assert await send(c,verdict)==await send(c,{**verdict,'received_at':ts(101)})
            ledger=app.state.registry.sessions['s'].ledger
            assert ledger.balances=={'A1':60,'A2':40} and ledger.used.total()==1 and not ledger.holds
        app.state.registry.journal.close()
    run(go())
