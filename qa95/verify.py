#!/usr/bin/env python3
"""QA95 BAAB verifier layered on QA91's pinned timing, marker and control checks."""
import copy
import json
import math
import subprocess
import sys
from pathlib import Path

PIN = '70513a14ad37366c78b2c255b2360dbd83cd5110'
QA94_PIN = '66d14fdcd718b83e7c6a0d6752ebc9bc902abf67'
BASE = 'fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
ORDER = ('B', 'A', 'A', 'B')


def pinned(path):
    return subprocess.check_output(['git', 'show', f'{PIN}:{path}'], text=True)


qa91 = {'__name__': 'qa94_import'}
exec(compile(pinned('qa91/verify.py'), f'{PIN}:qa91/verify.py', 'exec'), qa91)
qa94 = {'__name__': 'qa95_cross_order_test'}
qa94_source = subprocess.check_output(['git', 'show', f'{QA94_PIN}:qa94/verify.py'], text=True)
exec(compile(qa94_source, f'{QA94_PIN}:qa94/verify.py', 'exec'), qa94)


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def validate(row, run_inherited=True):
    require(row.get('base') == BASE, 'wrong fixed product base')
    require(row.get('speed') == 1, 'speed must be 1x')
    require(row.get('order') == list(ORDER), 'order must be BAAB (reject ABBA and all other orders)')
    require(row.get('window_ms') == 1000, 'fixed window protocol mismatch')
    require(row.get('qaEarly') is False, 'early output association must remain disabled')
    require(row.get('replay_ids_checked') == 720, 'expected 4 x 180 replay markers')
    require(row.get('capture_ids_checked') == 720, 'expected separate 4 x 180 capture markers')
    trials = row.get('trials')
    require(isinstance(trials, list) and len(trials) == 4, 'exactly four fresh processes required')
    windows = []
    pids = []
    measured = []
    for index, (t, condition) in enumerate(zip(trials, ORDER), 1):
        prefix = f'trial {index}: '
        require(t.get('condition') == condition, prefix + 'condition/order mismatch')
        require(t.get('mode') == 'standard', prefix + 'mode must be standard (qaEarly false)')
        warm = t.get('warmup')
        require(isinstance(warm, dict), prefix + 'missing effective warm-up measurements')
        require(warm.get('performed') is (condition == 'B'), prefix + 'A/B contamination')
        require(warm.get('player_same') is True and warm.get('muted') is True,
                prefix + 'warm-up must use the same muted player')
        require(warm.get('played') is False, prefix + 'warm-up must never play')
        require(warm.get('clip') == 'Y+256', prefix + 'warm-up clip identity')
        require(warm.get('current_item_nil') is True, prefix + 'player item was not confirmed nil')
        start, end = warm.get('window_start'), warm.get('window_end')
        actual = warm.get('window_ms')
        require(all(isinstance(x, (int, float)) and math.isfinite(x) for x in (start, end, actual)),
                prefix + 'invalid window timestamps')
        require(end >= start and abs(actual - (end - start) * 1000) < 0.1,
                prefix + 'window duration does not match recorded endpoints')
        require(abs(actual - 1000) <= 35, prefix + 'effective pre-feed window outside 1 s tolerance')
        windows.append(actual)
        ready, cost = warm.get('ready_ms'), warm.get('cost_ms')
        require(isinstance(ready, (int, float)) and math.isfinite(ready), prefix + 'missing warm-up readiness timing')
        require(isinstance(cost, (int, float)) and math.isfinite(cost), prefix + 'missing warm-up cost')
        if condition == 'A':
            require(ready == -1 and cost == 0 and warm.get('item_removed') is False,
                    prefix + 'control must only wait; no warm-up item')
        else:
            require(0 <= ready <= 250 and abs(ready - cost) < 0.1,
                    prefix + 'B readiness/cost exceeded 250 ms or disagrees')
            require(warm.get('item_removed') is True, prefix + 'B item removal not confirmed')
        require(t.get('process_new') is True, prefix + 'not a fresh process')
        require(type(t.get('pid')) is int and t['pid'] > 0, prefix + 'missing process identifier')
        pids.append(t['pid'])
        require(isinstance(t.get('request'), (int, float)) and math.isfinite(t['request']),
                prefix + 'missing cue request timestamp')
        require(isinstance(t.get('plan_ms'), (int, float)) and math.isfinite(t['plan_ms']) and t['plan_ms'] >= 0,
                prefix + 'missing separate plan-to-request cost')
        measured.append(qa91['check'](t, 'standard'))
        if run_inherited:
            qa91['controls'](t, 'standard')
    require(len(set(pids)) == 4, 'trials did not run in four distinct processes')
    require(max(windows) - min(windows) <= 15, 'A/B pre-feed windows are not matched within 15 ms')
    return measured


def negative_tests(row):
    mutations = []
    bad = copy.deepcopy(row); bad['order'] = ['A', 'A', 'B', 'B']; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['mode'] = 'early'; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['warmup']['ready_ms'] = 251; bad['trials'][0]['warmup']['cost_ms'] = 251; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['warmup']['current_item_nil'] = False; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['warmup']['item_removed'] = False; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][1]['warmup']['performed'] = True; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['warmup']['played'] = True; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['condition'] = 'A'; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['warmup']['window_ms'] += 50; mutations.append(bad)
    bad = copy.deepcopy(row); bad['replay_ids_checked'] = 180; mutations.append(bad)
    bad = copy.deepcopy(row); bad['capture_ids_checked'] = 180; mutations.append(bad)
    bad = copy.deepcopy(row); bad['trials'][0]['ids'][50] = 257; mutations.append(bad)
    rejected = 0
    for i, candidate in enumerate(mutations, 1):
        try:
            validate(candidate, run_inherited=False)
        except (AssertionError, TypeError, KeyError):
            rejected += 1
        else:
            raise AssertionError(f'QA95 negative control {i} was accepted')
    return rejected


def historical_qa94():
    text = subprocess.check_output(['git', 'show', f'{QA94_PIN}:qa94/evidence/native.json'], text=True)
    return json.loads(text)


def protocol_fixture():
    # Protocol-only BAAB fixture derived in memory from pinned QA94 ABBA JSON.
    row = historical_qa94()
    row['order'] = list(ORDER)
    row['trials'] = [row['trials'][1], row['trials'][0], row['trials'][3], row['trials'][2]]
    return row


def cross_order_tests(row):
    # Exercise the actual historical ABBA JSON and verify both validators reject the opposite order.
    abba = historical_qa94()
    qa94['validate'](abba, run_inherited=False)
    try:
        validate(abba, run_inherited=False)
    except (AssertionError, TypeError, KeyError):
        pass
    else:
        raise AssertionError('QA95 accepted pinned QA94 ABBA JSON')
    try:
        qa94['validate'](row, run_inherited=False)
    except (AssertionError, TypeError, KeyError):
        pass
    else:
        raise AssertionError('pinned QA94 accepted BAAB')
    return 2


def verify(row):
    measurements = validate(row)
    print('QA91 qa91.check + controls: 4 standard trials; replay markers 4 x 180; capture markers 4 x 180.')
    for i, (condition, pair) in enumerate(zip(ORDER, measurements), 1):
        reader, kernel = pair
        trial = row['trials'][i-1]
        warm = trial['warmup']
        print(f'{i} {condition}: warm-up cost {warm["cost_ms"]:.3f} ms, window {warm["window_ms"]:.3f} ms; '
              f'plan-to-request {trial["plan_ms"]:.3f} ms; ready {reader["ready"]:.3f}; '
              f'copy {reader["firstCopy"]:.3f}; write {reader["written"]:.3f}; '
              f'ID1 kernel {kernel["opening"]:.3f}; ID2 kernel {kernel["motion"]:.3f}; '
              f'ID2 reader {reader["motion"]:.3f}; max gap kernel/read {kernel["gap"]:.3f}/{reader["gap"]:.3f} ms; '
              f'hold {reader["hold"]}; black {reader["black"]}')
    print(f'{negative_tests(row)} QA95-specific negative controls rejected; QA91 inherited controls passed.')
    print(f'{cross_order_tests(row)} cross-order checks passed: QA95 rejects ABBA; pinned QA94 rejects BAAB.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('do not use -O')
    if len(sys.argv) == 2 and sys.argv[1] == '--protocol-fixture':
        verify(protocol_fixture())
    else:
        path = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name('native.json')
        verify(json.loads(path.read_text()))
