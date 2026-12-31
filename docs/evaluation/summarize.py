"""Medians and verdicts from data/runs.csv. Standard library only.

    python3 docs/evaluation/summarize.py          prints the tables
    python3 docs/evaluation/summarize.py --write  also writes data/summary.json
"""
import csv, json, sys
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parent/'data'
UNSEEN, EARLIER = ('shop', 'about', 'pricing-desktop'), ('login', 'settings', 'pricing')
MODELS = ('Claude Haiku 5.5', 'Claude Opus 5.5', 'GPT-6.3 Astra')
INPUTS = ('Figma MCP', 'REST JSON', 'spec.md')
# metric: (column, points apart that count as a difference, 1 if higher is better)
METRICS = {'icons_boxes': ('icons_boxes_pct', 2, 1), 'text': ('text_pct', 2, 1), 'pixels': ('pixel_diff_pct', .5, -1)}
FIELDS = ('icons_boxes_pct', 'text_pct', 'pixel_diff_pct', 'icons_boxes_pct_8px', 'design_data_bytes',
          'input_tokens', 'output_tokens', 'cost_usd', 'seconds')


def load(name='runs.csv'):
    """{(model, screen, input): {field: median of the runs}}"""
    cells = {}
    with open(DATA/name, newline='') as f:
        for r in csv.DictReader(f):
            cells.setdefault((r['model'], r['screen'], r['input']), []).append(r)
    return {k: {f: median(float(r[f]) for r in rows) if all(r[f] for r in rows) else None for f in FIELDS}
            for k, rows in cells.items()}


def verdict(cells, model, other, metric, screens):
    """The rule fixed before the runs: better or worse needs two screens one way and none the other way."""
    column, step, sign = METRICS[metric]
    gaps = [sign*(cells[model, s, 'spec.md'][column]-cells[model, s, other][column]) for s in screens]
    ahead, behind = sum(g >= step-1e-9 for g in gaps), sum(g <= -step+1e-9 for g in gaps)
    word = ('better' if ahead >= 2 and not behind else 'worse' if behind >= 2 and not ahead
            else 'mixed' if ahead or behind else 'no clear difference')
    return {'verdict': word, 'screens_ahead': ahead, 'screens_behind': behind, 'gaps': [round(g, 2) for g in gaps]}


def main():
    cells, fixed = load(), load('fix-check.csv')
    out = {
        'medians': [{'model': m, 'screen': s, 'input': i, **cells[m, s, i]} for m in MODELS for s in UNSEEN+EARLIER for i in INPUTS],
        'verdicts': [{'screens': name, 'model': m, 'against': o, 'metric': k, **verdict(cells, m, o, k, screens)}
                     for name, screens in (('unseen', UNSEEN), ('earlier', EARLIER)) for m in MODELS for o in INPUTS[:2] for k in METRICS],
        'fix_check': [{'model': m, 'screen': s, 'input': i, **v} for (m, s, i), v in fixed.items()],
    }
    for r in out['medians']:
        cost = '-' if r['cost_usd'] is None else f"${r['cost_usd']:.4f}"
        print(f"{r['model']:17} {r['screen']:16} {r['input']:10} icons+boxes {r['icons_boxes_pct']:6.1f}  text {r['text_pct']:6.1f}  "
              f"pixels {r['pixel_diff_pct']:5.2f}  input tokens {r['input_tokens']:9,.0f}  {cost}")
    for v in out['verdicts']:
        print(f"{v['screens']:8} {v['model']:17} against {v['against']:10} {v['metric']:12} {v['verdict']:20} {v['gaps']}")
    if '--write' in sys.argv:
        (DATA/'summary.json').write_text(json.dumps(out, indent=1)+'\n')


if __name__ == '__main__':
    main()
