# Supplementary measures

[한국어](./details.ko.md) · [Back to the evaluation](../evaluation.md)

We promised these measures before the runs, without a verdict. They come from the same 270 runs as the main results, with commit `45f1c51`. None of the 270 runs failed.

What stands out against the spec:

- **Opus 5.5 with the spec moved elements further than with Figma MCP on About:** 9.25 px against 4.32 px at the largest shift. With 4 px allowed, text got 95.4% against 99.3%.
- **Opus 5.5 was behind REST JSON on Shop and About** in nearly every measure of place, also with 2 and 4 px allowed.
- **Opus 5.5 with the spec had 27 wrong corner radii on Shop**, against 0 with REST JSON. With Figma MCP 140 of 150 could not be read there.
- **Haiku 5.5 put one text 211 px off in one Pricing run with the spec.** A median does not show that; [`details.csv`](./data/details.csv) has every run.

Contents: [Tolerance and shift](#tolerance-and-shift) · [Parts of the scores](#parts-of-the-scores) · [CSS values](#css-values-read-from-the-page) · [Output tokens and time](#output-tokens-and-time) · [Earlier screens](#earlier-screens) · [What the spec leaves out](#what-the-spec-leaves-out)

## Tolerance and shift

Checks passed (%) if places may be off by more than in the scores. "Icons" stands for icons and boxes. "Score" is the tolerance of the main results: 1 px for icons and boxes, 3 px for list markers, 2 px for text. All values are medians of five runs.

| Model | Screen | Input | Icons: score | 2 px | 4 px | 8 px | Text: score | 2 px | 4 px | 8 px |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | Shop | Figma&nbsp;MCP | 64.8 | 81.4 | 97.2 | 97.2 | 96.9 | 96.9 | 100 | 100 |
| Haiku&nbsp;5.5 | Shop | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | About | Figma&nbsp;MCP | 70.8 | 75.4 | 81.5 | 81.5 | 93.8 | 93.8 | 99.3 | 100 |
| Haiku&nbsp;5.5 | About | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 71.1 | 92.8 | 95.9 | 95.9 | 91.0 | 91.0 | 98.0 | 98.6 |
| Haiku&nbsp;5.5 | Pricing | REST&nbsp;JSON | 97.9 | 100 | 100 | 100 | 99.8 | 99.8 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Shop | Figma&nbsp;MCP | 37.2 | 43.4 | 60.7 | 84.1 | 86.7 | 86.7 | 88.3 | 94.0 |
| Opus&nbsp;5.5 | Shop | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 71.7 | 82.8 | 89.7 | 98.6 | 91.9 | 91.9 | 97.6 | 100 |
| Opus&nbsp;5.5 | About | Figma&nbsp;MCP | 44.6 | 61.5 | 81.5 | 81.5 | 86.9 | 86.9 | 99.3 | 100 |
| Opus&nbsp;5.5 | About | REST&nbsp;JSON | 98.5 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 84.6 | 95.4 | 100 | 100 | 93.1 | 93.1 | 95.4 | 98.7 |
| Opus&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 43.3 | 47.4 | 50.5 | 56.7 | 85.3 | 85.3 | 89.4 | 91.9 |
| Opus&nbsp;5.5 | Pricing | REST&nbsp;JSON | 97.9 | 100 | 100 | 100 | 98.4 | 98.4 | 100 | 100 |
| Opus&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 99.0 | 100 | 100 | 100 | 98.9 | 98.9 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Figma&nbsp;MCP | 98.6 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Figma&nbsp;MCP | 97.9 | 100 | 100 | 100 | 98.9 | 98.9 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

How far the elements moved, also as medians of five runs. A value of 9.25 px for the largest shift means that in the middle run one element was that far from its place. Elements that were not found have no shift and are counted as in the wrong place.

| Model | Screen | Input | Largest shift (px) | In the wrong place | Not found |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | Shop | Figma&nbsp;MCP | 3.50 | 46 | 0 |
| Haiku&nbsp;5.5 | Shop | REST&nbsp;JSON | 1.38 | 0 | 0 |
| Haiku&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 1.42 | 0 | 0 |
| Haiku&nbsp;5.5 | About | Figma&nbsp;MCP | 4.86 | 25 | 0 |
| Haiku&nbsp;5.5 | About | REST&nbsp;JSON | 1.23 | 0 | 0 |
| Haiku&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 1.23 | 0 | 0 |
| Haiku&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 4.00 | 45 | 0 |
| Haiku&nbsp;5.5 | Pricing | REST&nbsp;JSON | 2.03 | 3 | 0 |
| Haiku&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 1.53 | 1 | 0 |
| Opus&nbsp;5.5 | Shop | Figma&nbsp;MCP | 12.54 | 110 | 0 |
| Opus&nbsp;5.5 | Shop | REST&nbsp;JSON | 1.42 | 0 | 0 |
| Opus&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 6.00 | 54 | 0 |
| Opus&nbsp;5.5 | About | Figma&nbsp;MCP | 4.32 | 60 | 0 |
| Opus&nbsp;5.5 | About | REST&nbsp;JSON | 1.50 | 1 | 0 |
| Opus&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 9.25 | 25 | 0 |
| Opus&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 24.30 | 87 | 8 |
| Opus&nbsp;5.5 | Pricing | REST&nbsp;JSON | 3.21 | 8 | 0 |
| Opus&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 2.54 | 6 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Figma&nbsp;MCP | 1.62 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | REST&nbsp;JSON | 1.42 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Exact&nbsp;Design&nbsp;Spec | 1.42 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Figma&nbsp;MCP | 1.20 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | REST&nbsp;JSON | 1.20 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Exact&nbsp;Design&nbsp;Spec | 1.20 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Figma&nbsp;MCP | 2.54 | 5 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | REST&nbsp;JSON | 1.53 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Exact&nbsp;Design&nbsp;Spec | 1.53 | 0 | 0 |

## Parts of the scores

Right answers (%), median of five runs.

| Model | Screen | Input | Texts found | Texts in place | Type | Text color | Boxes in place | Box paint | Icons in place |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | Shop | Figma&nbsp;MCP | 100 | 81.4 | 100 | 100 | 34.4 | 79.3 | 53.8 |
| Haiku&nbsp;5.5 | Shop | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | About | Figma&nbsp;MCP | 100 | 62.7 | 100 | 100 | 66.7 | 57.1 | 88.9 |
| Haiku&nbsp;5.5 | About | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 100 | 57.5 | 98.0 | 100 | 44.4 | 73.6 | 84.6 |
| Haiku&nbsp;5.5 | Pricing | REST&nbsp;JSON | 100 | 98.6 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Shop | Figma&nbsp;MCP | 100 | 20.0 | 100 | 100 | 9.4 | 57.5 | 3.8 |
| Opus&nbsp;5.5 | Shop | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 51.4 | 100 | 100 | 62.5 | 75.9 | 69.2 |
| Opus&nbsp;5.5 | About | Figma&nbsp;MCP | 100 | 21.6 | 100 | 100 | 25.0 | 54.3 | 38.9 |
| Opus&nbsp;5.5 | About | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 94.4 |
| Opus&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 100 | 58.8 | 100 | 100 | 75.0 | 82.9 | 94.4 |
| Opus&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 100 | 19.2 | 98.0 | 100 | 16.7 | 52.8 | 50.0 |
| Opus&nbsp;5.5 | Pricing | REST&nbsp;JSON | 100 | 91.8 | 100 | 100 | 88.9 | 100 | 100 |
| Opus&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 93.2 | 100 | 100 | 94.4 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 97.7 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Figma&nbsp;MCP | 100 | 93.2 | 100 | 100 | 100 | 96.2 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

The two measures of our first, earlier comparison, on the same runs (%). "Values" are type, colors and box paint; "places" are the places of texts, boxes and icons.

| Model | Screen | Input | Values | Places |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | Shop | Figma&nbsp;MCP | 95.9 | 64.1 |
| Haiku&nbsp;5.5 | Shop | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | About | Figma&nbsp;MCP | 94.8 | 69.1 |
| Haiku&nbsp;5.5 | About | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 95.0 | 61.5 |
| Haiku&nbsp;5.5 | Pricing | REST&nbsp;JSON | 100 | 97.4 |
| Haiku&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 99.1 |
| Opus&nbsp;5.5 | Shop | Figma&nbsp;MCP | 91.5 | 14.1 |
| Opus&nbsp;5.5 | Shop | REST&nbsp;JSON | 100 | 100 |
| Opus&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 95.2 | 57.8 |
| Opus&nbsp;5.5 | About | Figma&nbsp;MCP | 94.5 | 25.9 |
| Opus&nbsp;5.5 | About | REST&nbsp;JSON | 100 | 98.8 |
| Opus&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 97.9 | 69.1 |
| Opus&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 92.7 | 25.6 |
| Opus&nbsp;5.5 | Pricing | REST&nbsp;JSON | 99.3 | 93.2 |
| Opus&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 94.9 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Figma&nbsp;MCP | 99.5 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Figma&nbsp;MCP | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Figma&nbsp;MCP | 99.5 | 95.7 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |

## CSS values read from the page

Border width, corner radius and shadow blur, read from the finished page in Chrome. Each cell is right / wrong / not readable, summed over five runs. "Not readable" means that no element of the page lay close enough to the box in the design, for example because the box had moved. None of the three screens has a shadow blur to read.

| Model | Screen | Input | Border width | Corner radius | Shadow blur |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | Shop | Figma&nbsp;MCP | 35 / 0 / 25 | 76 / 2 / 72 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Shop | REST&nbsp;JSON | 54 / 0 / 6 | 150 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 50 / 0 / 10 | 150 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | About | Figma&nbsp;MCP | 24 / 0 / 31 | 14 / 0 / 31 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | About | REST&nbsp;JSON | 51 / 0 / 4 | 45 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 42 / 0 / 13 | 42 / 0 / 3 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 38 / 0 / 37 | 34 / 0 / 41 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Pricing | REST&nbsp;JSON | 56 / 0 / 19 | 75 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 65 / 0 / 10 | 75 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Shop | Figma&nbsp;MCP | 15 / 0 / 45 | 10 / 0 / 140 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Shop | REST&nbsp;JSON | 60 / 0 / 0 | 149 / 0 / 1 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 25 | 64 / 27 / 59 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | About | Figma&nbsp;MCP | 17 / 0 / 38 | 10 / 0 / 35 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | About | REST&nbsp;JSON | 51 / 0 / 4 | 41 / 0 / 4 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 25 / 0 / 30 | 25 / 0 / 20 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 15 / 0 / 60 | 9 / 2 / 64 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Pricing | REST&nbsp;JSON | 67 / 0 / 8 | 55 / 12 / 8 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 58 / 0 / 17 | 50 / 14 / 11 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Figma&nbsp;MCP | 45 / 0 / 15 | 150 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | REST&nbsp;JSON | 47 / 0 / 13 | 133 / 17 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Exact&nbsp;Design&nbsp;Spec | 46 / 0 / 14 | 150 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Figma&nbsp;MCP | 40 / 0 / 15 | 39 / 0 / 6 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | REST&nbsp;JSON | 48 / 0 / 7 | 45 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Exact&nbsp;Design&nbsp;Spec | 45 / 0 / 10 | 45 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Figma&nbsp;MCP | 49 / 0 / 26 | 59 / 15 / 1 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | REST&nbsp;JSON | 59 / 0 / 16 | 75 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Exact&nbsp;Design&nbsp;Spec | 55 / 0 / 20 | 75 / 0 / 0 | 0 / 0 / 0 |

## Output tokens and time

Median of five runs. The time is that of the whole run and also depends on the load of the service.

| Model | Screen | Input | Output tokens | Time |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | Shop | Figma&nbsp;MCP | 37,293 | 168 s |
| Haiku&nbsp;5.5 | Shop | REST&nbsp;JSON | 40,332 | 174 s |
| Haiku&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 20,506 | 90 s |
| Haiku&nbsp;5.5 | About | Figma&nbsp;MCP | 40,221 | 182 s |
| Haiku&nbsp;5.5 | About | REST&nbsp;JSON | 42,251 | 184 s |
| Haiku&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 28,068 | 124 s |
| Haiku&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 29,140 | 130 s |
| Haiku&nbsp;5.5 | Pricing | REST&nbsp;JSON | 39,357 | 180 s |
| Haiku&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 21,371 | 93 s |
| Opus&nbsp;5.5 | Shop | Figma&nbsp;MCP | 6,604 | 71 s |
| Opus&nbsp;5.5 | Shop | REST&nbsp;JSON | 7,946 | 86 s |
| Opus&nbsp;5.5 | Shop | Exact&nbsp;Design&nbsp;Spec | 5,472 | 59 s |
| Opus&nbsp;5.5 | About | Figma&nbsp;MCP | 6,403 | 70 s |
| Opus&nbsp;5.5 | About | REST&nbsp;JSON | 7,503 | 86 s |
| Opus&nbsp;5.5 | About | Exact&nbsp;Design&nbsp;Spec | 4,899 | 53 s |
| Opus&nbsp;5.5 | Pricing | Figma&nbsp;MCP | 5,868 | 65 s |
| Opus&nbsp;5.5 | Pricing | REST&nbsp;JSON | 7,136 | 77 s |
| Opus&nbsp;5.5 | Pricing | Exact&nbsp;Design&nbsp;Spec | 5,534 | 55 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Figma&nbsp;MCP | 2,969 | 76 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | REST&nbsp;JSON | 3,160 | 79 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Shop | Exact&nbsp;Design&nbsp;Spec | 2,841 | 72 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Figma&nbsp;MCP | 2,309 | 63 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | REST&nbsp;JSON | 2,804 | 75 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | About | Exact&nbsp;Design&nbsp;Spec | 2,326 | 62 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Figma&nbsp;MCP | 3,254 | 87 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | REST&nbsp;JSON | 3,128 | 78 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing | Exact&nbsp;Design&nbsp;Spec | 2,943 | 74 s |

## Earlier screens

These three screens were used while the plugin was being fixed, so they do not count for the verdicts.

<details>
<summary>All supplementary measures on the earlier screens</summary>

Tolerance and shift:

| Model | Screen | Input | Icons: score | 2 px | 4 px | 8 px | Text: score | 2 px | 4 px | 8 px |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | Login | Figma&nbsp;MCP | 57.1 | 71.4 | 100 | 100 | 95.6 | 95.6 | 100 | 100 |
| Haiku&nbsp;5.5 | Login | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 94.3 | 100 | 100 | 100 | 98.8 | 98.8 | 98.8 | 98.8 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 98.8 | 98.8 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Login | Figma&nbsp;MCP | 53.6 | 75.0 | 92.9 | 92.9 | 95.6 | 95.6 | 100 | 100 |
| Opus&nbsp;5.5 | Login | REST&nbsp;JSON | 89.3 | 89.3 | 89.3 | 89.3 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Settings | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Settings | REST&nbsp;JSON | 95.8 | 95.8 | 95.8 | 95.8 | 90.1 | 90.1 | 94.1 | 95.0 |
| Opus&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 80.0 | 95.7 | 100 | 100 | 96.2 | 96.2 | 98.8 | 98.8 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 65.7 | 65.7 | 71.4 | 77.1 | 95.4 | 95.4 | 97.1 | 98.3 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 45.7 | 50.0 | 58.6 | 87.1 | 87.9 | 87.9 | 91.2 | 98.8 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 99.0 | 99.0 | 99.0 | 99.0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 98.8 | 98.8 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

| Model | Screen | Input | Largest shift (px) | In the wrong place | Not found |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | Login | Figma&nbsp;MCP | 2.63 | 8 | 0 |
| Haiku&nbsp;5.5 | Login | REST&nbsp;JSON | 0.59 | 0 | 0 |
| Haiku&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 0.65 | 0 | 0 |
| Haiku&nbsp;5.5 | Settings | Figma&nbsp;MCP | 1.28 | 0 | 0 |
| Haiku&nbsp;5.5 | Settings | REST&nbsp;JSON | 0.90 | 0 | 0 |
| Haiku&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 0.53 | 0 | 0 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 2.00 | 0 | 0 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 2.32 | 3 | 0 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 1.00 | 0 | 0 |
| Opus&nbsp;5.5 | Login | Figma&nbsp;MCP | 2.63 | 9 | 0 |
| Opus&nbsp;5.5 | Login | REST&nbsp;JSON | 1.00 | 0 | 0 |
| Opus&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 1.05 | 0 | 0 |
| Opus&nbsp;5.5 | Settings | Figma&nbsp;MCP | 1.28 | 0 | 0 |
| Opus&nbsp;5.5 | Settings | REST&nbsp;JSON | 2.63 | 5 | 0 |
| Opus&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 0.53 | 0 | 0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 4.00 | 12 | 0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 11.00 | 23 | 0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 8.55 | 46 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Figma&nbsp;MCP | 0.65 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | REST&nbsp;JSON | 0.59 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Exact&nbsp;Design&nbsp;Spec | 0.65 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Figma&nbsp;MCP | 0.53 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | REST&nbsp;JSON | 1.68 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Exact&nbsp;Design&nbsp;Spec | 0.53 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 2.77 | 3 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 0.90 | 0 | 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 0.90 | 0 | 0 |

Parts of the scores:

| Model | Screen | Input | Texts found | Texts in place | Type | Text color | Boxes in place | Box paint | Icons in place |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Haiku&nbsp;5.5 | Login | Figma&nbsp;MCP | 100 | 72.7 | 100 | 100 | 50.0 | 53.3 | 71.4 |
| Haiku&nbsp;5.5 | Login | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 100 | 100 | 98.1 | 100 | 100 | 94.7 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 92.5 | 100 | 100 | 100 | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Login | Figma&nbsp;MCP | 100 | 72.7 | 100 | 100 | 50.0 | 53.3 | 57.1 |
| Opus&nbsp;5.5 | Login | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 80.0 | 100 |
| Opus&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Settings | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Settings | REST&nbsp;JSON | 100 | 68.8 | 98.5 | 82.4 | 100 | 96.6 | 100 |
| Opus&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 100 | 85.0 | 98.1 | 100 | 83.3 | 63.2 | 80.0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 72.5 | 100 | 100 | 33.3 | 68.4 | 80.0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 27.5 | 100 | 100 | 16.7 | 44.7 | 65.0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Figma&nbsp;MCP | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | REST&nbsp;JSON | 100 | 100 | 98.5 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 100 | 92.5 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 | 100 | 100 | 100 | 100 | 100 |

| Model | Screen | Input | Values | Places |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | Login | Figma&nbsp;MCP | 90.3 | 66.7 |
| Haiku&nbsp;5.5 | Login | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | Figma&nbsp;MCP | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | REST&nbsp;JSON | 100 | 100 |
| Haiku&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 97.9 | 100 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 95.8 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Opus&nbsp;5.5 | Login | Figma&nbsp;MCP | 90.3 | 62.5 |
| Opus&nbsp;5.5 | Login | REST&nbsp;JSON | 95.8 | 100 |
| Opus&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Opus&nbsp;5.5 | Settings | Figma&nbsp;MCP | 100 | 100 |
| Opus&nbsp;5.5 | Settings | REST&nbsp;JSON | 95.6 | 85.7 |
| Opus&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 92.9 | 83.3 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 94.1 | 68.1 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 91.2 | 36.1 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Figma&nbsp;MCP | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Figma&nbsp;MCP | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | REST&nbsp;JSON | 99.1 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 100 | 95.8 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 100 | 100 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 100 | 100 |

CSS values read from the page (right / wrong / not readable):

| Model | Screen | Input | Border width | Corner radius | Shadow blur |
|---|---|---|---:|---:|---:|
| Haiku&nbsp;5.5 | Login | Figma&nbsp;MCP | 5 / 0 / 10 | 12 / 0 / 8 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Login | REST&nbsp;JSON | 11 / 4 / 0 | 20 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 7 / 0 / 8 | 20 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Settings | Figma&nbsp;MCP | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Haiku&nbsp;5.5 | Settings | REST&nbsp;JSON | 35 / 0 / 0 | 35 / 0 / 0 | 18 / 12 / 0 |
| Haiku&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 51 / 0 / 4 | 56 / 0 / 4 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 55 / 0 / 0 | 60 / 0 / 0 | 0 / 0 / 0 |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 54 / 0 / 1 | 60 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Login | Figma&nbsp;MCP | 5 / 0 / 10 | 10 / 0 / 10 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Login | REST&nbsp;JSON | 12 / 3 / 0 | 20 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 5 / 0 / 10 | 20 / 0 / 0 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Settings | Figma&nbsp;MCP | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Opus&nbsp;5.5 | Settings | REST&nbsp;JSON | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Opus&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 30 / 0 / 25 | 35 / 0 / 25 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 18 / 0 / 37 | 23 / 0 / 37 | 0 / 0 / 0 |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 19 / 0 / 36 | 24 / 0 / 36 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Figma&nbsp;MCP | 5 / 0 / 10 | 19 / 1 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | REST&nbsp;JSON | 5 / 0 / 10 | 15 / 1 / 4 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Exact&nbsp;Design&nbsp;Spec | 5 / 0 / 10 | 15 / 1 / 4 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Figma&nbsp;MCP | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | REST&nbsp;JSON | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Exact&nbsp;Design&nbsp;Spec | 35 / 0 / 0 | 35 / 0 / 0 | 30 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 55 / 0 / 0 | 60 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 55 / 0 / 0 | 60 / 0 / 0 | 0 / 0 / 0 |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 52 / 0 / 3 | 60 / 0 / 0 | 0 / 0 / 0 |

Output tokens and time:

| Model | Screen | Input | Output tokens | Time |
|---|---|---|---:|---:|
| Haiku&nbsp;5.5 | Login | Figma&nbsp;MCP | 20,866 | 98 s |
| Haiku&nbsp;5.5 | Login | REST&nbsp;JSON | 23,540 | 108 s |
| Haiku&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 20,517 | 95 s |
| Haiku&nbsp;5.5 | Settings | Figma&nbsp;MCP | 19,876 | 93 s |
| Haiku&nbsp;5.5 | Settings | REST&nbsp;JSON | 23,338 | 111 s |
| Haiku&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 16,073 | 72 s |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 26,839 | 128 s |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 32,897 | 149 s |
| Haiku&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 18,795 | 84 s |
| Opus&nbsp;5.5 | Login | Figma&nbsp;MCP | 3,238 | 37 s |
| Opus&nbsp;5.5 | Login | REST&nbsp;JSON | 3,896 | 49 s |
| Opus&nbsp;5.5 | Login | Exact&nbsp;Design&nbsp;Spec | 3,143 | 38 s |
| Opus&nbsp;5.5 | Settings | Figma&nbsp;MCP | 2,868 | 36 s |
| Opus&nbsp;5.5 | Settings | REST&nbsp;JSON | 3,753 | 49 s |
| Opus&nbsp;5.5 | Settings | Exact&nbsp;Design&nbsp;Spec | 2,610 | 34 s |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 3,896 | 50 s |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 3,841 | 45 s |
| Opus&nbsp;5.5 | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 3,135 | 38 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Figma&nbsp;MCP | 1,692 | 47 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | REST&nbsp;JSON | 2,117 | 57 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Login | Exact&nbsp;Design&nbsp;Spec | 1,753 | 46 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Figma&nbsp;MCP | 1,717 | 46 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | REST&nbsp;JSON | 1,974 | 58 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Settings | Exact&nbsp;Design&nbsp;Spec | 1,583 | 42 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Figma&nbsp;MCP | 1,672 | 47 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | REST&nbsp;JSON | 1,736 | 46 s |
| GPT&#8288;-&#8288;6.3&nbsp;Astra | Pricing&nbsp;(earlier) | Exact&nbsp;Design&nbsp;Spec | 1,575 | 42 s |

</details>

## What the spec leaves out

A separate test without any model, with the same commit `45f1c51`. We took 41 recorded Figma frames, changed one value of one layer at a time, and made `spec.md` again. Then we looked for the new value.

| Result | Changes that alter the picture | Share |
|---|---:|---:|
| The new value is in the spec | 32,429 | 77.2% |
| The spec warns about it with `⚠` | 6,823 | 16.2% |
| It is in a graphic the spec says to export | 2,740 | 6.5% |
| The spec changed, but the value cannot be read from it | 26 | 0.1% |
| The spec did not change | 1 | 0.0% |

Known losses:

- **Two opacities in one color.** If a fill has an opacity and its color or gradient stop has another, the spec has only their product. The drawn color is right.
- **Pins and scrolling inside an exported graphic.** The spec says nothing about them. They matter only if the graphic is stretched.

The one change without a trace was the way a text gets its width (fill or fixed), in a case where both give the same width. This test covers these frames and the values we tried. It does not prove that nothing else is lost.
