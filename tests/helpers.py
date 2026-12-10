from datetime import datetime,timedelta
from copy import deepcopy
BASE=datetime.fromisoformat('2026-12-10T22:00:00+06:00')
def ts(sec):return (BASE+timedelta(seconds=sec)).isoformat()
def customer(cid='C1'):
    return {'id':cid,'segment':'GENERAL','age_band':'26-35','account_age_days':100,'last_active_days':0,'avg_monthly_out':1000,'home_geo':'Dhaka'}
def rules(*texts,decision='APPROVE',reason='NONE'):
    return {'version':'v','default':{'decision':decision,'reason':reason},'rules':[{'id':f'r{i}','priority':i,'enabled':True,'text':t} for i,t in enumerate(texts)]}
def event(seq,t,sid='s',sec=None,**kw):
    e={'session_id':sid,'seq':seq,'type':t,'ts':ts(seq if sec is None else sec),'received_at':ts(seq if sec is None else sec)}
    if t not in ('SESSION_START','SESSION_END','RULES_UPDATE','ANALYST_VERDICT'):e['customer']=customer()
    if t in ('TRANSFER','CARD_TXN','MFS_CASHOUT','BILL_PAY','SALARY_CREDIT','REMITTANCE_IN'):e.update(account_id='A1',amount=10)
    e.update({'TRANSFER':{'rail':'NPSB','device_id':'D1','geo':'Dhaka','counterparty':{'account_id':'X1','bank':'bank','name':'name','first_seen':None}},'CARD_TXN':{'card_id':'K1','merchant':{'id':'M1','category':'GROCERY','country':'BD'},'entry_mode':'POS'},'MFS_CASHOUT':{'agent_id':'AG1','geo':'Dhaka'},'BILL_PAY':{'biller_category':'ELECTRICITY'},'SALARY_CREDIT':{'source':'employer'},'REMITTANCE_IN':{'source_country':'GB'},'LOGIN':{'device_id':'D1','geo':'Dhaka','success':False},'DEVICE_CHANGE':{'old_device_id':'old','new_device_id':'D1'},'PASSWORD_RESET':{'device_id':'D1','method':'SMS_OTP'},'BENEFICIARY_ADD':{'beneficiary':{'account_id':'X1','bank':'bank','name':'name'}},'ANALYST_VERDICT':{'ref_seq':2,'verdict':'FRAUD'},'RULES_UPDATE':{'rules':rules()}}.get(t,{}));e.update(kw);return e

def start(sid='s',rs=None,balance=100,capacity=5,gap=1500):
    return event(1,'SESSION_START',sid,config={'night_start':ts(0),'night_end':ts(21600),'hold_capacity_per_hour':capacity,'gap_timeout_ms':gap,'accounts':[{'account_id':'A1','customer_id':'C1','balance':balance},{'account_id':'A2','customer_id':'C2','balance':0}],'rules':rs or rules()})

def internal(seq,sid='s',**kw):
    return event(seq,'TRANSFER',sid,rail='INTERNAL',counterparty={'account_id':'A2','bank':'bank','name':'receiver','first_seen':None},**kw)
