import re
from datetime import datetime, date

class ContractError(Exception):
    def __init__(self, code, status=400):
        self.code, self.status = code, status
        super().__init__(code)

def fail(code='INVALID_FIELD'):
    raise ContractError(code)

def timestamp(x):
    if not isinstance(x,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+06:00', x): fail()
    try: return datetime.fromisoformat(x)
    except ValueError: fail()

def calendar_date(x):
    if not isinstance(x,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',x): fail()
    try: return date.fromisoformat(x)
    except ValueError: fail()

def nonneg(x):
    if type(x) is not int or x<0: fail()

def positive(x):
    if type(x) is not int or x<=0: fail()

def enum(*values): return frozenset(values)
DECISIONS=enum('APPROVE','HOLD','DECLINE')
REASONS=enum('NONE','ACCOUNT_TAKEOVER','MULE_ACTIVITY','SOCIAL_ENGINEERING_SCAM','CARD_TESTING','DORMANT_REACTIVATION')
CUST={'id':str,'segment':enum('STUDENT','SALARIED','BUSINESS','ELDERLY','EXPAT_FAMILY','GENERAL'),'age_band':enum('18-25','26-35','36-45','46-59','60+'),'account_age_days':nonneg,'last_active_days':nonneg,'avg_monthly_out':nonneg,'home_geo':str}
CP={'account_id':str,'bank':str,'name':str,'first_seen':(calendar_date, None)}
BEN={'account_id':str,'bank':str,'name':str}
MER={'id':str,'category':str,'country':str}
RULE={'id':str,'priority':int,'enabled':bool,'text':str}
RULESET={'version':str,'default':{'decision':DECISIONS,'reason':REASONS},'rules':[RULE]}
CONFIG={'night_start':timestamp,'night_end':timestamp,'hold_capacity_per_hour':nonneg,'gap_timeout_ms':nonneg,'accounts':[{'account_id':str,'customer_id':str,'balance':nonneg}],'rules':RULESET}
ENV={'session_id':str,'seq':positive,'type':str,'ts':timestamp,'received_at':timestamp}
MONEY={'customer':CUST,'account_id':str,'amount':positive}
SCHEMAS={'SESSION_START':{'config':CONFIG},'SESSION_END':{},'RULES_UPDATE':{'rules':RULESET},'ANALYST_VERDICT':{'ref_seq':int,'verdict':enum('FRAUD','LEGIT')},'LOGIN':{'customer':CUST,'device_id':str,'geo':str,'success':bool},'SIM_SWAP':{'customer':CUST},'DEVICE_CHANGE':{'customer':CUST,'old_device_id':str,'new_device_id':str},'PASSWORD_RESET':{'customer':CUST,'device_id':str,'method':str},'BENEFICIARY_ADD':{'customer':CUST,'beneficiary':BEN},'TRANSFER':{**MONEY,'rail':enum('NPSB','BEFTN','RTGS','INTERNAL'),'device_id':str,'geo':str,'counterparty':CP},'CARD_TXN':{**MONEY,'card_id':str,'merchant':MER,'entry_mode':enum('ONLINE','POS')},'MFS_CASHOUT':{**MONEY,'agent_id':str,'geo':str},'BILL_PAY':{**MONEY,'biller_category':str},'SALARY_CREDIT':{**MONEY,'source':str},'REMITTANCE_IN':{**MONEY,'source_country':str}}
OUT=frozenset(('TRANSFER','CARD_TXN','MFS_CASHOUT','BILL_PAY')); IN=frozenset(('SALARY_CREDIT','REMITTANCE_IN'))

def normalize(x,s):
    if isinstance(s,tuple):
        return None if x is None else normalize(x,s[0])
    if x is None: fail('MISSING_FIELD')
    if isinstance(s,dict):
        if type(x) is not dict: fail()
        if any(k not in x for k in s): fail('MISSING_FIELD')
        return {k:normalize(x[k],v) for k,v in s.items()}
    if isinstance(s,list):
        if type(x) is not list: fail()
        return [normalize(i,s[0]) for i in x]
    if isinstance(s,frozenset):
        if type(x) is not str or x not in s: fail()
    elif isinstance(s,type):
        if type(x) is not s: fail()
    else: s(x)
    return x

def validate(x):
    if type(x) is not dict: fail('MALFORMED_JSON')
    e=normalize(x,ENV)
    t=e['type']
    if t not in SCHEMAS: fail('UNKNOWN_TYPE')
    e.update(normalize(x,SCHEMAS[t]))
    if e['received_at']<e['ts']: fail()
    if t in ('TRANSFER','MFS_CASHOUT') and 'memo' in x: e['memo']=normalize(x['memo'],(str,None))
    if t=='SESSION_START':
        c=e['config']; ac=c['accounts']
        if e['seq']!=1 or c['night_end']<c['night_start'] or len({a['account_id'] for a in ac})!=len(ac): fail()
    return e

def event_paths():
    def walk(d,p):
        for k,v in d.items():
            if isinstance(v,dict): yield from walk(v,p+k+'.')
            elif not isinstance(v,list): yield p+k
    return frozenset({'event.type','event.memo'} | {p for t,s in SCHEMAS.items() if t not in ('SESSION_START','RULES_UPDATE') for p in walk(s,'event.')})
EVENT_FACTS=event_paths()
