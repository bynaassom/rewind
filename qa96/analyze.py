#!/usr/bin/env python3
"""Analyse pinned synthetic QA94/QA95 native timing samples."""
import hashlib
import json
import math
import pathlib
import re
import sys

BASE = 'fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
CFG = {
    'qa94': ('qa94', '576e71969aedb0a4b41c407e8d8d14e9e059862a4b425e86e37b65072d029454', 'ABBA'),
    'qa95': ('qa95', '9ae4302a11a890d457e605ac47ee25678e4b61a67bb244dbbb60de4cd0bb1879', 'BAAB'),
}
FIELDS = ['plan_ms', 'request→ready', 'ready→copy', 'copy→written', 'written→ID1', 'ID1→ID2', 'ID2 kernel→leitor']
TOL = .0011


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def close(a, b):
    return abs(a - b) <= TOL


def check_hash(raw, expected):
    actual = hashlib.sha256(raw).hexdigest()
    need(actual == expected, f'sha256 divergente: esperado {expected}, obtido {actual}')
    return actual


def validate(d, name):
    _, _, order = CFG[name]
    need(d.get('base') == BASE and d.get('speed') == 1, 'base/speed inválidos')
    need(''.join(d.get('order', [])) == order and d.get('qaEarly') is False, 'ordem/condição inválidas')
    need(d.get('window_ms') == 1000, 'janela inválida')
    need(d.get('replay_ids_checked') == 720 and d.get('capture_ids_checked') == 720, 'contagens inválidas')
    ts = d.get('trials', [])
    need(len(ts) == 4 and [t.get('condition') for t in ts] == list(order), 'sequência/quantidade inválida')
    rows = []
    for t in ts:
        s, ids, k, a, w = t['stages_ms'], t['ids'], t['kernel_ms'], t['arrival_ms'], t['warmup']
        need(t.get('mode') == 'standard', 'modo do trial inválido')
        need(len(ids) == len(k) == len(a) > 0, 'vetores incompatíveis')
        nums = [t['plan_ms'], w['cost_ms'], w['window_ms'], s['ready'], s['firstCopy'], s['written'], *k, *a]
        need(all(isinstance(x, (int, float)) and math.isfinite(x) for x in nums), 'tempo não finito')
        need(w['window_ms'] >= 1000 and w['cost_ms'] >= 0 and isinstance(w['performed'], bool), 'warm-up inválido')
        expected_warm = t['condition'] == 'B'
        need(w['performed'] == expected_warm, 'warm-up não corresponde à condição A/B')
        need((w['performed'] and w['cost_ms'] > 0) or (not w['performed'] and w['cost_ms'] == 0), 'custo/execução warm-up divergentes')
        i1, i2 = ids.index(1), ids.index(2)
        need(i2 > i1, 'ordem de IDs inválida')
        # Cronologia observada nestes registros; ready não é uma regra geral.
        points = [s['ready'], s['firstCopy'], s['written'], k[i1], k[i2], a[i2]]
        need(all(x >= 0 for x in points) and all(x <= y for x, y in zip(points, points[1:])), 'cronologia observada inválida')
        vals = [t['plan_ms'], s['ready'], s['firstCopy'] - s['ready'], s['written'] - s['firstCopy'], k[i1] - s['written'], k[i2] - k[i1], a[i2] - k[i2]]
        need(all(math.isfinite(x) and x >= 0 for x in vals), 'duração inválida')
        need(close(sum(vals[1:]), a[i2]) and close(sum(vals), t['plan_ms'] + a[i2]), 'soma de durações divergente')
        rows.append({'cond': t['condition'], 'v': vals, 'warm': w['cost_ms'], 'reader': a[i2]})
    return rows


VERIFY_RE = re.compile(r'^(\d+) ([AB]): warm-up cost ([\d.]+) ms, window ([\d.]+) ms; plan-to-request ([\d.]+) ms; ready ([\d.]+); copy ([\d.]+); write ([\d.]+); ID1 kernel ([\d.]+); ID2 kernel ([\d.]+); ID2 reader ([\d.]+);')


def compare_verify(verify, rows, d):
    lines = [x for x in verify.splitlines() if re.match(r'^\d+ [AB]:', x)]
    need(len(lines) == 4, 'verify publicado sem quatro linhas de trials')
    for i, line in enumerate(lines):
        m = VERIFY_RE.match(line)
        need(m is not None, 'formato verify não reconhecido: ' + line)
        ix, cond, *printed = m.groups()
        printed = [float(x) for x in printed]
        r, t = rows[i], d['trials'][i]
        v = r['v']
        direct = [r['warm'], t['warmup']['window_ms'], v[0], v[1], v[1] + v[2], v[1] + v[2] + v[3], v[1] + v[2] + v[3] + v[4], sum(v[1:6]), r['reader']]
        need(int(ix) == i + 1 and cond == r['cond'], f'índice/condição verify diverge no trial {i + 1}')
        need(all(close(x, y) for x, y in zip(printed, direct)), f'tempos verify divergem no trial {i + 1}')


def read_source(name, use_temp):
    folder, expected, _ = CFG[name]
    if use_temp:
        jp = pathlib.Path('.qa96-inputs') / (name + '-native.json')
        vp = pathlib.Path('.qa96-inputs') / (name + '-verify.txt')
    else:
        jp = pathlib.Path(folder) / 'evidence/native.json'
        vp = pathlib.Path(folder) / 'evidence/verify.txt'
    raw = jp.read_bytes()
    check_hash(raw, expected)
    d = json.loads(raw)
    rows = validate(d, name)
    verify = vp.read_text()
    compare_verify(verify, rows, d)
    return raw, rows, verify


def reject(label, fn):
    try:
        fn()
    except (ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError):
        print('NEGATIVO OK —', label)
        return
    raise AssertionError('negativo não rejeitado: ' + label)


def main():
    use_temp = '--temp' in sys.argv
    data = {name: read_source(name, use_temp) for name in CFG}
    print('QA96 — base', BASE)
    print('SHA256:', *(f'{n}={hashlib.sha256(data[n][0]).hexdigest()}' for n in CFG))
    print('Totais ms: plan_ms separado; total desde request = soma após plan_ms; desde plano = plan_ms + total request.')
    for name, (_, rows, _) in data.items():
        print('\n' + name + ' (' + CFG[name][2] + ')')
        print('n cond warmup plan req→ready ready→copy copy→written written→ID1 ID1→ID2 ID2→leitor total-request total-plano')
        for i, r in enumerate(rows, 1):
            v, tr = r['v'], sum(r['v'][1:])
            print(i, r['cond'], *(f'{x:.3f}' for x in [r['warm'], *v, tr, v[0] + tr]))
    paired = {'AB': {'qa94': (0, 1), 'qa95': (2, 3)}, 'BA': {'qa94': (3, 2), 'qa95': (1, 0)}}
    deltas = {}
    for orient, sets in paired.items():
        print('\nPar', orient, '— delta A−B; segmentos plan_ms + request→ready + cinco trechos')
        deltas[orient] = {}
        for name, (ai, bi) in sets.items():
            ar, br = data[name][1][ai], data[name][1][bi]
            dv = [x - y for x, y in zip(ar['v'], br['v'])]
            deltas[orient][name] = dv
            print(name, 'total-request', f'{sum(dv[1:]):+.3f}', 'total-plano', f'{sum(dv):+.3f}', 'segmentos', *(f'{x:+.3f}' for x in dv))
        c = [deltas[orient]['qa94'][i] - deltas[orient]['qa95'][i] for i in range(7)]
        j = max(range(7), key=lambda i: abs(c[i]))
        print('QA94−QA95:', *(f'{x:+.3f}' for x in c), 'maior mudança:', FIELDS[j], f'{c[j]:+.3f} ms')
    print('\nComparação publicada: oito linhas; warm-up, janela, plan→request, ready, copy, write, ID1 kernel, ID2 kernel e ID2 reader; tolerância ±%.4f ms.' % TOL)
    raw, rows, verify = data['qa94']
    reject('troca de arquivo (QA95 no lugar de QA94)', lambda: check_hash(data['qa95'][0], CFG['qa94'][1]))
    reject('adulteração/hash', lambda: check_hash(raw + b' ', CFG['qa94'][1]))
    bad = json.loads(raw); bad['order'] = ['B', 'A', 'A', 'B']; reject('troca de ordem', lambda: validate(bad, 'qa94'))
    bad = json.loads(raw); bad['trials'][0]['stages_ms']['firstCopy'] = -1; reject('cronologia negativa', lambda: validate(bad, 'qa94'))
    bad = json.loads(raw); bad['trials'][0]['ids'] = [1 if x == 2 else x for x in bad['trials'][0]['ids']]; reject('todos os ID2 removidos', lambda: validate(bad, 'qa94'))
    bad = json.loads(raw); bad['trials'][0]['plan_ms'] = float('nan'); reject('tempo não finito', lambda: validate(bad, 'qa94'))
    bad = json.loads(raw); bad['trials'][0]['warmup']['cost_ms'] = -1; reject('warm-up inválido', lambda: validate(bad, 'qa94'))
    bad = json.loads(raw); bad['trials'][0]['warmup'].update(performed=True, cost_ms=1); reject('warm-up invertido com custo coerente', lambda: validate(bad, 'qa94'))
    bad_verify = verify.replace('ID2 reader 297.209', 'ID2 reader 298.209', 1)
    reject('linha verify adulterada', lambda: compare_verify(bad_verify, rows, json.loads(raw)))
    print('\nLimites: amostras sintéticas e duas rodadas; sem causalidade. A é controle sem aquecimento; B recebe pré-aquecimento. O primeiro trial/processo tem condição diferente entre QA94 e QA95, portanto ordem não é isolada. Kernel e leitor são observações locais distintas da emissão e da exibição; não representam esses eventos. Próxima medição curta: mais blocos ABBA/BAAB com posição balanceada e telemetria igual.')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('ERRO:', e, file=sys.stderr)
        sys.exit(1)
