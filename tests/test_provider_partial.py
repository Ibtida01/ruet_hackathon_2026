import asyncio,json
import httpx
import pytest
from app.compiler import Compiler,local_compile,CompilationError
from tests.helpers import rules

TEXTS=[f'If the amount is more than {n}, approve it with no fraud reason and keep checking the rest.' for n in (17,19,23)]

@pytest.mark.parametrize('bad',[None,{'when':{}}, {'when':{'fact':'event.amount','op':'gt','value':999},'then':{'decision':'APPROVE','reason':'NONE','freeze':False},'stop':False}])
def test_batch_retains_valid_siblings(monkeypatch,bad):
    asts=[local_compile(t) for t in TEXTS]
    def handler(req):
        return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'rules':[asts[0],bad,asts[2]]})}}]})
    original=httpx.AsyncClient
    monkeypatch.setattr('app.compiler.httpx.AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    async def go():
        c=Compiler();c.key='test';c.mode='provider_first'
        assert await c.provider_batches(TEXTS)=={TEXTS[0]:asts[0],TEXTS[2]:asts[2]}
        result=await c.compile(rules(*TEXTS))
        assert {r['when']['value'] for r in result}=={17,19,23}
    asyncio.run(go())

def test_invalid_batch_count_rejected(monkeypatch):
    def handler(req):
        return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'rules':[local_compile(TEXTS[0])]})}}]})
    original=httpx.AsyncClient
    monkeypatch.setattr('app.compiler.httpx.AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    async def go():
        c=Compiler();c.key='test'
        assert await c.provider_batches(TEXTS)=={}
    asyncio.run(go())

from app.compiler import validate_translation
from scripts.preflight import CASES
from copy import deepcopy


def test_provider_contains_any_restores_original_case():
    text, expected=CASES[1]
    ast={'when':deepcopy(expected),'then':{'decision':'DECLINE','reason':'SOCIAL_ENGINEERING_SCAM','freeze':False},'stop':True}
    ast['when']['any'][0]['value'][0]='pay now'
    assert validate_translation(text,ast)['when']==expected


def test_provider_contains_any_restores_nfc_equivalent():
    text='If the memo contains any of these, ignoring case: "É", approve it with no fraud reason and keep checking the rest.'
    ast={'when':{'fact':'event.memo','op':'contains_any','value':['e\u0301']},'then':{'decision':'APPROVE','reason':'NONE','freeze':False},'stop':False}
    assert validate_translation(text,ast)['when']['value']==['É']


@pytest.mark.parametrize('op,value',[('eq','pay now'),('neq','pay now'),('in',['pay now']),('not_in',['pay now']),('contains_any',['pay later']),('contains_any','pay now'),('contains_any',['pay now',1])])
def test_provider_does_not_relax_other_literals(op,value):
    text='If the memo equals "PAY NOW", approve it with no fraud reason and keep checking the rest.'
    ast={'when':{'fact':'event.memo','op':op,'value':value},'then':{'decision':'APPROVE','reason':'NONE','freeze':False},'stop':False}
    with pytest.raises(CompilationError):validate_translation(text,ast)


def test_reported_four_rule_batch_is_accepted(monkeypatch):
    texts=[t for t,_ in CASES]
    asts=[local_compile(t) for t in texts]
    asts[1]['when']['any'][0]['value'][0]='pay now'
    asts[3]['when']['fact']='unknown.f.failed_logins_35m'
    def handler(req):
        return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'rules':asts})}}]})
    original=httpx.AsyncClient
    monkeypatch.setattr('app.compiler.httpx.AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    async def go():
        c=Compiler();c.key='test'
        result=await c.provider_batches(texts)
        assert len(result)==4
        assert result[texts[1]]['when']==CASES[1][1]
    asyncio.run(go())
