"""Draws the charts in img/ from data/runs.csv. Standard library only.

    python3 docs/evaluation/make_charts.py

Gray is what the plugin is compared with, blue is the plugin. The background is transparent,
so the pictures fit every GitHub theme.
"""
from html import escape
from pathlib import Path
from summarize import UNSEEN, load

IMG = Path(__file__).resolve().parent/'img'
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR',sans-serif"
THEMES = {
    'light': {'text': '#1f2328', 'muted': '#59636e', 'line': '#818b98', 'other': '#868e96', 'mark': '#0969da'},
    'dark': {'text': '#f0f6fc', 'muted': '#9198a1', 'line': '#656c76', 'other': '#7d8590', 'mark': '#4493f8'},
}
WORDS = {
    'en': {'screens': ('Shop', 'About', 'Pricing'), 'accuracy': 'Icon and box checks passed', 'cost': 'Estimated API cost of one screen',
           'more': 'median of 5 runs · higher is better', 'less': 'median of 5 runs · lower is better'},
    'ko': {'screens': ('쇼핑 화면', '소개 화면', '가격 화면'), 'accuracy': '아이콘·박스 검사 통과율', 'cost': '화면 하나의 추정 API 비용',
           'more': '5회 중앙값 · 높을수록 좋음', 'less': '5회 중앙값 · 낮을수록 좋음'},
}
INPUTS = (('Figma MCP', 'Figma MCP'), ('REST JSON', 'REST JSON'), ('spec.md', 'Exact Design Spec'))
WIDTH, LEFT, RIGHT, BAR, STEP = 420, 146, 354, 16, 25


def percent(v): return '100%' if v == 100 else f'{v:.1f}%'
def dollars(v): return f'${v:.3f}'


def chart(cells, model, field, top, show, title, note, words, t):
    out = [f'<text x="0" y="18" font-size="17" font-weight="600" fill="{t["text"]}">{title}</text>',
           f'<text x="0" y="39" font-size="13" fill="{t["muted"]}">{note}</text>']
    said, y = [], 58
    for screen, name in zip(UNSEEN, words['screens']):
        out.append(f'<text x="0" y="{y+13}" font-size="14" font-weight="600" fill="{t["text"]}">{name}</text>')
        y += 23
        out.append(f'<line x1="{LEFT-.5}" x2="{LEFT-.5}" y1="{y-3}" y2="{y+STEP*2+BAR+3}" stroke="{t["line"]}"/>')
        for given, label in INPUTS:
            v, plugin = cells[model, screen, given][field], given == 'spec.md'
            x, weight = LEFT+(RIGHT-LEFT)*v/top, ' font-weight="600"' if plugin else ''
            out.append(f'<text x="{LEFT-9}" y="{y+13}" text-anchor="end" font-size="13"{weight} fill="{t["text" if plugin else "muted"]}">{label}</text>')
            out.append(f'<path d="M{LEFT} {y}H{x-4:.1f}a4 4 0 0 1 4 4v{BAR-8}a4 4 0 0 1 -4 4H{LEFT}z" fill="{t["mark" if plugin else "other"]}"/>')
            out.append(f'<text x="{x+7:.1f}" y="{y+13}" font-size="14"{weight} fill="{t["text"]}">{show(v)}</text>')
            said.append(f'{name}, {label}: {show(v)}')
            y += STEP
        y += 14
    height = y
    label = escape(f'{title}. {note}. {"; ".join(said)}.', quote=True)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" '
            f'role="img" aria-label="{label}" font-family="{FONT}">{"".join(out)}</svg>\n')


def main():
    cells = load()
    IMG.mkdir(exist_ok=True)
    for lang, words in WORDS.items():
        for theme, t in THEMES.items():
            for key, model in (('haiku', 'Claude Haiku 5.5'), ('opus', 'Claude Opus 5.5'), ('astra', 'GPT-6.3 Astra')):
                svg = chart(cells, model, 'icons_boxes_pct', 100, percent, words['accuracy'], f'{model} · {words["more"]}', words, t)
                (IMG/f'accuracy-{key}.{lang}.{theme}.svg').write_text(svg)
            svg = chart(cells, 'Claude Haiku 5.5', 'cost_usd', .05, dollars, words['cost'], f'Claude Haiku 5.5 · {words["less"]}', words, t)
            (IMG/f'cost-haiku.{lang}.{theme}.svg').write_text(svg)


if __name__ == '__main__':
    main()
