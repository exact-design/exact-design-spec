"""Medians and verdicts from data/runs.csv, and the measures without a verdict from the other files in data/. Standard library only.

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


SUMS = tuple(f'{k}_{w}' for k in ('border', 'radius', 'blur') for w in ('right', 'wrong', 'unreadable'))


def rows(name):
    """{(model, screen, input): [one dict per run]}"""
    cells = {}
    with open(DATA/name, newline='') as f:
        for r in csv.DictReader(f):
            cells.setdefault((r['model'], r['screen'], r['input']), []).append(r)
    return cells


def load(name='runs.csv'):
    """{(model, screen, input): {field: median of the runs}}"""
    cells = rows(name)
    return {k: {f: median(float(r[f]) for r in rows) if all(r[f] for r in rows) else None for f in FIELDS}
            for k, rows in cells.items()}


def load_details():
    """data/details.csv: medians, but for `failed` and the values read from CSS the sum of the runs."""
    keys = ('model', 'screen', 'screen_set', 'input', 'run')
    return {k: {f: (sum if f in SUMS or f == 'failed' else median)([float(r[f]) for r in runs]) for f in runs[0] if f not in keys}
            for k, runs in rows('details.csv').items()}


def load_line_heights():
    """data/line-height.csv: the medians after only the line heights of finished pages were rounded."""
    return {k: {f: median(float(r[f]) for r in runs) for f in ('icons_boxes_pct', 'text_pct', 'pixel_diff_pct')} for k, runs in rows('line-height.csv').items()}


def load_sizes():
    """data/spec-size.csv: bytes of 35 frames as REST JSON, and as spec.md of 0.7.1 and 1.0.0."""
    with open(DATA/'spec-size.csv', newline='') as f:
        frames = list(csv.DictReader(f))
    total = {k: sum(int(r[k]) for r in frames) for k in ('rest_json_bytes', 'spec_0_7_1_bytes', 'spec_1_0_0_bytes')}
    return {'frames': len(frames), **total, **{f'{k}_pct': round(100*total[f'spec_{k}_bytes']/total['rest_json_bytes'], 1) for k in ('0_7_1', '1_0_0')}}


def verdict(cells, model, other, metric, screens):
    """The rule fixed before the runs: better or worse needs two screens one way and none the other way."""
    column, step, sign = METRICS[metric]
    gaps = [sign*(cells[model, s, 'spec.md'][column]-cells[model, s, other][column]) for s in screens]
    ahead, behind = sum(g >= step-1e-9 for g in gaps), sum(g <= -step+1e-9 for g in gaps)
    word = ('better' if ahead >= 2 and not behind else 'worse' if behind >= 2 and not ahead
            else 'mixed' if ahead or behind else 'no clear difference')
    return {'verdict': word, 'screens_ahead': ahead, 'screens_behind': behind, 'gaps': [round(g, 2) for g in gaps]}


def main():
    cells, fixed, more, rounded, sizes = load(), load('fix-check.csv'), load_details(), load_line_heights(), load_sizes()
    out = {
        'medians': [{'model': m, 'screen': s, 'input': i, **cells[m, s, i]} for m in MODELS for s in UNSEEN+EARLIER for i in INPUTS],
        'verdicts': [{'screens': name, 'model': m, 'against': o, 'metric': k, **verdict(cells, m, o, k, screens)}
                     for name, screens in (('unseen', UNSEEN), ('earlier', EARLIER)) for m in MODELS for o in INPUTS[:2] for k in METRICS],
        'fix_check': [{'model': m, 'screen': s, 'input': i, **v} for (m, s, i), v in fixed.items()],
        # Without a verdict: medians, and sums of five runs for `failed` and the border, radius and blur counts.
        'details': [{'model': m, 'screen': s, 'input': i, **more[m, s, i]} for m in MODELS for s in UNSEEN+EARLIER for i in INPUTS],
        # Not part of the evaluation: two later measurements.
        'line_heights_rounded': [{'model': m, 'screen': s, 'input': i, **v} for (m, s, i), v in rounded.items()],
        'spec_size': sizes,
    }
    for r in out['medians']:
        cost = '-' if r['cost_usd'] is None else f"${r['cost_usd']:.4f}"
        print(f"{r['model']:17} {r['screen']:16} {r['input']:10} icons+boxes {r['icons_boxes_pct']:6.1f}  text {r['text_pct']:6.1f}  "
              f"pixels {r['pixel_diff_pct']:5.2f}  input tokens {r['input_tokens']:9,.0f}  {cost}")
    for v in out['verdicts']:
        print(f"{v['screens']:8} {v['model']:17} against {v['against']:10} {v['metric']:12} {v['verdict']:20} {v['gaps']}")
    print('\nWithout a verdict')
    for r in out['details']:
        print(f"{r['model']:17} {r['screen']:16} {r['input']:10} icons+boxes at 2/4/8 px {r['icons_boxes_pct_2px']:5.1f} {r['icons_boxes_pct_4px']:5.1f} {r['icons_boxes_pct_8px']:5.1f}  "
              f"text {r['text_pct_2px']:5.1f} {r['text_pct_4px']:5.1f} {r['text_pct_8px']:5.1f}  largest shift {r['largest_shift_px']:6.2f} px  places wrong {r['places_wrong']:3.0f}")
    for r in out['line_heights_rounded']:
        print(f"line heights rounded: {r['model']} {r['screen']} {r['input']} icons+boxes {r['icons_boxes_pct']:.1f} text {r['text_pct']:.1f} pixels {r['pixel_diff_pct']:.2f}")
    print('size of spec.md against REST JSON:', sizes)
    if '--write' in sys.argv:
        (DATA/'summary.json').write_text(json.dumps(out, indent=1)+'\n')


if __name__ == '__main__':
    main()
