import asyncio, json
from copy import deepcopy
import pytest
from app.compiler import local_compile,Compiler,CompilationError
from app.evaluator import leaf,evaluate,validate_ast,run_rules
from .helpers import rules

def L(f,o,v):return {'fact':f,'op':o,'value':v}
def sentence(c):return f'If {c}, hold it as mule activity and keep checking the rest.'
# Independently authored English/AST pairs. They use no practice identifiers or thresholds.
GOLDENS=[
 ('the amount is at least 12345',L('event.amount','gte',12345)),
 ('the available balance is less than 400',L('account.balance','lt',400)),
 ('the amount is 123 Taka or less',L('event.amount','lte',123)),
 ('the amount is more than 4294967296',L('event.amount','gt',4294967296)),
 ('the payee is new equals the number 1',L('counterparty.is_new','eq',1)),
 ('the amount is equal to the string "7000"',L('event.amount','eq','7000')),
 ('the memo is not equal to " X "',L('event.memo','neq',' X ')),
 ('the memo is something other than ""',L('event.memo','neq','')),
 ('the memo contains any of these, ignoring case: "foo", "HOLD IT", "দেন"',L('event.memo','contains_any',['foo','HOLD IT','দেন'])),
 ('the merchant country is none of these: "BD"',L('event.merchant.country','not_in',['BD'])),
 ('the transfer rail is one of NPSB, BEFTN or RTGS',L('event.rail','in',['NPSB','BEFTN','RTGS'])),
 ('the memo is one of an empty list of values, which is never true',L('event.memo','in',[])),
 ('the memo is none of an empty list of values, which is always true',L('event.memo','not_in',[])),
 ('the merchant category is missing or null',L('event.merchant.category','is_missing',None)),
 ('it is not the case that the memo is equal to "foo"',{'not':L('event.memo','eq','foo')}),
 ('all of an empty list of conditions are met, which is always true',{'all':[]}),
 ('any one of an empty list of conditions is met, which is never true',{'any':[]}),
 ('the customer is elderly',L('event.customer.segment','eq','ELDERLY')),
 ('the customer is aged 60 or more',L('event.customer.age_band','eq','60+')),
 ('the transfer rail is RTGS',L('event.rail','eq','RTGS')),
 ('this is a transfer to a new payee',L('counterparty.is_new','eq',True)),
 ('the payee is a confirmed fraudster',L('counterparty.confirmed_fraud','eq',True)),
 ('the number of days since the customer first paid the payee is less than 5',L('counterparty.first_seen_days','lt',5)),
 ('the minutes since this customer added the payee as a beneficiary are no more than 20',L('counterparty.mins_since_beneficiary_add','lte',20)),
 ('the hour of the transaction is at least 23',L('txn.hour','gte',23)),
 ('the amount as a percentage of the monthly average is more than 150',L('txn.amount_pct_of_monthly_avg','gt',150)),
 ('this transaction is outside the customer\'s home city',L('txn.geo_is_home','eq',False)),
 ('either the amount is more than 1000 or both the memo equals "X" and the transfer rail is RTGS',{'any':[L('event.amount','gt',1000),{'all':[L('event.memo','eq','X'),L('event.rail','eq','RTGS')]}]}),
 ('both the amount is at least 1 and it is not the case that either the merchant country equals "BD" or the memo is missing or null',{'all':[L('event.amount','gte',1),{'not':{'any':[L('event.merchant.country','eq','BD'),L('event.memo','is_missing',None)]}}]}),
]
# The historical feature words deliberately use different forms from the sample.
OUTGOING='outgoing payments (transfers, MFS cash-outs, card payments or bill payments)'
HISTORY=[
 ('agents_90m','the number of different agents among cash-outs of this account in the 90 minutes before this event, including this one'),
 ('bills_20m','the number of earlier bill payments from this account in the 20 minutes before this event'),
 ('card_30m','the number of earlier card payments on this card in the 30 minutes before this event'),
 ('card_cnt_5m','the number of earlier card payments on this card in the 5 minutes before this event'),
 ('card_count_10m','the number of earlier card payments on this card in the 10 minutes before this event'),
 ('card_max_120m','the largest amount of card payments on this card in the 120 minutes before this event, including this one'),
 ('card_max_30m','the largest amount among earlier card payments on this card in the 30 minutes before this event'),
 ('card_txn_15m','the number of earlier card payments on this card in the 15 minutes before this event'),
 ('cash_count_60m','the number of earlier MFS cash-outs by the same customer in the 60 minutes before this event'),
 ('cash_max_45m','the largest amount among earlier MFS cash-outs of the same account in the 45 minutes before this event'),
 ('cashouts_10m','the number of earlier cash-outs from this account in the 10 minutes before this event'),
 ('cp_senders_30m','the number of different sending accounts transferring to this payee in the 30 minutes before this event, including this one'),
 ('cust_amt_60m','the sum of amounts of earlier transfers or logins by this customer in the 60 minutes before this event'),
 ('dev_big_60m','the number of earlier transfers or MFS cash-outs using this device with amount at least 10000 in the 60 minutes before this event'),
 ('dev_fail_30m','the number of earlier failed logins on this device in the 30 minutes before this event'),
 ('dev_people_60m','the number of different customers among earlier logins or transfers on this device in the 60 minutes before this event'),
 ('devices_60m','the number of different devices among earlier logins by this customer in the 60 minutes before this event'),
 ('failed_25m','the number of earlier failed logins by this customer in the 25 minutes before this event'),
 *[(f'failed_logins_{w}m',f'the number of earlier failed logins by this customer in the {w} minutes before this event') for w in (20,30,45,60)],
 ('mins_since_device_change','the minutes since the latest device change by this customer'),
 ('mins_since_fail','the minutes since the latest failed login by this customer'),
 ('mins_since_login','the minutes since the latest successful login by this customer'),
 ('mins_since_out',f'the minutes since the latest of the account\'s {OUTGOING}'),
 ('mins_since_reset','the minutes since the latest password reset by this customer'),
 ('mins_since_sim_swap','the minutes since the latest SIM swap of this customer'),
 ('out_cnt_60m',f'the number of earlier {OUTGOING} from this account in the 60 minutes before this event'),
 *[(f'out_count_{w}m',f'the number of earlier {OUTGOING} from this account in the {w} minutes before this event') for w in (10,15,20,25,30)],
 ('out_new_sum_90m','the sum of amounts of earlier transfers by this account to new payees in the 90 minutes before this event'),
 ('out_sum_30m_inc',f'the total amount of {OUTGOING} from this account in the 30 minutes before this event, including this one'),
 *[(f'out_sum_{w}m',f'the total amount of earlier {OUTGOING} from this account in the {w} minutes before this event') for w in (15,30,60,90)],
 ('payers_60m','the number of distinct sending accounts among earlier transfers to this payee in the 60 minutes before this event'),
 ('senders_15m','the number of different sending accounts transferring to this payee in the 15 minutes before this event, including this one'),
 ('senders_to_cp_60m','the number of different sending accounts transferring to this payee in the 60 minutes before this event, including this one'),
 ('small_card_10m','the number of earlier card payments on this card whose amount is no more than 100 in the 10 minutes before this event'),
 ('tr_max_60m','the largest amount among earlier transfers from this account in the 60 minutes before this event'),
]
GOLDENS.extend((phrase+' is at least 7',L('f.'+key,'gte',7)) for key,phrase in HISTORY)
GOLDENS.extend([
 ('the memo of the latest earlier transfer from this account equals "x"',L('f.last_memo','eq','x')),
 ('the memo of the latest earlier transfer or MFS cash-out from this account equals "x"',L('f.last_out_memo','eq','x')),
 ('the method of the latest password reset by this customer equals "x"',L('f.last_reset_method','eq','x')),
 ('the new device of the latest device change by this customer equals "x"',L('f.new_device','eq','x')),
])
@pytest.mark.parametrize('phrase,expected',GOLDENS,ids=[f'g{i}' for i in range(len(GOLDENS))])
def test_english_goldens(phrase,expected):
    actual=local_compile(sentence(phrase));assert actual['when']==expected;assert actual['then']=={'decision':'HOLD','reason':'MULE_ACTIVITY','freeze':False} and actual['stop'] is False

@pytest.mark.parametrize('op', ['eq','neq','gt','gte','lt','lte','in','not_in','contains_any'])
def test_missing_negation(op):
    c=L('x',op,[] if op in ('in','not_in','contains_any') else 1)
    assert not evaluate(c,lambda _:None) and evaluate({'not':c},lambda _:None)

@pytest.mark.parametrize('a,o,b,expected',[(True,'eq',1,False),(True,'neq',1,False),(True,'gt',0,False),(1,'in',[True],False),(1,'not_in',[True],True),('','not_in',[],True),('','in',[],False),('','contains_any',[''],True),('é','contains_any',['E\u0301'],True),('ড়','contains_any',['ড\u09bc'],True),('Straße','contains_any',['STRASSE'],False),(' X ','eq','X',False),(None,'is_missing',123,True),(0,'is_missing',None,False),(4294967296,'gt',2147483648,True),(-5,'lte',-5,True),('7','lt',8,False),('x','contains_any',['x',1],False)])
def test_operator_semantics(a,o,b,expected):assert leaf(a,o,b) is expected

def test_all_facts_union_stop_defaults_and_policy():
    rule=lambda id,cond,d,reason,freeze=False,stop=False:{'id':id,'when':cond,'then':{'decision':d,'reason':reason,'freeze':freeze},'stop':stop}
    r=[rule('a',{'all':[]},'HOLD','MULE_ACTIVITY'),rule('b',{'any':[L('event.amount','gt',0),L('f.last_memo','eq','x')]},'DECLINE','CARD_TESTING',True,True),rule('c',L('account.balance','gt',2),'APPROVE','NONE')]
    vals={'event.amount':1,'f.last_memo':None,'account.balance':50}
    assert run_rules(r,{'decision':'APPROVE','reason':'NONE'},vals.get)==('DECLINE',['MULE_ACTIVITY','CARD_TESTING'],['a','b'],True,{'f.last_memo':None,'account.balance':50})
    assert evaluate({'all':[]},vals.get) and not evaluate({'any':[]},vals.get)
    assert run_rules([],{'decision':'HOLD','reason':'CARD_TESTING'},vals.get)==('HOLD',['CARD_TESTING'],[],False,{})

def test_unknown_window_and_risk_missing():
    for phrase in ('the risk score is missing or null','the number of failed logins by this customer in the 35 minutes before this event is at least 2'):
        a=local_compile(sentence(phrase));assert a['when']['fact'].startswith('unknown.')

def test_provider_failure_fallback_cache_and_disabled(monkeypatch):
    async def go():
        c=Compiler();c.key='fake';c.mode='provider_first';calls=[]
        async def provider(texts):calls.append(texts);raise TimeoutError()
        monkeypatch.setattr(c,'provider',provider)
        rs=rules(sentence('the amount is at least 8'),'broken');rs['rules'][1]['enabled']=False
        a=await c.compile(rs);assert len(a)==1 and len(calls)==1
        rs['rules'][0]['id']='changed';b=await c.compile(rs);assert b[0]['id']=='changed' and len(calls)==1
        rs['rules'][0]['text']=sentence('the amount is at least 9');assert (await c.compile(rs))[0]['when']['value']==9
        with pytest.raises(CompilationError):await c.compile(rules('untranslatable'))
    asyncio.run(go())

@pytest.mark.parametrize('ast',[{}, {'when':{'all':[]},'then':{'decision':'HOLD','reason':'NONE','freeze':True},'stop':False},{'when':{'fact':'event.amount','op':'exec','value':1},'then':{'decision':'HOLD','reason':'NONE','freeze':False},'stop':False}])
def test_reject_invalid_ast(ast):
    with pytest.raises((ValueError,TypeError)):validate_ast(ast)
