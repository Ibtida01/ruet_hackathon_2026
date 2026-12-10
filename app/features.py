from dataclasses import dataclass
from datetime import datetime,date,timedelta
from collections import defaultdict
from .schema import OUT,EVENT_FACTS

def get(e,p):
    for k in p.split('.'):
        if not isinstance(e,dict): return None
        e=e.get(k)
    return e

def dt(e): return datetime.fromisoformat(e['ts'])
A='account_id'; C='customer.id'; D='device_id'; K='card_id'; P='counterparty.account_id'
T='TRANSFER'; M='MFS_CASHOUT'; L='LOGIN'; B='BILL_PAY'; CARD='CARD_TXN'
@dataclass(frozen=True)
class Feature:
    key:str; types:frozenset; agg:str; window:int|None=None; inclusive:bool=False; field:str='amount'; filter:str=''
FEATURES={}
def add(name,key,types,agg,w=None,inc=False,field='amount',filt=''):
    FEATURES['f.'+name]=Feature(key,frozenset(types.split() if isinstance(types,str) else types),agg,w,inc,field,filt)
add('agents_90m',A,M,'distinct',90,True,'agent_id')
add('bills_20m',A,B,'count',20)
for name,w in [('card_30m',30),('card_cnt_5m',5),('card_count_10m',10),('card_txn_15m',15)]: add(name,K,CARD,'count',w)
add('card_max_120m',K,CARD,'max',120,True);add('card_max_30m',K,CARD,'max',30)
add('cash_count_60m',C,M,'count',60);add('cash_max_45m',A,M,'max',45);add('cashouts_10m',A,M,'count',10)
add('cp_senders_30m',P,T,'distinct',30,True,A);add('cust_amt_60m',C,[T,L],'sum',60)
add('dev_big_60m',D,[T,M],'count',60,filt='big');add('dev_fail_30m',D,L,'count',30,filt='fail')
add('dev_people_60m',D,[L,T],'distinct',60,field=C);add('devices_60m',C,L,'distinct',60,field=D)
add('failed_25m',C,L,'count',25,filt='fail')
for w in (20,30,45,60): add(f'failed_logins_{w}m',C,L,'count',w,filt='fail')
add('last_memo',A,T,'latest',field='memo');add('last_out_memo',A,[T,M],'latest',field='memo');add('last_reset_method',C,'PASSWORD_RESET','latest',field='method')
for name,key,types,filt in [('device_change',C,'DEVICE_CHANGE',''),('fail',C,L,'fail'),('login',C,L,'success'),('out',A,OUT,''),('reset',C,'PASSWORD_RESET',''),('sim_swap',C,'SIM_SWAP','')]: add('mins_since_'+name,key,types,'since',filt=filt)
add('new_device',C,'DEVICE_CHANGE','latest',field='new_device_id')
add('out_cnt_60m',A,OUT,'count',60)
for w in (10,15,20,25,30): add(f'out_count_{w}m',A,OUT,'count',w)
add('out_new_sum_90m',A,T,'sum',90,filt='new');add('out_sum_30m_inc',A,OUT,'sum',30,True)
for w in (15,30,60,90): add(f'out_sum_{w}m',A,OUT,'sum',w)
add('payers_60m',P,T,'distinct',60,field=A);add('senders_15m',P,T,'distinct',15,True,A);add('senders_to_cp_60m',P,T,'distinct',60,True,A)
add('small_card_10m',K,CARD,'count',10,filt='small');add('tr_max_60m',A,T,'max',60)
BUILTINS=frozenset('account.balance txn.hour txn.geo_is_home txn.amount_pct_of_monthly_avg counterparty.is_new counterparty.first_seen_days counterparty.confirmed_fraud counterparty.mins_since_beneficiary_add'.split())
KEYWORDS=EVENT_FACTS | BUILTINS | FEATURES.keys()

def eligible(e,f):
    if e['type'] not in f.types: return False
    return {'':lambda:True,'big':lambda:e.get('amount',0)>=10000,'small':lambda:e.get('amount',101)<=100,'fail':lambda:e.get('success') is False,'success':lambda:e.get('success') is True,'new':lambda:get(e,'counterparty.first_seen') is None}[f.filter]()

class History:
    def __init__(self):
        self.events={}; self.index=defaultdict(list)
    def append(self,e):
        self.events[e['seq']]=e
        for k in (A,C,D,K,P):
            v=get(e,k)
            if v is not None: self.index[k,v].append(e)
    def feature(self,name,e):
        f=FEATURES[name]; key=get(e,f.key)
        if key is None:return None
        now=dt(e); cutoff=now-timedelta(minutes=f.window) if f.window is not None else None
        rows=[]
        if f.inclusive and eligible(e,f): rows.append(e)
        for old in reversed(self.index.get((f.key,key),())):
            when=dt(old)
            if cutoff is not None and when<cutoff: break
            if when<=now and eligible(old,f):
                rows.append(old)
                if f.agg in ('latest','since'): break
        if f.agg=='count':return len(rows)
        if f.agg=='since':return int((now-dt(rows[0])).total_seconds()//60) if rows else None
        if f.agg=='latest':return get(rows[0],f.field) if rows else None
        vals=[v for r in rows if (v:=get(r,f.field)) is not None]
        if f.agg=='sum':return sum(vals)
        if f.agg=='max':return max(vals,default=None)
        if f.agg=='distinct':return len({(type(v),v) for v in vals})

    def fact(self,name,e,balances,fraud):
        if name in EVENT_FACTS:return get(e,name[6:])
        if name in FEATURES:return self.feature(name,e)
        if e['type'] not in OUT:return None
        if name=='account.balance':return balances[e[A]]
        if name=='txn.hour':return dt(e).hour
        if name=='txn.geo_is_home':return e['geo']==get(e,'customer.home_geo') if 'geo' in e else None
        if name=='txn.amount_pct_of_monthly_avg':return e['amount']*100//max(1,get(e,'customer.avg_monthly_out'))
        if e['type']!=T:return None
        cp=e['counterparty']; first=cp['first_seen']
        if name=='counterparty.is_new':return first is None
        if name=='counterparty.first_seen_days':return (dt(e).date()-date.fromisoformat(first)).days if first is not None else None
        if name=='counterparty.confirmed_fraud':return cp['account_id'] in fraud
        if name=='counterparty.mins_since_beneficiary_add':
            for old in reversed(self.index.get((C,get(e,C)),())):
                if old['type']=='BENEFICIARY_ADD' and get(old,'beneficiary.account_id')==cp['account_id']:return int((dt(e)-dt(old)).total_seconds()//60)
        return None
