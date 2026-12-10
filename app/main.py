import json,logging,time,os
from contextlib import asynccontextmanager
from .journal import Journal
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from .schema import validate,ContractError
from .session import Registry
from .compiler import Compiler

log=logging.getLogger(__name__)
def reject_constant(x):raise ValueError('non-JSON constant')
def create_app(compiler=None,db_path=None):
    path=db_path if db_path is not None else os.getenv('NW_DB_PATH')
    journal=Journal(path) if path else None
    @asynccontextmanager
    async def lifespan(app):
        yield
        if journal is not None:journal.close()
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan);app.state.registry=Registry(compiler or Compiler(),journal)
    @app.get('/health')
    async def health():return {'status':'ok'}
    @app.post('/decide')
    async def decide(request:Request):
        start=time.monotonic()
        try:
            raw=await request.body()
            try:x=json.loads(raw.decode('utf-8'),parse_constant=reject_constant)
            except (ValueError,UnicodeError,RecursionError):raise ContractError('MALFORMED_JSON')
            e=validate(x);status,body=await app.state.registry.decide(e)
            log.info('event type=%s seq=%d status=%d elapsed_ms=%.2f',e['type'],e['seq'],status,(time.monotonic()-start)*1000)
        except ContractError as ex:status,body=ex.status,{'error':ex.code}
        return JSONResponse(body,status_code=status)
    return app
app=create_app()
