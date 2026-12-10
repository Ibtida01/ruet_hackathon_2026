import unicodedata
from .schema import DECISIONS,REASONS
from .features import BUILTINS,FEATURES
OPS=frozenset('eq neq gt gte lt lte in not_in contains_any is_missing'.split())

def same(a,b): return type(a) is type(b) and a==b

def leaf(a,op,b):
    if op=='is_missing':return a is None
    if a is None:return False
    if op in ('eq','neq'):return type(a) is type(b) and (a==b if op=='eq' else a!=b)
    if op in ('gt','gte','lt','lte'):
        if type(a) is not int or type(b) is not int:return False
        return {'gt':a>b,'gte':a>=b,'lt':a<b,'lte':a<=b}[op]
    if op in ('in','not_in'):
        if type(b) is not list:return False
        found=any(same(a,v) for v in b)
        return found if op=='in' else not found
    if op=='contains_any':
        if type(a) is not str or type(b) is not list or any(type(v) is not str for v in b):return False
        norm=lambda s:unicodedata.normalize('NFC',s).lower()
        return any(norm(v) in norm(a) for v in b)
    return False

def evaluate(c,resolve):
    if 'all' in c:return all(evaluate(x,resolve) for x in c['all'])
    if 'any' in c:return any(evaluate(x,resolve) for x in c['any'])
    if 'not' in c:return not evaluate(c['not'],resolve)
    return leaf(resolve(c['fact']),c['op'],c.get('value'))

def references(c):
    if 'fact' in c:yield c['fact']
    elif 'not' in c:yield from references(c['not'])
    else:
        for x in c.get('all',c.get('any',[])):yield from references(x)

def validate_ast(r):
    def condition(c,depth=1):
        if depth>6 or type(c) is not dict:raise ValueError('condition depth/type')
        ks=set(c)
        if ks in ({'all'},{'any'}):
            children=next(iter(c.values()))
            if type(children) is not list or len(children)>100:raise ValueError('children')
            for child in children:condition(child,depth+1)
        elif ks=={'not'}:condition(c['not'],depth+1)
        elif ks=={'fact','op','value'}:
            if type(c['fact']) is not str or len(c['fact'])>256 or c['op'] not in OPS:raise ValueError('leaf')
            def scalar(v):return v is None or type(v) in (str,int,bool)
            v=c['value']
            if not (scalar(v) or type(v) is list and len(v)<=100 and all(map(scalar,v))):raise ValueError('value')
        else:raise ValueError('condition shape')
    if type(r) is not dict or set(r)!={'when','then','stop'} or type(r['stop']) is not bool:raise ValueError('rule shape')
    t=r['then']
    if type(t) is not dict or set(t)!={'decision','reason','freeze'} or t['decision'] not in DECISIONS or t['reason'] not in REASONS or type(t['freeze']) is not bool or (t['freeze'] and t['decision']!='DECLINE'):raise ValueError('outcome')
    condition(r['when']);return r

class OutcomePolicy:
    severity={'APPROVE':0,'HOLD':1,'DECLINE':2}
    @classmethod
    def combine(cls,matched,default):
        if not matched:return default['decision'],[default['reason']]
        outcomes=[r['then'] for r in matched]
        decision=max((x['decision'] for x in outcomes),key=cls.severity.get)
        # Organizer clarification: only the winning decision contributes reasons.
        reasons=list(dict.fromkeys(x['reason'] for x in outcomes if x['decision']==decision))
        return decision,[x for x in reasons if x!='NONE'] or ['NONE']

def run_rules(rules,default,resolve):
    values={k:resolve(k) for k in dict.fromkeys(k for r in rules for k in references(r['when']))}
    matched=[]
    for r in rules:
        if evaluate(r['when'],values.get):
            matched.append(r)
            if r['stop']:break
    decision,reasons=OutcomePolicy.combine(matched,default)
    freeze=decision=='DECLINE' and any(r['then']['decision']=='DECLINE' and r['then']['freeze'] for r in matched)
    return decision,reasons,[r['id'] for r in matched],freeze,{k:v for k,v in values.items() if k in BUILTINS or k in FEATURES}
