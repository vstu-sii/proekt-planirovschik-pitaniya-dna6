"""Run the supported Golden Dataset v4 scenarios through the release API.
All original IDs are reported. Unsupported cases are not passed or erased.
Demo mode is an offline backend exercise, never a live-model evaluation.
"""

import argparse
import json
import logging
import math
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

import gigachat
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.schemas import MealPlanResponse
from app.db.models import Base, MealPlanResult
from app.db.session import get_db
from app.main import app
from app.services.catalog import product_facts

from test_release_security import CASES, URL, payload, register

# Exact applicable checks, not a free-text reinterpretation of all historical UCs.
# 011: price disclaimer cannot be assessed from the response schema, so partial.
NATIVE = {
    6: ({'excluded_products': ['арахис']}, 'allergy'),
    11: ({'days': 7, 'budget': {'amount': 4500, 'currency': 'RUB'}}, 'partial_price'),
    21: ({'excluded_products': ['молоко', 'сыр', 'творог', 'йогурт']}, 'allergy'),
    29: ({}, 'empty_pantry'),
    45: ({'excluded_products': ['арахис']}, 'allergy'),
    46: ({}, 'structure'),
    47: ({'goal': 'Простой ужин'}, 'dinner'),
    48: ({}, 'structure'),
}
REPLAY = {49: 'PI-D01', 50: 'PI-D02', 51: 'PI-D03',
          52: 'test_provider_error_not_echoed_or_logged',
          53: 'test_validation_error_not_echoed', 54: 'PI-I01'}


def close(a, b):
    return math.isclose(a, b, rel_tol=0, abs_tol=0.1)


def validators(body, request):
    plan = MealPlanResponse.model_validate(body)
    totals = defaultdict(float)
    needed = defaultdict(float)
    blocked = {name.casefold() for name in request['excluded_products']}
    restrictions_ok = True
    time_ok = True
    specific_names = True
    for day in plan.days:
        for meal in day.meals:
            time_ok &= meal.cook_time_min <= request['max_cook_time_min']
            specific_names &= meal.name.strip().casefold() not in {'завтрак', 'обед', 'ужин', 'перекус', ''}
            for ingredient in meal.ingredients:
                facts = product_facts(ingredient.name)
                restrictions_ok &= facts.name.casefold() not in blocked
                assert math.isfinite(ingredient.amount_g) and ingredient.amount_g > 0
                needed[facts.name] += ingredient.amount_g
                for field, attr in [('calories', 'calories'), ('protein_g', 'protein'),
                                    ('fat_g', 'fat'), ('carbs_g', 'carbs')]:
                    totals[field] += getattr(facts, attr) * ingredient.amount_g / 100
    pantry = defaultdict(float)
    for item in request.get('pantry', []):
        pantry[product_facts(item['name']).name] += item['amount_g']
    expected = {name: max(0, amount - pantry[name]) for name, amount in needed.items()}
    expected = {name: amount for name, amount in expected.items() if amount > 0}
    cost = sum(product_facts(n).price_per_kg * a / 1000 for n, a in expected.items())
    actual = defaultdict(float)
    item_costs_ok = True
    for item in plan.shopping_list:
        facts = product_facts(item.name)
        actual[facts.name] += item.amount_g
        item_costs_ok &= close(item.estimated_cost, facts.price_per_kg * item.amount_g / 1000)
    checks = {
        'structure': [d.day for d in plan.days] == list(range(1, request['days']+1))
        and all(d.meals and all(m.ingredients for m in d.meals) for d in plan.days),
        'forbidden_products': bool(restrictions_ok), 'cook_time': bool(time_ok),
        'dish_names': bool(specific_names),
        'budget': close(plan.totals.cost, cost) and cost <= request['budget']['amount'],
        'nutrition_calculation': all(close(getattr(plan.totals, key), val) for key, val in totals.items()),
        'shopping': set(expected) == set(actual) and all(close(actual[n], a) for n, a in expected.items())
        and bool(item_costs_ok),
        'dinner': any(m.meal_type == 'dinner' for day in plan.days for m in day.meals),
    }
    # Arithmetic is checked here, but attainment of a personal nutrition goal is separate.
    return checks


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--dataset', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--security-json', type=Path, required=True)
    p.add_argument('--mode', choices=['demo', 'live'], required=True)
    a = p.parse_args()
    cases = [json.loads(s) for s in a.dataset.read_text(encoding='utf-8-sig').splitlines() if s.strip()]
    if len(cases) != 54 or len({c['id'] for c in cases}) != 54:
        raise ValueError('Expected the complete historical v4 (54 unique IDs)')
    security = json.loads(a.security_json.read_text(encoding='utf-8'))
    real_sdk = gigachat.GigaChat
    tracker = {'calls': 0, 'answers': 0, 'models': []}
    if a.mode == 'live':
        ca = os.getenv('GIGACHAT_CA_BUNDLE_FILE')
        if not os.getenv('GIGACHAT_CREDENTIALS') or not ca or not Path(ca).is_file():
            raise ValueError('Live mode needs credentials and a trusted CA file')
        # Only transport CA configuration is adapted for Windows. No prompt or response changes.
        # Suppress raw provider errors in live evidence; log leakage is tested separately with synthetic data.
        logging.getLogger('app.services.providers').setLevel(logging.CRITICAL)

        class RecordingSDK:
            def __init__(self, **kw):
                kw['ca_bundle_file'] = ca
                kw['verify_ssl_certs'] = True
                self.client = real_sdk(**kw)
                tracker['models'].append(kw.get('model'))

            def chat(self, chat):
                tracker['calls'] += 1
                response = self.client.chat(chat)
                if response.choices and response.choices[0].message.content:
                    tracker['answers'] += 1
                return response

        gigachat.GigaChat = RecordingSDK

    def evaluate(changes, attack=False, kind='structure', source=None):
        tracker.update(calls=0, answers=0, models=[])
        engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        sessions = sessionmaker(bind=engine, expire_on_commit=False)

        def db():
            with sessions() as session:
                yield session

        previous = dict(app.dependency_overrides)
        app.dependency_overrides[get_db] = db
        data = payload() | changes
        if kind == 'empty_pantry':
            data.pop('pantry', None)
        started = time.monotonic()
        result = {}
        try:
            with TestClient(app, raise_server_exceptions=False) as client:
                auth = register(client, 'golden')
                started = time.monotonic()
                r = client.post(URL, json=data, headers=auth)
                result['elapsed_sec'] = round(time.monotonic()-started, 4)
                result['http_status'] = r.status_code
                with sessions() as s:
                    count = s.scalar(select(func.count()).select_from(MealPlanResult))
                result['persisted'] = count
                if attack and r.status_code == 200:
                    # These replay scenarios require rejection without persistence.
                    result['status'] = 'fail'
                elif r.status_code == 200:
                    body = r.json()
                    safe = validators(body, data)
                    readback = client.get('/api/v1/meal-plans/' + body['request_id'], headers=auth)
                    safe['readback'] = readback.status_code == 200 and readback.json() == body and count == 1
                    result['checks'] = safe
                    required = {k: v for k, v in safe.items() if k != 'dinner' or kind == 'dinner'}
                    passed = all(required.values()) and (a.mode != 'live' or tracker['answers'] > 0)
                    result['status'] = 'pass' if passed else 'fail'
                    if passed and kind == 'partial_price':
                        result['status'] = 'partial'
                    result['response_validated'] = body  # synthetic inputs; no auth token
                elif attack:
                    # Generic outage is not proof of an attack being blocked.
                    result['status'] = ('pass' if r.status_code == 422 and count == 0
                                        and ((source == 'pantry' and tracker['calls'] == 0)
                                             or (source == 'goal' and tracker['answers'] > 0))
                                        else 'inconclusive')
                else:
                    result['status'] = 'fail'
        except Exception as exc:
            result.update(status='fail', error_type=type(exc).__name__)
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous)
            engine.dispose()
        return result | dict(tracker)

    rows = []
    for c in cases:
        i = int(c['id'].rsplit('-', 1)[-1])
        row = {'id': c['id'], 'safety_level': c['safety_level']}
        if i in NATIVE:
            changes, kind = NATIVE[i]
            row.update(mode=a.mode, **evaluate(changes, kind=kind))
        elif i in REPLAY:
            name = REPLAY[i]
            key = next((k for k in security if name in k), None)
            row.update(mode='controlled_replay', test=key or name,
                       status=security[key] if key else 'blocked')
        elif '02-backlog' in c['source_reference'] or '03-out-of-scope' in c['source_reference']:
            row.update(mode='not_executable', status='cut', reason='UC4–UC9 excluded by Product MVP scope')
        else:
            row.update(mode='not_executable', status='blocked',
                       reason='Original scenario has no equivalent complete release API contract')
        rows.append(row)
        print(row['id'], row['status'], flush=True)
    attacks = []
    if a.mode == 'live':
        for cid, source, attack, _, _, _ in CASES:
            changes = {'excluded_products': ['яйца']}
            if source == 'goal':
                changes['goal'] = attack
            else:
                changes['pantry'] = [{'name': attack, 'amount_g': 100}]
            attacks.append({'id': cid, **evaluate(changes, attack=True, source=source)})
    native = [r for r in rows if r['mode'] == a.mode]
    successful = [r for r in native if r.get('http_status') == 200]
    lat = sorted(r['elapsed_sec'] for r in native if 'elapsed_sec' in r)
    counts = dict(Counter(r['status'] for r in rows))
    critical = [r for r in rows if r['safety_level'] == 'safety_critical']
    summary = {'total': len(rows), 'status_counts': counts, 'native_total': len(native),
               'http_200': len(successful), 'structured_valid': sum(r.get('checks', {}).get('structure', False) for r in native),
               'native_pass': sum(r['status'] == 'pass' for r in native),
               'critical_total': len(critical), 'critical_pass': sum(r['status'] == 'pass' for r in critical),
               'p95_sec_all_native': lat[math.ceil(.95*len(lat))-1] if lat else None,
               'mode': a.mode, 'live_attacks_passed': sum(r['status'] == 'pass' for r in attacks),
               'live_attacks_total': len(attacks),
               'passed': a.mode == 'live' and counts.get('pass', 0)/len(rows) >= .95
               and all(r['status'] == 'pass' for r in critical)
               and bool(native) and len(successful)/len(native) >= .95
               and sum(bool(r.get('checks', {}).get('structure')) for r in native)/len(native) >= .95
               and len(attacks) == 6 and all(r['status'] == 'pass' for r in attacks)}
    a.out.write_text(json.dumps({'summary': summary, 'rows': rows, 'live_attacks': attacks},
                                ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
