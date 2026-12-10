"""Local real-process recovery smoke: commit hold, SIGKILL, reopen journal."""
import os,subprocess,sys,tempfile,time,socket,json
from pathlib import Path
import httpx
from tests.helpers import start,internal,event,rules,ts


def main():
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        env={**os.environ,'NW_DB_PATH':str(Path(tmp)/'journal.sqlite'),'NW_COMPILER_MODE':'local_only','NW_API_KEY':'','OPENAI_API_KEY':''}
        base=f'http://127.0.0.1:{port}'
        with open(Path(tmp)/'server.log','w+') as logs:
            def launch():
                t=time.monotonic();p=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--workers','1'],env=env,stdout=logs,stderr=logs)
                while time.monotonic()-t<15:
                    try:
                        if httpx.get(base+'/health',timeout=.5).json()=={'status':'ok'}:return p,time.monotonic()-t
                    except Exception:time.sleep(.05)
                p.kill();p.wait();raise RuntimeError('service failed readiness')
            p,first=launch()
            try:
                with httpx.Client(base_url=base,timeout=8) as c:
                    def post(e):r=c.post('/decide',json=e);assert r.status_code==200,r.text;return r.json()
                    st=start(rs=rules('If the amount is at least 1, hold it as mule activity and keep checking the rest.'));held=internal(2,amount=40)
                    assert post(st)['decision']=='ACK';b=post(held);assert b['decision']=='HOLD' and b['balance_after']==60
                p.kill();p.wait();p,second=launch()
                with httpx.Client(base_url=base,timeout=8) as c:
                    assert post({**held,'received_at':ts(100)})==b
                    assert post(event(3,'ANALYST_VERDICT',ref_seq=2,verdict='LEGIT'))['decision']=='ACK'
                    recv=event(4,'SALARY_CREDIT',customer={'id':'C2','segment':'GENERAL','age_band':'26-35','account_age_days':100,'last_active_days':0,'avg_monthly_out':1000,'home_geo':'Dhaka'},account_id='A2',amount=1)
                    assert post(recv)['balance_after']==41
                    assert post(event(5,'TRANSFER',amount=10))['balance_after']==50
                print(json.dumps({'result':'PASS','first_readiness_s':round(first,3),'restart_readiness_s':round(second,3),'cached_hold_unchanged':True,'internal_credit_once':True,'post_restart_balance_correct':True},indent=2))
            finally:
                if p.poll() is None:p.terminate();p.wait(timeout=10)

if __name__=='__main__':main()
