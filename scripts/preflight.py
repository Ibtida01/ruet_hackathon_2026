"""Explicit live compiler gate: no fallback may mask a provider failure."""
import asyncio,time,sys,argparse,json
import httpx
from app.compiler import Compiler

CASES=[
 ('When the largest amount among earlier card payments on the same card in the 120 minutes before this payment, including this one, is at least 3210, hold it for the analysts as card testing and keep checking the rest.', {'fact':'f.card_max_120m','op':'gte','value':3210}),
 ('Decline it as a social engineering scam when either the memo contains any of these, ignoring case: "PAY NOW", "টাকা" or the merchant country is missing or null. Once that matches, don\'t check any further rules.',{'any':[{'fact':'event.memo','op':'contains_any','value':['PAY NOW','টাকা']},{'fact':'event.merchant.country','op':'is_missing','value':None}]}),
 ('If whether the payee is new equals the number 1, approve it with no fraud reason and keep checking the rest.', {'fact':'counterparty.is_new','op':'eq','value':1}),
 ('If the number of earlier failed logins for this customer in the 35 minutes before this event is missing or null, hold it as account takeover and keep checking the rest.',None),
]
async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--debug',action='store_true',help='Print sanitized provider response for these synthetic rules only')
    parser.add_argument('--individual',action='store_true',help='Try cases sequentially in separate requests (diagnostic only)')
    args=parser.parse_args()
    c=Compiler()
    if not c.key:print('FAIL: NW_API_KEY or OPENAI_API_KEY is not configured.');return 2
    if args.debug:
        original=httpx.Response.raise_for_status
        def debug(response):
            body=response.text
            if c.key:body=body.replace(c.key,'[REDACTED]')
            print('HTTP STATUS:',response.status_code,'RESPONSE:',body[:16000])
            return original(response)
        httpx.Response.raise_for_status=debug
    began=time.monotonic()
    if args.individual:
        raw={}
        for t,_ in CASES:raw.update(await c.provider_batches([t]))
    else:raw=await c.provider_batches([t for t,_ in CASES])
    elapsed=time.monotonic()-began
    errors=0
    for text,expected in CASES:
        ast=raw.get(text);actual=ast.get('when') if ast else None
        ok=json.dumps(actual,sort_keys=True)==json.dumps(expected,sort_keys=True) if expected is not None else isinstance(actual,dict) and actual.get('op')=='is_missing' and actual.get('fact','').startswith('unknown.')
        errors+=not ok;print('PASS' if ok else 'FAIL',repr(actual))
    print(f'{len(CASES)-errors}/{len(CASES)} direct-provider cases; total {elapsed:.3f}s; model={c.model}')
    return int(errors>0)
if __name__=='__main__':sys.exit(asyncio.run(main()))
