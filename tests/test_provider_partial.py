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
