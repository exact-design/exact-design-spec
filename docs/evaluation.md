# Evaluation

[한국어](./evaluation.ko.md) · [Back to the README](../README.md#evaluation)

An agent adds one screen to a React project. Does the result get closer to the design when the agent receives `spec.md` instead of Figma MCP's response or raw REST JSON?

**On three screens that were not used to develop the plugin:**

- **Claude Haiku 5.5:** more accurate than with Figma MCP on all three measures. Against REST JSON it was ahead on one screen for icons and boxes, with no clear difference otherwise, at about half the cost.
- **Claude Opus 5.5:** more accurate than with Figma MCP on all three measures. Less accurate than with REST JSON on icons and boxes and on text, and behind on one screen in pixel difference.
- **GPT-6.3 Astra:** ahead of Figma MCP on one screen for icons and boxes, no clear difference otherwise. It was close to the maximum with every input.

In the result tables and charts, "Exact Design Spec" is the run that received `spec.md`. The tool was called Exact Spec when the runs were made.

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="./evaluation/img/accuracy-haiku.en.dark.svg"><img alt="Icon and box checks passed. Claude Haiku 5.5 · median of 5 runs · higher is better. Shop, Figma MCP: 64.8%; Shop, REST JSON: 100%; Shop, Exact Design Spec: 100%; About, Figma MCP: 70.8%; About, REST JSON: 100%; About, Exact Design Spec: 100%; Pricing, Figma MCP: 71.1%; Pricing, REST JSON: 97.9%; Pricing, Exact Design Spec: 100%." src="./evaluation/img/accuracy-haiku.en.light.svg" width="400"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="./evaluation/img/accuracy-opus.en.dark.svg"><img alt="Icon and box checks passed. Claude Opus 5.5 · median of 5 runs · higher is better. Shop, Figma MCP: 37.2%; Shop, REST JSON: 100%; Shop, Exact Design Spec: 71.7%; About, Figma MCP: 44.6%; About, REST JSON: 98.5%; About, Exact Design Spec: 84.6%; Pricing, Figma MCP: 43.3%; Pricing, REST JSON: 97.9%; Pricing, Exact Design Spec: 99.0%." src="./evaluation/img/accuracy-opus.en.light.svg" width="400"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="./evaluation/img/accuracy-astra.en.dark.svg"><img alt="Icon and box checks passed. GPT-6.3 Astra · median of 5 runs · higher is better. Shop, Figma MCP: 98.6%; Shop, REST JSON: 100%; Shop, Exact Design Spec: 100%; About, Figma MCP: 100%; About, REST JSON: 100%; About, Exact Design Spec: 100%; Pricing, Figma MCP: 97.9%; Pricing, REST JSON: 100%; Pricing, Exact Design Spec: 100%." src="./evaluation/img/accuracy-astra.en.light.svg" width="400"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="./evaluation/img/cost-haiku.en.dark.svg"><img alt="Estimated API cost of one screen. Claude Haiku 5.5 · median of 5 runs · lower is better. Shop, Figma MCP: $0.031; Shop, REST JSON: $0.041; Shop, Exact Design Spec: $0.020; About, Figma MCP: $0.029; About, REST JSON: $0.044; About, Exact Design Spec: $0.021; Pricing, Figma MCP: $0.026; Pricing, REST JSON: $0.038; Pricing, Exact Design Spec: $0.018." src="./evaluation/img/cost-haiku.en.light.svg" width="400"></picture>
</p>

Contents: [Method](#method) · [Results](#results) · [Tokens and cost](#tokens-and-cost) · [Versions](#versions) · [Limits](#limits) · [Supplementary measures](./evaluation/details.md) · [Repeating it](#repeating-it) · [Sources](#sources)

## Method

### Task

The project is a fresh Vite, React, TypeScript, Tailwind CSS v4 and shadcn/ui project. The agent can read it, answers once with `src/screens/Screen.tsx`, and cannot run or see its page. The page is rendered to static HTML and opened in Chrome at the size of the design.

So this measures one-shot generation in a new project. It does not measure work in a grown codebase with a preview and several rounds.

### Screens

| Screen | Size (px) | Icon and box checks | Text checks |
|---|---|---:|---:|
| Shop | 1200 × 1437 | 145 | 420 |
| About | 375 × 5630 | 65 | 306 |
| Pricing | 1200 × 2245 | 97 | 443 |

All three are pages of Figma's Simple Design System. Pricing was given. Shop and About were picked by a rule: the page with the most visible layers, one per width, without photos of people.

The plugin was developed on 17 other frames of the same design system. So the frames are new, but the design system is not. Two of them were not wholly new to us either: see [Limits](#limits).

### What was compared

| Input | Design data | Icon and image files |
|---|---|---|
| Figma MCP | One `get_design_context` response per screen, asked for React and TypeScript. The asset addresses were changed to local files | Under the names MCP gives them |
| REST JSON | JSON in the format of `GET /v1/files/:key/nodes`, without geometry, exported from Figma's editor | The same files as Exact Design Spec |
| Exact Design Spec | `spec.md` | As `collect-graphics` names them, by node id |

Every run also got the same prompt, a 2x picture of the screen, the fonts and the project.

- The JSON came from Figma's editor and not from the API, because the monthly API limit was used up. The `spec.md` was made from the same export. On an earlier screen where we had both, all visible values were the same.
- Giving REST JSON the icon files is generous. The API answer alone has none.

### Models and runs

Claude Opus 5.5 and Claude Haiku 5.5 ran in Claude Code 2.1.358, GPT-6.3 Astra in Codex CLI 0.180.0. The effort was `medium` for all.

Each combination of model, screen and input ran 5 times, in an order shuffled with a fixed seed. That is 135 runs on these three screens, and 135 more on three earlier screens that do not count for the verdicts. None of the 270 failed.

Every run was a new session in a new folder. A sandbox kept it from reading other runs or the user's files. User settings, plugins, hooks and MCP servers were off. A run was started again only if the CLI itself failed, never because of its answer.

### Scoring

A program compares each page with Figma's own render. No model judges anything.

| Measure | What is counted | Tolerance |
|---|---|---|
| Icons and boxes | Place of every icon, list marker and box. Fill, border, corners and shadow of every box. Size of the page | 1 px for places (3 px for list markers), 3 of 255 for flat colors |
| Text | Family, weight, size, tracking, color, underline and place of every text. An added text is one more wrong value | 2 px for places |
| Pixel difference | Share of pixels that differ visibly from Figma's render. Lower is better | 10 of 255, within half a CSS pixel |

Something that is missing counts as wrong in everything asked about it.

"100%" in icons and boxes means every one of these checks passed. It says nothing about the picture inside an image, for example whether it is faded.

Figma and Chrome do not draw alike, so 0% pixel difference is out of reach. A page generated from Figma's own data still differs by 0.97% (Shop), 1.32% (About) and 0.80% (Pricing). That same page also shows which checks cannot be passed even with the right data. There was one, the position of a large title on Pricing, and it was left out for every input.

### Fixed before the runs

The rules, screens, answer keys, inputs, scorer and plugin version were hashed on 2026-12-27, before the first counted run. The SHA-256 of that list is `fc78e49b957d69b6e2fb2dc3071e6a450e0e83bdf5c97c0706f079e73dc8d114`. We had also decided to publish every counted run, whatever the result.

The starting point for the design was Anthropic's [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Our notes do not say which rule goes back to which part of it, so we do not claim that any rule here is taken from it.

### How a verdict is made

We compare the median of five runs per screen. A screen counts as ahead or behind if the medians are at least 2 points apart, or 0.5 for pixel difference.

| Verdict | Rule |
|---|---|
| More accurate | Ahead on at least two of the three screens, behind on none |
| Less accurate | Behind on at least two, ahead on none |
| No clear difference | Neither ahead nor behind on any screen |
| Mixed | Everything else. The tables say what happened, such as "ahead on one screen only" |

"No clear difference" does not mean equal. Five runs on three screens can miss a real difference.

## Results

### Verdicts

| Model | Compared with | Icons and boxes | Text | Pixel difference |
|---|---|---|---|---|
| Haiku 5.5 | Figma MCP | **More accurate** | **More accurate** | **More accurate** |
| Opus 5.5 | Figma MCP | **More accurate** | **More accurate** | **More accurate** |
| GPT-6.3 Astra | Figma MCP | Ahead on one screen only | No clear difference | No clear difference |
| Haiku 5.5 | REST JSON | Ahead on one screen only | No clear difference | No clear difference |
| Opus 5.5 | REST JSON | **Less accurate** | **Less accurate** | Behind on one screen only |
| GPT-6.3 Astra | REST JSON | No clear difference | No clear difference | No clear difference |

### Icons and boxes

Checks passed (%). Median of five runs, with the lowest and highest in parentheses.

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec |
|---|---|---:|---:|---:|
| Haiku 5.5 | Shop | 64.8 (38.6–97.2) | 100 | 100 |
| Haiku 5.5 | About | 70.8 (50.8–78.5) | 100 (98.5–100) | 100 (93.8–100) |
| Haiku 5.5 | Pricing | 71.1 (54.6–92.8) | 97.9 (93.8–100) | 100 (89.7–100) |
| Opus 5.5 | Shop | 37.2 | 100 (96.6–100) | 71.7 (64.1–95.2) |
| Opus 5.5 | About | 44.6 (32.3–93.8) | 98.5 (84.6–100) | 84.6 (56.9–95.4) |
| Opus 5.5 | Pricing | 43.3 (36.1–59.8) | 97.9 (77.3–100) | 99.0 (88.7–99.0) |
| GPT-6.3 Astra | Shop | 98.6 (98.6–100) | 100 (88.3–100) | 100 |
| GPT-6.3 Astra | About | 100 (95.4–100) | 100 | 100 |
| GPT-6.3 Astra | Pricing | 97.9 (86.6–100) | 100 | 100 |

### Text

Checks passed (%). Median, with the lowest and highest in parentheses.

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec |
|---|---|---:|---:|---:|
| Haiku 5.5 | Shop | 96.9 (86.7–100) | 100 (99.3–100) | 100 |
| Haiku 5.5 | About | 93.8 (89.2–100) | 100 | 100 |
| Haiku 5.5 | Pricing | 91.0 (85.6–95.3) | 99.8 (99.5–100) | 100 (99.8–100) |
| Opus 5.5 | Shop | 86.7 | 100 | 91.9 (91.9–97.9) |
| Opus 5.5 | About | 86.9 (85.3–100) | 100 (93.1–100) | 93.1 (90.2–100) |
| Opus 5.5 | Pricing | 85.3 (85.3–89.4) | 98.4 (94.4–100) | 98.9 (96.8–98.9) |
| GPT-6.3 Astra | Shop | 100 | 100 | 100 |
| GPT-6.3 Astra | About | 100 | 100 | 100 |
| GPT-6.3 Astra | Pricing | 98.9 | 100 (99.8–100) | 100 |

### Pixel difference

Pixels that differ (%). Lower is better. Median, with the lowest and highest in parentheses.

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec |
|---|---|---:|---:|---:|
| Haiku 5.5 | Shop | 2.35 (1.56–4.37) | 0.97 (0.96–0.99) | 0.96 (0.95–0.96) |
| Haiku 5.5 | About | 2.94 (2.56–3.73) | 1.34 (1.32–1.35) | 1.32 (1.32–2.00) |
| Haiku 5.5 | Pricing | 1.99 (1.44–2.60) | 0.84 (0.78–0.92) | 0.78 (0.77–0.82) |
| Opus 5.5 | Shop | 4.40 | 1.17 (0.97–1.66) | 1.85 (1.38–1.93) |
| Opus 5.5 | About | 3.98 (1.48–8.49) | 1.73 (1.32–2.72) | 2.08 (1.33–3.50) |
| Opus 5.5 | Pricing | 3.18 (2.40–3.73) | 1.01 (0.79–1.45) | 0.84 (0.82–1.15) |
| GPT-6.3 Astra | Shop | 1.02 (0.97–1.03) | 0.97 (0.95–0.98) | 0.96 |
| GPT-6.3 Astra | About | 1.35 (1.35–1.36) | 1.35 | 1.35 |
| GPT-6.3 Astra | Pricing | 0.79 (0.78–0.84) | 0.77 (0.77–0.78) | 0.77 |

### With a looser tolerance

One small shift moves everything below it, and each element then counts as wrong. The next table allows 8 px instead of 1 px for icons and boxes. The lead over Figma MCP gets smaller but stays, except for GPT-6.3 Astra. We added this check after the trial runs and before the counted runs, and it does not count for the verdicts.

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec |
|---|---|---:|---:|---:|
| Haiku 5.5 | Shop | 97.2 | 100 | 100 |
| Haiku 5.5 | About | 81.5 | 100 | 100 |
| Haiku 5.5 | Pricing | 95.9 | 100 | 100 |
| Opus 5.5 | Shop | 84.1 | 100 | 98.6 |
| Opus 5.5 | About | 81.5 | 100 | 100 |
| Opus 5.5 | Pricing | 56.7 | 100 | 100 |
| GPT-6.3 Astra | Shop | 100 | 100 | 100 |
| GPT-6.3 Astra | About | 100 | 100 | 100 |
| GPT-6.3 Astra | Pricing | 100 | 100 | 100 |

How far the elements moved, as the largest shift in px and the number of elements in the wrong place (median of five runs each):

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec |
|---|---|---:|---:|---:|
| Haiku 5.5 | Shop | 3.50 px / 46 | 1.38 px / 0 | 1.42 px / 0 |
| Haiku 5.5 | About | 4.86 px / 25 | 1.23 px / 0 | 1.23 px / 0 |
| Haiku 5.5 | Pricing | 4.00 px / 45 | 2.03 px / 3 | 1.53 px / 1 |
| Opus 5.5 | Shop | 12.54 px / 110 | 1.42 px / 0 | 6.00 px / 54 |
| Opus 5.5 | About | 4.32 px / 60 | 1.50 px / 1 | 9.25 px / 25 |
| Opus 5.5 | Pricing | 24.30 px / 87 | 3.21 px / 8 | 2.54 px / 6 |
| GPT-6.3 Astra | Shop | 1.62 px / 0 | 1.42 px / 0 | 1.42 px / 0 |
| GPT-6.3 Astra | About | 1.20 px / 0 | 1.20 px / 0 | 1.20 px / 0 |
| GPT-6.3 Astra | Pricing | 2.54 px / 5 | 1.53 px / 0 | 1.53 px / 0 |

- **Opus 5.5 on About had a larger shift with the spec than with Figma MCP:** 9.25 px against 4.32 px. Fewer elements were out of place, 25 against 60. With 8 px allowed, text got 98.7% with the spec and 100% with Figma MCP.
- Against REST JSON, Opus 5.5 with the spec had more elements out of place on Shop (54 against 0) and About (25 against 1).

[The other supplementary measures](./evaluation/details.md): text and icons at 2, 4 and 8 px, the parts of each score, CSS values read from the page, output tokens and time.

### Earlier screens

These three screens were used while the plugin was being fixed, so they do not count for the verdicts. They include the clearest loss of the plugin: Opus 5.5 on the earlier pricing screen.

<details>
<summary>Results on the earlier screens</summary>

Median of five runs, in the order Figma MCP / REST JSON / Exact Design Spec.

| Model | Screen | Icons and boxes (%) | Text (%) | Pixel difference (%) |
|---|---|---:|---:|---:|
| Haiku 5.5 | Login | 57.1 / 100 / 100 | 95.6 / 100 / 100 | 1.32 / 0.50 / 0.55 |
| Haiku 5.5 | Settings | 100 / 100 / 100 | 100 / 100 / 100 | 1.57 / 1.96 / 1.30 |
| Haiku 5.5 | Pricing (earlier) | 94.3 / 100 / 100 | 98.8 / 98.8 / 100 | 2.67 / 1.51 / 1.42 |
| Opus 5.5 | Login | 53.6 / 89.3 / 100 | 95.6 / 100 / 100 | 1.35 / 0.76 / 0.66 |
| Opus 5.5 | Settings | 100 / 95.8 / 100 | 100 / 90.1 / 100 | 1.50 / 2.82 / 1.31 |
| Opus 5.5 | Pricing (earlier) | 80.0 / 65.7 / 45.7 | 96.2 / 95.4 / 87.9 | 3.39 / 4.23 / 6.08 |
| GPT-6.3 Astra | Login | 100 / 100 / 100 | 100 / 100 / 100 | 0.48 / 0.41 / 0.48 |
| GPT-6.3 Astra | Settings | 100 / 100 / 100 | 100 / 99.0 / 100 | 1.18 / 1.32 / 1.07 |
| GPT-6.3 Astra | Pricing (earlier) | 100 / 100 / 100 | 98.8 / 100 / 100 | 1.48 / 1.38 / 1.38 |

The same rule applied to them:

| Model | Compared with | Icons and boxes | Text | Pixel difference |
|---|---|---|---|---|
| Haiku 5.5 | Figma MCP | **More accurate** | Ahead on one screen only | **More accurate** |
| Opus 5.5 | Figma MCP | Ahead on 1, behind on 1 | Ahead on 1, behind on 1 | Ahead on 1, behind on 1 |
| GPT-6.3 Astra | Figma MCP | No clear difference | No clear difference | No clear difference |
| Haiku 5.5 | REST JSON | No clear difference | No clear difference | Ahead on one screen only |
| Opus 5.5 | REST JSON | Ahead on 2, behind on 1 | Ahead on 1, behind on 1 | Ahead on 1, behind on 1 |
| GPT-6.3 Astra | REST JSON | No clear difference | No clear difference | No clear difference |

</details>

## Tokens and cost

### Size of the design data

| Screen | Figma MCP | REST JSON | Exact Design Spec | Against MCP (size) |
|---|---:|---:|---:|---:|
| Shop | 74.7 KB | 707.2 KB | 19.5 KB | 26% |
| About | 40.5 KB | 2,143.9 KB | 13.5 KB | 33% |
| Pricing | 72.2 KB | 873.4 KB | 19.7 KB | 27% |

### Input tokens

Median of five runs. Input tokens also contain the prompt, the picture and the project, and tokens read again from the cache. So they do not shrink as much as the design data does.

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec | Against MCP | Against REST |
|---|---|---:|---:|---:|---:|---:|
| Haiku 5.5 | Shop | 209,999 | 826,175 | 179,265 | −15% | −78% |
| Haiku 5.5 | About | 173,037 | 997,215 | 142,739 | −18% | −86% |
| Haiku 5.5 | Pricing | 206,316 | 880,671 | 153,409 | −26% | −83% |
| Opus 5.5 | Shop | 175,839 | 215,223 | 118,494 | −33% | −45% |
| Opus 5.5 | About | 123,555 | 382,657 | 104,393 | −16% | −73% |
| Opus 5.5 | Pricing | 208,110 | 182,020 | 108,985 | −48% | −40% |
| GPT-6.3 Astra | Shop | 124,459 | 115,404 | 103,903 | −17% | −10% |
| GPT-6.3 Astra | About | 110,324 | 142,996 | 94,212 | −15% | −34% |
| GPT-6.3 Astra | Pricing | 208,709 | 126,418 | 106,458 | −49% | −16% |

### Cost

Estimated API cost of one run in US dollars, median of five. Claude Code calculates it at API prices; it is not a bill. Codex CLI does not report a cost, so GPT-6.3 Astra is missing.

| Model | Screen | Figma MCP | REST JSON | Exact Design Spec | Against MCP | Against REST |
|---|---|---:|---:|---:|---:|---:|
| Haiku 5.5 | Shop | $0.031 | $0.041 | $0.020 | −37% | −52% |
| Haiku 5.5 | About | $0.029 | $0.044 | $0.021 | −27% | −52% |
| Haiku 5.5 | Pricing | $0.026 | $0.038 | $0.018 | −30% | −52% |
| Opus 5.5 | Shop | $0.389 | $0.409 | $0.294 | −24% | −28% |
| Opus 5.5 | About | $0.396 | $0.499 | $0.247 | −38% | −51% |
| Opus 5.5 | Pricing | $0.450 | $0.414 | $0.307 | −32% | −26% |

## Versions

**The scores above belong to commit `45f1c51`.** They showed two defects in `spec.md`, which were fixed in `6e88572`. The published version builds on that commit.

| Defect | What happened | Fix |
|---|---|---|
| Faded pictures | An exported picture already contains the layer's opacity, but the spec also gave that opacity. Some pages applied it twice | The spec now says that the picture already has it |
| Line height | Figma draws a line of 22.4 px as 22 px. With 22.4 in CSS, everything below moves down a little with each line | The spec now says `22 (Figma 22.4)` where the text box proves it |

**The scores do not show the faded pictures**, so we counted them separately. We looked at four places with a gray placeholder picture, one on Shop and three on About, in the pages of all three models: 15 pages per place, 60 cases per input. The picture was faded in 28 of 60 cases with Exact Design Spec, 13 of 60 with REST JSON and none with Figma MCP.

**The line height is the likely reason why Opus 5.5 did worse than with REST JSON.** We rounded only the line heights in the pages Opus had already made and scored them again. Icons and boxes went from 71.7% to 98.6% on Shop, from 84.6% to 95.4% on About, and stayed at 99.0% on Pricing. This is a separate measurement made after the evaluation, with [its own data](./evaluation/data/line-height.csv). Whether Opus does as well with the new `spec.md` has not been measured.

### Check of the fix

On 2026-12-30 Haiku 5.5 ran 15 more times with `6e88572`: the same three screens, 5 runs each, everything else unchanged. **This only checks the fix. It is not a new score**, because we had already seen the results on these screens.

- Faded pictures, counting all 12 placeholder pictures on Shop and About in the 5 Haiku runs: 57 of 60 with `45f1c51`, 0 of 60 with `6e88572`. This is another count than the 28 of 60 above, which covers four of these places and all three models.
- The cost was 7–17% higher than with `45f1c51`. The ranges overlap, so we cannot say whether the version is the reason. It was still 44–49% lower than with REST JSON and 14–32% lower than with Figma MCP.
- On About, the input tokens were 11% above Figma MCP.

| Screen | Icons and boxes (%) `45f1c51` | `6e88572` | Cost `45f1c51` | `6e88572` | Input tokens `45f1c51` | `6e88572` |
|---|---:|---:|---:|---:|---:|---:|
| Shop | 100 | 100 | $0.020 | $0.021 | 179,265 | 185,324 |
| About | 100 | 100 | $0.021 | $0.025 | 142,739 | 191,353 |
| Pricing | 100 | 100 | $0.018 | $0.020 | 153,409 | 144,497 |

## Limits

- **One design system.** Three screens of Simple Design System do not stand for all designs.
- **MCP was one saved response.** Figma's MCP server has more tools, and an agent can call them while it works. We tested neither.
- **Fixed coordinates.** With Exact Design Spec, Haiku 5.5 placed 81–94% of the elements by coordinates (median per screen). With REST JSON it was 81–98%, with Figma MCP 4–20%. On About, two of the five runs with the spec used normal layout instead. Coordinates help the score and make code harder to change. Maintainability and other screen widths were not measured.
- **What the scores miss.** The picture inside an image, and the exact outline of a shape, only show up in the pixel difference.
- **Thin borders that moved.** The scorer measures to the nearest line of a border. A box that moved can be recorded as up to one border width closer than it is. The card in the README picture is 3 px off and recorded as 2 px. The rule is the same for every input.
- **What the spec itself leaves out.** We changed one value at a time in recorded Figma data and looked for it in `spec.md`. [The numbers and the known losses](./evaluation/details.md#what-the-spec-leaves-out).
- **We had seen part of it before.** Shop was also used in trial runs before the rules were fixed, and Pricing shares its cards with one of the earlier screens.
- **Another comparison found no difference.** In an earlier private comparison with four screens we found no difference between the inputs.
- **Not independent.** The author of the plugin made this evaluation with Claude Code. Another model reviewed it and the numbers were computed again by separate code, but no other person has checked it.

## Repeating it

### Compute the numbers and charts again

This needs only Python 3.9 or later, no packages:

```bash
python3 docs/evaluation/summarize.py
python3 docs/evaluation/make_charts.py
```

| File | Content |
|---|---|
| [`runs.csv`](./evaluation/data/runs.csv) | One line for each of the 270 runs: scores, tokens, cost, time |
| [`fix-check.csv`](./evaluation/data/fix-check.csv) | The 15 runs with the fixed version |
| [`details.csv`](./evaluation/data/details.csv) | The supplementary measures of the 270 runs |
| [`line-height.csv`](./evaluation/data/line-height.csv) | The 45 pages of Opus 5.5 scored again with rounded line heights |
| [`spec-size.csv`](./evaluation/data/spec-size.csv) | Size of 35 frames as REST JSON and as `spec.md`, for the changelog |
| [`summary.json`](./evaluation/data/summary.json) | Medians and verdicts, written by `summarize.py --write` |

### Run the experiment again

The runner, the scorer, the answer keys and the generated pages are not in this repository, so you cannot repeat our runs exactly. To run your own version of the comparison:

1. Duplicate the [Simple Design System](https://www.figma.com/community/file/1380235722331273046) file. The frames are `175:7790` (Shop), `562:8616` (About) and `175:5828` (Pricing).
2. Save one `get_design_context` response per frame, the REST JSON, and the `spec.md` this tool makes.
3. Create a new project with Vite, React, TypeScript, Tailwind CSS v4 and shadcn/ui.
4. Give an agent the prompt, the picture, the fonts and one of the three inputs, in a new folder for each run. Allow one answer, 5 times per combination.
5. Open each page in Chrome at the size of the design and compare it with Figma's render, using the tolerances above.

Our runs used macOS 26.2, Google Chrome 159.0.8154.59 and Node.js 22.14.0.

## Sources

- Screens: [Simple Design System](https://www.figma.com/community/file/1380235722331273046) by Figma, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The comparison picture in the README shows crops of the design and of pages generated from it.
- Earlier screens: [Simple Login](https://www.figma.com/community/file/1300432160609727073) by Saad Shaikh, [Medilert](https://www.figma.com/community/file/1389726377579812771) by Salvatore, and a section of Simple Design System. All three are CC BY 4.0. We set the text of Medilert in another font, and removed the header, hero and footer of the pricing page.
- Starting point of the design: Anthropic, [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), 2026.
- The inputs: [Figma MCP server](https://developers.figma.com/docs/figma-mcp-server/), [Figma REST API](https://developers.figma.com/docs/rest-api/file-endpoints/).
