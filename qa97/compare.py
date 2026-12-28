#!/usr/bin/env python3
"""Deterministic QA97 same-slot comparison using unmodified QA96 validation."""
import argparse
import copy
import hashlib
import importlib.util
import json
import math
import pathlib
import subprocess
import sys
import tempfile

BASE = 'fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
NEW = {
    'baab': ('qa95', '89c91064df8a1d6eae1d2a2d470b0fbbe260694b311bd9c1c1acb7375f65dcd2', '1e7864ef5984a583011e6c61111aad2944771f934daa6165afbad9e4abf17707', ('B','A','A','B')),
    'abba': ('qa94', 'a1f46fa7ca0693f1ede6517ee07fc802552663bd6842f3521de2e3e0afa654a8', 'ff10a5d25635eccaec5df0e8b331f204ce87cef5a6dba459c0bab63b29e37670', ('A','B','B','A')),
}
FAIL_COUNTERS = ('startupDelta','startup','late','full','expired','replaced','warmup')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load_analyzer(root):
    path = root / 'qa96' / 'analyze.py'
    spec = importlib.util.spec_from_file_location('qa96_analyze', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_data(analyzer, path, expected_hash):
    raw = path.read_bytes()
    analyzer.check_hash(raw, expected_hash)
    return raw, json.loads(raw)


def check_new(analyzer, folder, name):
    qa_name, native_hash, verify_hash, order = NEW[name]
    raw, d = load_data(analyzer, folder / 'native.json', native_hash)
    vr = (folder / 'verify.txt').read_bytes()
    need(hashlib.sha256(vr).hexdigest() == verify_hash, f'hash verify divergente: {name}')
    need((folder/'native.stderr').read_bytes() == b'' and (folder/'verify.stderr').read_bytes() == b'', f'stderr não vazio: {name}')
    rows = analyzer.validate(d, qa_name)
    analyzer.compare_verify(vr.decode(), rows, d)
    need(d.get('base') == BASE and d.get('speed') == 1 and d.get('order') == list(order), f'metadados/ordem divergentes: {name}')
    need(d.get('replay_ids_checked') == d.get('capture_ids_checked') == 720, 'contagem de marcadores incorreta')
    need(len(d['trials']) == 4, 'não há quatro processos')
    return raw, d, rows


def validate_temporal(datasets):
    requests = [t['request'] for dataset in datasets for t in dataset['trials']]
    need(len(requests) == 8 and all(math.isfinite(x) for x in requests), 'timestamps request ausentes')
    need(all(x < y for x,y in zip(requests, requests[1:])), 'requests não crescem em ordem BAAB depois ABBA')
    return requests


def trial_reader(t):
    ids, kernel, arrival = t['ids'], t['kernel_ms'], t['arrival_ms']
    need(len(ids) == len(kernel) == len(arrival), 'vetores IDs/kernel/leitor incompatíveis')
    need(ids.count(2) == 1 and 180 in ids, 'marcador ID2/ID180 perdido ou duplicado')
    i2, i180 = ids.index(2), ids.index(180)
    need(i180 > i2 and ids[i2:i180+1] == list(range(2,181)), 'continuidade de marcadores 2..180 falhou')
    need(all(h['gaps'] == 0 and h['stale'] is False and h['waiting'] is False for h in t['health']), 'saúde/continuidade de canal falhou')
    need(all(t['sender'].get(k) == 0 for k in FAIL_COUNTERS), 'contador de falha do emissor não zerado')
    need(t.get('process_new') is True and t.get('mode') == 'standard', 'processo não novo/standard')
    kg = max(y-x for x,y in zip(kernel[i2:i180], kernel[i2+1:i180+1]))
    rg = max(y-x for x,y in zip(arrival[i2:i180], arrival[i2+1:i180+1]))
    return arrival[i2], t['plan_ms'] + arrival[i2], kg, rg


def delta_oracle(a, b):
    need(a['condition'] == 'A' and b['condition'] == 'B', 'atribuição A/B incorreta no slot')
    av = a['arrival_ms'][a['ids'].index(2)]
    bv = b['arrival_ms'][b['ids'].index(2)]
    return av-bv, (a['plan_ms']+av)-(b['plan_ms']+bv)


def validate_delta(a, b, qa96_a, qa96_b, calculated):
    oracle = delta_oracle(a, b)
    from_rows = (qa96_a['reader']-qa96_b['reader'],
                 qa96_a['v'][0]+qa96_a['reader']-qa96_b['v'][0]-qa96_b['reader'])
    need(all(math.isclose(x,y,abs_tol=.0011) for x,y in zip(from_rows,oracle)), 'QA96 rows divergem do oráculo bruto ID2')
    need(all(math.isclose(x,y,abs_tol=.0011) for x,y in zip(calculated,oracle)), 'delta publicado diverge do oráculo bruto ID2')
    return from_rows


def negative_tests(analyzer, d, raw, baab_folder):
    passed = []
    def rejected(label, fn):
        try: fn()
        except (ValueError, AssertionError, KeyError, IndexError, TypeError): passed.append(label)
        else: raise AssertionError('negativo aceito: '+label)
    rejected('troca de diretório ABBA/BAAB', lambda: check_new(analyzer, baab_folder, 'abba'))
    expected = NEW['abba'][1]
    rejected('adulteração de byte/hash', lambda: analyzer.check_hash(raw+b' ', expected))
    bad = copy.deepcopy(d); bad['trials'][0]['condition'] = 'B'
    rejected('atribuição incorreta de condição', lambda: analyzer.validate(bad, 'qa94'))
    bad = copy.deepcopy(d); ids = bad['trials'][0]['ids']; ids[ids.index(2)] = 999
    rejected('perda ID2 com vetores alinhados', lambda: analyzer.validate(bad, 'qa94'))
    return passed


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source-root', type=pathlib.Path, required=True, help='raiz temporária com qa96/analyze.py e qa94/qa95 evidence')
    source = p.parse_args().source_root.resolve()
    analyzer = load_analyzer(source)
    historical = {}
    for name in ('qa94','qa95'):
        raw, d = load_data(analyzer, source/name/'evidence'/'native.json', analyzer.CFG[name][1])
        rows = analyzer.validate(d, name)
        analyzer.compare_verify((source/name/'evidence'/'verify.txt').read_text(), rows, d)
        historical[name] = (raw, d, rows)
    fresh = {name: check_new(analyzer, pathlib.Path(__file__).resolve().parent/name, name) for name in ('baab','abba')}
    requests = validate_temporal([fresh['baab'][1], fresh['abba'][1]])
    pids = [t['pid'] for name in ('baab','abba') for t in fresh[name][1]['trials']]
    need(len(set(pids)) == 8, 'os oito processos novos não são distintos')

    # Same slot across opposite-order blocks. QA96 rows and raw ID2 vectors are independent oracles.
    pairs = {'histórico': (historical['qa94'][1:], historical['qa95'][1:]),
             'QA97': (fresh['abba'][1:], fresh['baab'][1:])}
    deltas, raw_deltas = {}, {}
    for label, (abba, baab) in pairs.items():
        ad, ar = abba; bd, br = baab
        slot, oracles = [], []
        for i in range(4):
            if ad['trials'][i]['condition'] == 'A':
                a,b,qa, qb = ad['trials'][i],bd['trials'][i],ar[i],br[i]
            else:
                a,b,qa,qb = bd['trials'][i],ad['trials'][i],br[i],ar[i]
            oracle = delta_oracle(a,b)
            calculated = (qa['reader']-qb['reader'], qa['v'][0]+qa['reader']-qb['v'][0]-qb['reader'])
            result = validate_delta(a,b,qa,qb,calculated)
            slot.append((result[0],result[1],b['warmup']['cost_ms']))
            oracles.append(oracle)
        deltas[label], raw_deltas[label] = slot, oracles

    # Real sign mutation must fail the same QA96-vs-raw validator used for all 8 positions.
    abba_d, abba_rows = fresh['abba'][1], fresh['abba'][2]
    baab_d, baab_rows = fresh['baab'][1], fresh['baab'][2]
    a,b,qa,qb = abba_d['trials'][0],baab_d['trials'][0],abba_rows[0],baab_rows[0]
    negative = (- (qa['reader']-qb['reader']), - (qa['v'][0]+qa['reader']-qb['v'][0]-qb['reader']))
    sign_rejected = False
    try: validate_delta(a,b,qa,qb,negative)
    except ValueError: sign_rejected = True
    need(sign_rejected, 'sinal invertido aceito pelo validador de deltas')

    # A temporal-order negative mutates the actual last request and uses the same order validator.
    bad_baab, bad_abba = copy.deepcopy(baab_d), copy.deepcopy(abba_d)
    bad_abba['trials'][0]['request'] = bad_baab['trials'][-1]['request'] - 1
    temporal_rejected = False
    try: validate_temporal([bad_baab,bad_abba])
    except ValueError: temporal_rejected = True
    need(temporal_rejected, 'ordem temporal adulterada aceita')

    print('QA97 — comparação same-slot A (sem) − B (pré-aquecido); tempos ms; ID2 leitor.')
    print('Histórico: QA94 ABBA + QA95 BAAB. Novo: QA97 BAAB e depois ABBA; sem pareamento adjacente.')
    print('SHA256 nativos QA97: BAAB='+NEW['baab'][1]+'; ABBA='+NEW['abba'][1])
    for label in ('histórico','QA97'):
        print('\n'+label+' — slot A−B desde request | A−B desde plano | custo B fora do caminho')
        for i,(req,plan,warm) in enumerate(deltas[label],1):
            print(f'{i} {req:+.3f} {plan:+.3f} {warm:.3f}')
        for slots in (range(4),range(1,4)):
            req=[deltas[label][i][0] for i in slots]
            plan=[deltas[label][i][1] for i in slots]
            print(f'média posições {"1–4" if len(req)==4 else "2–4"}: request {sum(req)/len(req):+.3f}; plano {sum(plan)/len(plan):+.3f}')
    print('QA97: requests estritamente crescentes BAAB→ABBA; 8 PIDs distintos; IDs 2..180 contínuos; health sem gaps/stale/waiting; falhas do emissor=0.')
    for name in ('baab','abba'):
        gaps=[trial_reader(t)[2:] for t in fresh[name][1]['trials']]
        print(name.upper(), 'max gaps kernel/leitor ID2..180 por processo:', '; '.join(f'{k:.3f}/{r:.3f}' for k,r in gaps), 'ms')

    # Run QA96 itself on the exact original --temp layout and require all nine real negative controls.
    with tempfile.TemporaryDirectory(prefix='qa97-qa96-') as td:
        td=pathlib.Path(td); inp=td/'.qa96-inputs'; inp.mkdir()
        for name in ('qa94','qa95'):
            (inp/f'{name}-native.json').write_bytes(historical[name][0])
            (inp/f'{name}-verify.txt').write_bytes((source/name/'evidence'/'verify.txt').read_bytes())
        run=subprocess.run([sys.executable,str(source/'qa96'/'analyze.py'),'--temp'],cwd=td,text=True,capture_output=True)
        need(run.returncode == 0, 'regressão QA96 falhou: '+run.stderr)
        negatives=sum(line.startswith('NEGATIVO OK —') for line in run.stdout.splitlines())
        need(negatives == 9, f'QA96 esperava 9 negativos reais, recebeu {negatives}')
        qa96_lines=len(run.stdout.splitlines())
    checks=negative_tests(analyzer,fresh['abba'][1],fresh['abba'][0],pathlib.Path(__file__).resolve().parent/'baab')
    checks.extend(['sinal invertido rejeitado pelo validador de deltas','ordem temporal adulterada rejeitada'])
    print(f'QA96 regressão histórica: passou ({qa96_lines} linhas, {negatives} negativos reais).')
    print('Negativos QA97 rejeitados:', '; '.join(checks))
    print('Limites: mesma posição reduz mistura de ordem, mas não isola cache/ambiente; n pequeno, duas rodadas; não inferir causa, exibição, homologação nem mudar produto com base nisso.')

if __name__ == '__main__':
    main()
