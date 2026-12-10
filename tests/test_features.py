import pytest,random
from app.features import History,FEATURES,BUILTINS
from .helpers import event,internal,customer

# Independent concrete keyword inventory and hand-written inputs/expectations.
# Tuple: keyword, source event, current event, time window, default, expected
ROWS=[
 ('agents_90m','MFS_CASHOUT','MFS_CASHOUT',90,1,2),
 ('bills_20m','BILL_PAY','TRANSFER',20,0,1),
 ('card_30m','CARD_TXN','CARD_TXN',30,0,1),
 ('card_cnt_5m','CARD_TXN','CARD_TXN',5,0,1),
 ('card_count_10m','CARD_TXN','CARD_TXN',10,0,1),
 ('card_max_120m','CARD_TXN','CARD_TXN',120,10,100),
 ('card_max_30m','CARD_TXN','CARD_TXN',30,None,100),
 ('card_txn_15m','CARD_TXN','CARD_TXN',15,0,1),
 ('cash_count_60m','MFS_CASHOUT','TRANSFER',60,0,1),
 ('cash_max_45m','MFS_CASHOUT','TRANSFER',45,None,100),
 ('cashouts_10m','MFS_CASHOUT','TRANSFER',10,0,1),
 ('cp_senders_30m','TRANSFER','TRANSFER',30,1,2),
 ('cust_amt_60m','TRANSFER','TRANSFER',60,0,100),
 ('dev_big_60m','TRANSFER','TRANSFER',60,0,1),
 ('dev_fail_30m','LOGIN','TRANSFER',30,0,1),
 ('dev_people_60m','LOGIN','TRANSFER',60,0,1),
 ('devices_60m','LOGIN','TRANSFER',60,0,1),
 ('failed_25m','LOGIN','TRANSFER',25,0,1),
 *[(f'failed_logins_{w}m','LOGIN','TRANSFER',w,0,1) for w in (20,30,45,60)],
 ('last_memo','TRANSFER','TRANSFER',None,None,'old'),
 ('last_out_memo','MFS_CASHOUT','TRANSFER',None,None,'old'),
 ('last_reset_method','PASSWORD_RESET','TRANSFER',None,None,'SMS_OTP'),
 ('mins_since_device_change','DEVICE_CHANGE','TRANSFER',None,None,120),
 ('mins_since_fail','LOGIN','TRANSFER',None,None,120),
 ('mins_since_login','LOGIN','TRANSFER',None,None,120),
 ('mins_since_out','BILL_PAY','TRANSFER',None,None,120),
 ('mins_since_reset','PASSWORD_RESET','TRANSFER',None,None,120),
 ('mins_since_sim_swap','SIM_SWAP','TRANSFER',None,None,120),
 ('new_device','DEVICE_CHANGE','TRANSFER',None,None,'D1'),
 ('out_cnt_60m','BILL_PAY','TRANSFER',60,0,1),
 *[(f'out_count_{w}m','BILL_PAY','TRANSFER',w,0,1) for w in (10,15,20,25,30)],
 ('out_new_sum_90m','TRANSFER','TRANSFER',90,0,100),
 ('out_sum_30m_inc','BILL_PAY','TRANSFER',30,10,110),
 *[(f'out_sum_{w}m','BILL_PAY','TRANSFER',w,0,100) for w in (15,30,60,90)],
 ('payers_60m','TRANSFER','TRANSFER',60,0,1),
 ('senders_15m','TRANSFER','TRANSFER',15,1,2),
 ('senders_to_cp_60m','TRANSFER','TRANSFER',60,1,2),
 ('small_card_10m','CARD_TXN','CARD_TXN',10,0,1),
 ('tr_max_60m','TRANSFER','TRANSFER',60,None,100),
]

def test_inventory():assert set(FEATURES)=={'f.'+r[0] for r in ROWS} and len(ROWS)==49 and len(BUILTINS)==8

def pair(name,source,current,window,offset=0):
    sec=10000;old=event(2,source,sec=sec-(window or 120)*60-offset);cur=event(3,current,sec=sec)
    if 'amount' in old:old['amount']=10000 if name=='dev_big_60m' else 100
    if name in ('last_memo','last_out_memo'):old['memo']='old'
    if name=='mins_since_login':old['success']=True
    if name=='agents_90m':old['agent_id']='AG2'
    if name in ('cp_senders_30m','senders_15m','senders_to_cp_60m'):old['account_id']='A2'
    return old,cur

@pytest.mark.parametrize('name,source,current,window,zero,expected',ROWS,ids=[r[0] for r in ROWS])
def test_feature_boundaries(name,source,current,window,zero,expected):
    key='f.'+name;old,cur=pair(name,source,current,window)
    h=History();assert h.feature(key,cur)==zero
    h.append(old);assert h.feature(key,cur)==expected
    # A different key must not count, even if all other attributes match.
    different=event(3,current,sec=10000);different['account_id']='other';different['customer']=customer('other');different['device_id']='other';different['card_id']='other';different['counterparty']={'account_id':'other','bank':'x','name':'x','first_seen':None}
    assert h.feature(key,different)==zero
    assert h.feature(key,event(3,'SESSION_END',sec=10000)) is None
    if window is not None:
        h=History();old,_=pair(name,source,current,window,1);h.append(old);assert h.feature(key,cur)==zero
    # A wrong event type with all possible keys is not qualifying.
    h=History();h.append({**old,'type':'SESSION_END'});assert h.feature(key,cur)==zero

@pytest.mark.parametrize('name,source,current,window,zero,expected',ROWS,ids=[r[0] for r in ROWS])
def test_duplicate_eligible_history_and_filters(name,source,current,window,zero,expected):
    old,cur=pair(name,source,current,window);h=History();h.append(old);h.append({**old,'seq':old['seq']+1});key='f.'+name
    if name in ('agents_90m','cp_senders_30m','senders_15m','senders_to_cp_60m','payers_60m','devices_60m','dev_people_60m') or 'max' in name or name.startswith(('last_','mins_since_','new_device')):v=expected
    elif name=='out_sum_30m_inc':v=210
    else:v=2*expected
    assert h.feature(key,cur)==v

def test_latest_missing_and_minute_floor():
    h=History();h.append(event(2,'TRANSFER',sec=0,memo='older'));h.append(event(3,'TRANSFER',sec=60,memo=None));cur=event(4,'TRANSFER',sec=119)
    assert h.feature('f.last_memo',cur) is None;assert h.feature('f.mins_since_out',cur)==0
    h.append(event(4,'TRANSFER',sec=119,memo=''));assert h.feature('f.last_memo',event(5,'TRANSFER',sec=179))==''
    assert h.feature('f.mins_since_out',event(5,'TRANSFER',sec=179))==1

def test_builtin_values_and_nonapplicable():
    h=History();e=event(8,'TRANSFER',sec=7201,amount=10**12);e['customer']['avg_monthly_out']=0;e['counterparty']['first_seen']='2026-12-10';h.append(event(2,'BENEFICIARY_ADD',sec=7141));balances={'A1':123};fraud={'X1'}
    expected={'account.balance':123,'txn.hour':0,'txn.geo_is_home':True,'txn.amount_pct_of_monthly_avg':10**14,'counterparty.is_new':False,'counterparty.first_seen_days':1,'counterparty.confirmed_fraud':True,'counterparty.mins_since_beneficiary_add':1}
    assert {k:h.fact(k,e,balances,fraud) for k in BUILTINS}==expected
    e['counterparty']['first_seen']=None;assert h.fact('counterparty.first_seen_days',e,balances,fraud) is None and h.fact('counterparty.is_new',e,balances,fraud) is True
    card=event(9,'CARD_TXN',sec=7202);assert all(h.fact(k,card,balances,fraud) is None for k in BUILTINS if k.startswith('counterparty.') or k=='txn.geo_is_home')
    assert h.fact('f.out_count_60m',e,balances,fraud) is None
    assert h.fact('event.merchant.category',e,balances,fraud) is None

def test_filters():
    h=History();h.append(event(2,'LOGIN',sec=60,success=True));h.append(event(3,'TRANSFER',sec=61,amount=9999));h.append(event(4,'CARD_TXN',sec=62,amount=101));h.append(event(5,'TRANSFER',sec=63,counterparty={'account_id':'X1','bank':'x','name':'x','first_seen':'2026-12-09'}));cur=event(6,'TRANSFER',sec=64)
    assert h.feature('f.failed_logins_20m',cur)==0 and h.feature('f.dev_big_60m',cur)==0
    assert h.feature('f.out_new_sum_90m',cur)==9999
    assert h.feature('f.small_card_10m',event(6,'CARD_TXN',sec=64))==0

# Independent slow scan for several key/aggregate categories over randomized data.
def test_randomized_history_oracle():
    rng=random.Random(231);h=History();past=[]
    for seq in range(2,502):
        t=rng.choice(['TRANSFER','MFS_CASHOUT','LOGIN','CARD_TXN','BILL_PAY','SIM_SWAP']);e=event(seq,t,sec=seq*20)
        if 'account_id' in e:e['account_id']=rng.choice(['A1','A2']);e['amount']=rng.randint(1,15000)
        if 'device_id' in e:e['device_id']=rng.choice(['D1','D2'])
        e['customer']=customer(rng.choice(['C1','C2']))
        if 'counterparty' in e:e['counterparty']['account_id']=rng.choice(['X1','X2'])
        if t=='LOGIN':e['success']=rng.choice([True,False])
        if t=='TRANSFER':
            # seq * 20 sec, inclusive window of 10 min = last 30 seq slots
            recent=[p for p in past if seq-p['seq']<=30 and p.get('account_id')==e['account_id'] and p['type'] in ['TRANSFER','CARD_TXN','MFS_CASHOUT','BILL_PAY']]
            assert h.feature('f.out_count_10m',e)==len(recent)
            recent=[p for p in past if seq-p['seq']<=90 and p.get('account_id')==e['account_id'] and p['type'] in ['TRANSFER','CARD_TXN','MFS_CASHOUT','BILL_PAY']]
            assert h.feature('f.out_sum_30m_inc',e)==sum(p['amount'] for p in recent)+e['amount']
            payers={p['account_id'] for p in past if p['type']=='TRANSFER' and seq-p['seq']<=180 and p['counterparty']['account_id']==e['counterparty']['account_id']}
            assert h.feature('f.payers_60m',e)==len(payers);assert h.feature('f.senders_to_cp_60m',e)==len(payers|{e['account_id']})
            failures=[p for p in past if p['type']=='LOGIN' and not p['success'] and p['customer']['id']==e['customer']['id'] and seq-p['seq']<=135]
            assert h.feature('f.failed_logins_45m',e)==len(failures)
        h.append(e);past.append(e)
