"""Single-writer session state machine. No await points inside money commits."""
import asyncio
import json
import logging
from collections import Counter
from dataclasses import dataclass

from .schema import OUT, IN, ContractError, fail
from .features import History, dt
from .evaluator import run_rules

log = logging.getLogger(__name__)


def ack():
    return {'decision': 'ACK', 'reason_codes': ['NONE'], 'matched_rules': [], 'actions': []}


def identity(event):
    # Delivery time may change on retry; retain it in the original event,
    # but exclude it from the normalized payload identity.
    return json.dumps({k: v for k, v in event.items() if k != 'received_at'}, sort_keys=True, ensure_ascii=True,
                      separators=(',', ':'), allow_nan=False)


class Ledger:
    def __init__(self, config):
        self.balances = {a['account_id']: a['balance'] for a in config['accounts']}
        self.owners = {a['account_id']: a['customer_id'] for a in config['accounts']}
        self.holds = {}
        self.frozen = set()
        self.fraud = set()
        self.capacity = config['hold_capacity_per_hour']
        self.used = Counter()
        self.history = History()
        self.default = config['rules']['default']
        self.rules = []

    def validate_account(self, event):
        if event['type'] not in OUT | IN:
            return
        account = event['account_id']
        if account not in self.balances:
            fail('UNKNOWN_ACCOUNT')
        if event.get('rail') == 'INTERNAL' and event['counterparty']['account_id'] not in self.balances:
            fail('UNKNOWN_ACCOUNT')
        if self.owners[account] != event['customer']['id']:
            fail()

    def verdict(self, event):
        ref = event['ref_seq']
        old = self.history.events.get(ref)
        if old is None:
            return
        held = self.holds.pop(ref, None)
        if held:
            sender, amount, recipient = held
            if event['verdict'] == 'FRAUD':
                self.balances[sender] += amount
            elif recipient is not None:
                self.balances[recipient] += amount
        if event['verdict'] == 'FRAUD' and old['type'] == 'TRANSFER':
            self.fraud.add(old['counterparty']['account_id'])

    def process(self, event):
        kind = event['type']
        if kind == 'ANALYST_VERDICT':
            self.verdict(event)
        result = self.money(event) if kind in OUT | IN else ack()
        # Every accepted event, including declined and held money, enters history.
        self.history.append(event)
        return result

    def money(self, event):
        kind = event['type']
        account, amount = event['account_id'], event['amount']
        decision, reasons, matches, actions = 'APPROVE', ['NONE'], [], []
        facts = None
        deltas = Counter()
        hold = None
        freeze_account = False
        hour = None
        if kind in IN:
            deltas[account] += amount
        elif account in self.frozen:
            decision, reasons = 'DECLINE', ['ACCOUNT_FROZEN']
        elif self.balances[account] < amount:
            decision, reasons = 'DECLINE', ['INSUFFICIENT_FUNDS']
        else:
            decision, reasons, matches, freeze_account, facts = run_rules(
                self.rules, self.default,
                lambda k: self.history.fact(k, event, self.balances, self.fraud))
            now = dt(event)
            hour = (now.date(), now.hour)
            if decision == 'HOLD' and self.used[hour] >= self.capacity:
                decision, reasons = 'APPROVE', ['HOLD_CAPACITY_EXCEEDED']
            if decision == 'DECLINE' and freeze_account:
                actions = [{'type': 'FREEZE', 'account_id': account}]
            recipient = event['counterparty']['account_id'] if event.get('rail') == 'INTERNAL' else None
            if decision in ('APPROVE', 'HOLD'):
                deltas[account] -= amount
            if decision == 'HOLD':
                hold = (account, amount, recipient)
            elif decision == 'APPROVE' and recipient is not None:
                deltas[recipient] += amount

        # Stage output before changing money. No await between mutation and cache.
        after = self.balances[account] + deltas[account]
        result = {
            'decision': decision, 'reason_codes': reasons, 'matched_rules': matches,
            'actions': actions, 'balance_after': after,
            'explanation': (f'{decision}: {", ".join(reasons)}; matched rules: '
                            f'{", ".join(matches) or "none"}; available balance {after} Taka.')
        }
        if facts is not None:
            result['facts'] = facts
            result['explanation'] += ' Facts: ' + json.dumps(facts, ensure_ascii=False, sort_keys=True)
        for account_id, change in deltas.items():
            self.balances[account_id] += change
        if hold is not None:
            self.used[hour] += 1
            self.holds[event['seq']] = hold
        if actions:
            self.frozen.add(account)
        return result


@dataclass
class Pending:
    identity: str
    event: dict
    future: asyncio.Future
    admitted: float


class Session:
    """Admission and commit execute atomically on one event loop.

    One task per active session drains the queue. Only compilation and actual
    gaps can await; a waiting request never holds a global or ledger lock.
    """
    def __init__(self, config, compiler, journal=None):
        self.ledger = Ledger(config)
        self.compiler = compiler
        self.journal = journal
        self.next = 1
        self.pending = {}
        self.completed = {}
        self.gap = config['gap_timeout_ms'] / 1000
        self.wake = asyncio.Event()
        self.task = None
        self.failed = False

    def recover(self, event, status, body, compiled):
        if status == 422:
            self.ledger.history.append(event)
        else:
            if status != 200:
                raise RuntimeError('unexpected persisted status')
            if event['type'] in ('SESSION_START', 'RULES_UPDATE'):
                if compiled is None:
                    raise RuntimeError('missing persisted AST')
                rs = self.ruleset(event)
                self.ledger.rules = compiled
                self.ledger.default = rs['default']
            if self.ledger.process(event) != body:
                raise RuntimeError('journal replay mismatch')
        self.completed[event['seq']] = (identity(event), status, body)
        self.next = event['seq'] + 1

    @staticmethod
    def ruleset(event):
        return event['config']['rules'] if event['type'] == 'SESSION_START' else event['rules']

    async def submit(self, event):
        self.ledger.validate_account(event)
        seq, key = event['seq'], identity(event)
        if seq in self.completed:
            old, status, body = self.completed[seq]
            if old != key:
                raise ContractError('PAYLOAD_MISMATCH', 409)
            return status, body
        if self.failed:
            raise ContractError('INTERNAL_ERROR', 500)
        if seq in self.pending:
            pending = self.pending[seq]
            if pending.identity != key:
                raise ContractError('PAYLOAD_MISMATCH', 409)
        else:
            if seq < self.next:
                raise ContractError('STALE_SEQ', 409)
            loop = asyncio.get_running_loop()
            pending = Pending(key, event, loop.create_future(), loop.time())
            self.pending[seq] = pending
            self.wake.set()
            if self.task is None or self.task.done():
                self.task = asyncio.create_task(self.drain())
        # A cancelled client must not cancel other waiters or the bank's commit.
        return await asyncio.shield(pending.future)

    async def process_pending(self, pending):
        event = pending.event
        compiled = None
        if event['type'] in ('SESSION_START', 'RULES_UPDATE'):
            ruleset = self.ruleset(event)
            remaining = 7.3 - (asyncio.get_running_loop().time() - pending.admitted)
            try:
                compiled = await asyncio.wait_for(self.compiler.compile(ruleset), min(5.5, max(.01, remaining)))
            except Exception as exc:
                log.warning('compilation failure: %s', type(exc).__name__)
                self.ledger.history.append(event)
                return 422, {'error': 'COMPILATION_FAILED'}, None
            self.ledger.rules = compiled
            self.ledger.default = ruleset['default']
        return 200, self.ledger.process(event), compiled

    async def drain(self):
        loop = asyncio.get_running_loop()
        deadline = None
        while self.pending:
            if self.next not in self.pending:
                if deadline is None:
                    # Time already spent by an accepted higher sequence counts.
                    # This also prevents 30 disjoint missing slots from taking 45s.
                    deadline = min(p.admitted for p in self.pending.values()) + self.gap
                remaining = deadline - loop.time()
                if remaining > 0:
                    self.wake.clear()
                    try:
                        await asyncio.wait_for(self.wake.wait(), remaining)
                    except asyncio.TimeoutError:
                        pass
                    continue
                self.next = min(self.pending)
            deadline = None
            seq = self.next
            pending = self.pending[seq]
            try:
                status, body, compiled = await self.process_pending(pending)
                if self.journal is not None:
                    self.journal.append(pending.event, status, body, compiled)
            except Exception:
                # A genuine internal/storage fault is not a valid bank decision.
                # Fence this session rather than continuing from uncertain state.
                log.exception('event commit failed; session fenced')
                self.failed = True
                for waiter in self.pending.values():
                    if not waiter.future.done():
                        waiter.future.set_result((500, {'error': 'INTERNAL_ERROR'}))
                self.pending.clear()
                break
            self.completed[seq] = (pending.identity, status, body)
            del self.pending[seq]
            self.next = seq + 1
            if not pending.future.done():
                pending.future.set_result((status, body))
        self.task = None


class Registry:
    def __init__(self, compiler, journal=None):
        self.sessions = {}
        self.compiler = compiler
        self.journal = journal
        if journal is not None:
            for event, status, body, compiled in journal.rows():
                sid = event['session_id']
                if sid not in self.sessions:
                    if event['type'] != 'SESSION_START':
                        raise RuntimeError('journal lacks session start')
                    self.sessions[sid] = Session(event['config'], compiler, journal)
                self.sessions[sid].recover(event, status, body, compiled)

    async def decide(self, event):
        sid = event['session_id']
        session = self.sessions.get(sid)
        if session is None:
            if event['type'] != 'SESSION_START':
                fail('UNKNOWN_SESSION')
            session = Session(event['config'], self.compiler, self.journal)
            self.sessions[sid] = session
        return await session.submit(event)
