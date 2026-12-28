#!/usr/bin/env python3
"""QA98: measured warm-up readiness cost vs optimistic lead-time budget."""
import argparse
import copy
import importlib.util
import math
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
LEADS = (0, 50, 100, 250)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect():
    cmp = module(ROOT.parent / 'qa97' / 'compare.py', 'qa97_compare')
    source = ROOT.parent
    analyzer = cmp.load_analyzer(source)
    historical = {}
    for name in ('qa94', 'qa95'):
        _, d = cmp.load_data(analyzer, source/name/'evidence/native.json', analyzer.CFG[name][1])
        rows = analyzer.validate(d, name)
        analyzer.compare_verify((source/name/'evidence/verify.txt').read_text(), rows, d)
        historical[name] = (d, rows)
    fresh = {name: cmp.check_new(analyzer, ROOT.parent/'qa97'/name, name)
             for name in ('baab', 'abba')}
    result = {}
    pairs = {'Histórico QA94+QA95': (historical['qa94'], historical['qa95']),
             'QA97 BAAB+ABBA': ((fresh['abba'][1], fresh['abba'][2]),
                                (fresh['baab'][1], fresh['baab'][2]))}
    for label, (abba, baab) in pairs.items():
        ad, ar = abba; bd, br = baab
        rows = []
        for i in range(4):
            at = ad['trials'][i] if ad['trials'][i]['condition'] == 'A' else bd['trials'][i]
            bt = bd['trials'][i] if ad['trials'][i]['condition'] == 'A' else ad['trials'][i]
            qa = ar[i] if ad['trials'][i]['condition'] == 'A' else br[i]
            qb = br[i] if ad['trials'][i]['condition'] == 'A' else ar[i]
            delta = (qa['v'][0] + qa['reader']) - (qb['v'][0] + qb['reader'])
            ai, bi = at['ids'].index(2), bt['ids'].index(2)
            oracle = (at['plan_ms'] + at['arrival_ms'][ai]) - (bt['plan_ms'] + bt['arrival_ms'][bi])
            need(math.isclose(delta, oracle, abs_tol=.0011), 'oráculo bruto ID2 diverge')
            need(at['condition'] == 'A' and bt['condition'] == 'B', 'sinal/pareamento A−B inválido')
            cost = bt['warmup']['cost_ms']
            need(math.isfinite(cost) and cost > 0 and bt['warmup']['performed'] is True,
                 'custo B inválido ou sem aquecimento')
            rows.append({'slot': i+1, 'delta': delta, 'cost': cost})
        result[label] = rows
    return cmp, analyzer, fresh, result


def gain(delta, cost, lead):
    """Optimistic net gain in ms; shared by report, counts, and boundary tests."""
    return delta - max(0.0, cost - lead)


def fmt(x):
    return f'{x:.3f}'


def render(data):
    out = [
      'QA98 — orçamento hipotético de antecedência para custo de prontidão B',
      'Origem: validadores QA96 + pareamento same-slot/oráculo QA97; unidade ms.',
      'Medido: custo B até pronto está fora do caminho; ganho observado = delta plano A−B no ID2 do leitor.',
      'QA94/95 e QA97 usam janela artificial ~1 s nos dois braços; espera limitada a 250 ms.',
      'Modelo otimista (não medido): G líquido = delta plano − max(0, custo B − antecedência).',
      'Limiar de empate = custo B − delta plano quando positivo; delta plano > custo já é positivo em 0, e igualdade é empate.',
      'Valores abaixo arredondados só para exibição; sinais, limiares e contagens calculados em precisão integral.',
    ]
    for label, rows in data.items():
        out += ['', label, 'slot  delta_plano  custo_B  empate_ms/estado  G@0  G@50  G@100  G@250']
        for r in rows:
            threshold = r['cost'] - r['delta']
            state = 'positivo@0' if r['delta'] > r['cost'] else ('empate@0' if r['delta'] == r['cost'] else fmt(threshold))
            gs = [gain(r['delta'], r['cost'], lead) for lead in LEADS]
            out.append(f"{r['slot']:>4} {fmt(r['delta']):>12} {fmt(r['cost']):>8} {state:>15} " + ' '.join(f'{fmt(x):>6}' for x in gs))
        for lead in LEADS:
            count = sum(gain(r['delta'], r['cost'], lead) > 0 for r in rows)
            out.append(f'estritamente positivos @ antecedência {lead} ms: {count}/{len(rows)}')
    out += ['', 'Lacuna QA97: custo B foi medido fora do caminho e ambos os braços tiveram janela artificial ~1 s; não mediu antecedência necessária nem resposta sob janela menor.',
      'Reduzir a janela pode mudar resposta, cache e preparo. A simulação é otimista/hipotética; não é custo total nem remoção, CPU, emissão, exibição ou homologação.',
      'Sem recomendação de produto baseada nesta simulação. Decisão restrita ao desenho do próximo ensaio.']
    return '\n'.join(out) + '\n'


def expect_reject(label, fn):
    try:
        fn()
    except (ValueError, AssertionError, KeyError, IndexError, TypeError):
        return label
    raise AssertionError('negativo aceito: ' + label)


def self_test(cmp, analyzer, fresh, data):
    # QA97 must match its checked-in report as bytes, not decoded text.
    p = subprocess.run([sys.executable, '-B', str(ROOT.parent/'qa97'/'compare.py'), '--source-root', str(ROOT.parent)],
                       cwd=ROOT, capture_output=True, check=True)
    need(p.stdout == (ROOT.parent/'qa97'/'report.txt').read_bytes(), 'regressão QA97 cmp report diverge byte a byte')
    checks = []
    d = fresh['abba'][1]
    # ABBA position 2 is B; test invalid costs on the real warmed arm.
    need(d['trials'][1]['condition'] == 'B' and d['trials'][1]['warmup']['performed'] is True,
         'QA97 ABBA posição 2 não é B aquecido')
    for value, label in ((float('nan'), 'não finito'), (-1, 'negativo')):
        bad = copy.deepcopy(d)
        bad['trials'][1]['warmup']['cost_ms'] = value
        checks.append(expect_reject('custo B real ' + label, lambda bad=bad: analyzer.validate(bad, 'qa94')))

    ad, ar = fresh['abba'][1], fresh['abba'][2]
    bd, br = fresh['baab'][1], fresh['baab'][2]
    a, b, qa, qb = ad['trials'][0], bd['trials'][0], ar[0], br[0]
    oracle = cmp.delta_oracle(a, b)
    checks.append(expect_reject('sinal A−B invertido', lambda: cmp.validate_delta(a, b, qa, qb, (-oracle[0], -oracle[1]))))
    checks.append(expect_reject('pareamento/condição trocada', lambda: cmp.validate_delta(b, a, qb, qa, oracle)))

    # Exercise the same gain() and render() used by production output.
    synthetic = {'Sintético': [
        {'slot': 1, 'delta': 0.0004, 'cost': 0.0},  # positive before rounding, shown as 0.000
        {'slot': 2, 'delta': 10.0, 'cost': 10.0},  # exact tie at zero
        {'slot': 3, 'delta': 10.0, 'cost': 20.0},  # negative at zero, saturated at 50
        {'slot': 4, 'delta': 10.0, 'cost': 20.0},  # boundary/saturation check
    ]}
    text = render(synthetic)
    need('positivo@0' in text and 'empate@0' in text, 'render não distinguiu positivo e empate em zero')
    need(' 0.000' in text, 'render não preservou positivo abaixo do arredondamento')
    need('estritamente positivos @ antecedência 0 ms: 1/4' in text, 'contagem sintética em zero incorreta')
    need('estritamente positivos @ antecedência 50 ms: 4/4' in text, 'contagem sintética após saturação incorreta')
    need(gain(10.0, 20.0, 50) == 10.0 and gain(10.0, 20.0, 250) == 10.0,
         'gain não satura no delta observado')
    checks.append('render/gain: sinal, arredondamento 0.000, empate, contagem e saturação')

    # Determinism is a byte assertion against both repeated output and versioned artifact.
    expected = (ROOT / 'report.txt').read_bytes()
    first = render(data).encode()
    second = render(data).encode()
    need(first == second == expected, 'duas saídas QA98 não correspondem byte a byte a report.txt')
    print('QA98 self-test: QA97 cmp byte a byte; dois renders QA98 idênticos ao report.txt; negativos: ' + '; '.join(checks))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--self-test', action='store_true')
    args = p.parse_args()
    cmp, analyzer, fresh, data = collect()
    if args.self_test:
        self_test(cmp, analyzer, fresh, data)
    else:
        sys.stdout.write(render(data))

if __name__ == '__main__':
    main()
