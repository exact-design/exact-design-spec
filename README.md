# Exact Design Spec

[한국어](./README.ko.md)

<p align="center">
  <strong>Extract the exact values of a Figma frame into a spec your coding agent can build from.</strong>
</p>

<p align="center">
  Claude Haiku 5.5 passed <strong>100%</strong> of the icon and box checks with it, and <strong>65&#8288;–&#8288;71%</strong> with Figma MCP.<br>
  Opus 5.5 did better than with Figma MCP, but worse than with REST JSON.<br>
  Median of 5 runs on each of 3 screens. <a href="#evaluation">Evaluation</a>
</p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.0-blue">
  <img alt="license" src="https://img.shields.io/badge/License-MIT-yellow.svg">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-brightgreen">
</p>

Exact Design Spec is a design extractor for Figma. It works as a plugin for Claude Code and Codex, and as a plain command-line tool. Python 3.9+ standard library only; no packages to install for the main path.

## Quickstart

**1. Install the plugin.** In Claude Code:

```bash
claude plugin marketplace add exact-design/exact-design-spec
claude plugin install exact-design-spec@exact-design-spec
```

In Codex:

```bash
codex plugin marketplace add exact-design/exact-design-spec
codex plugin add exact-design-spec@exact-design-spec
```

**2. Give it a Figma token.** Create a personal access token with the scopes `file_content:read` (required) and `file_metadata:read` (recommended, it saves one [limited request](#figmas-request-limits) per run). Save it in `~/.figma-token`, either as the bare token or as a `FIGMA_TOKEN=figd_...` line (an `export` prefix is fine).

**3. Ask the agent.** Paste the link to your own frame. In Claude Code:

```text
/exact-design-spec Extract an implementation spec from this Figma frame: https://www.figma.com/design/AbC123/Shop?node-id=12-34
```

In Codex:

```text
$exact-design-spec:exact-design-spec Extract an implementation spec from this Figma frame: https://www.figma.com/design/AbC123/Shop?node-id=12-34
```

The agent collects the frame, compiles it, and hands you `spec.md`. Nothing obliges you to verify anything afterwards.

## Evaluation

Each result is for one model. The accuracy numbers are icon and box checks passed, as the median of five runs on each of three screens.

- **Haiku 5.5: more accurate than Figma MCP.** 100% on all three screens, against 65–71% with MCP. Text and pixel difference were better too.
- **Haiku 5.5: about half the cost of REST JSON**, with 78–86% fewer input tokens. Accuracy was ahead on one screen for icons and boxes, with no clear difference otherwise. Against MCP the cost was 27–37% lower.
- **Opus 5.5: more accurate than Figma MCP.** 72–99%, against 37–45% with MCP. Text and pixel difference were better too.
- **Opus 5.5: less accurate than REST JSON.** 72–99%, against 98–100% with REST JSON. Text was less accurate too, and pixel difference was behind on one screen.
- **GPT-6.3 Astra: no clear difference**, except that it was ahead of MCP on one screen for icons and boxes.

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="./docs/evaluation/img/accuracy-haiku.en.dark.svg"><img alt="Icon and box checks passed. Claude Haiku 5.5 · median of 5 runs · higher is better. Shop, Figma MCP: 64.8%; Shop, REST JSON: 100%; Shop, Exact Design Spec: 100%; About, Figma MCP: 70.8%; About, REST JSON: 100%; About, Exact Design Spec: 100%; Pricing, Figma MCP: 71.1%; Pricing, REST JSON: 97.9%; Pricing, Exact Design Spec: 100%." src="./docs/evaluation/img/accuracy-haiku.en.light.svg" width="400"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="./docs/evaluation/img/cost-haiku.en.dark.svg"><img alt="Estimated API cost of one screen. Claude Haiku 5.5 · median of 5 runs · lower is better. Shop, Figma MCP: $0.031; Shop, REST JSON: $0.041; Shop, Exact Design Spec: $0.020; About, Figma MCP: $0.029; About, REST JSON: $0.044; About, Exact Design Spec: $0.021; Pricing, Figma MCP: $0.026; Pricing, REST JSON: $0.038; Pricing, Exact Design Spec: $0.018." src="./docs/evaluation/img/cost-haiku.en.light.svg" width="400"></picture>
</p>

"100%" means that every check of the place, fill, border, corners and shadow of the icons and boxes passed. It does not mean the page is identical to the design, or that every run was perfect: 11 of the 15 Haiku runs with the spec passed every check, and the lowest got 89.7%. The cost is what Claude Code estimates at API prices.

### What it looks like

<picture><source media="(prefers-color-scheme: dark)" srcset="./docs/evaluation/img/comparison.en.dark.png"><img alt="One card of the About screen in the Figma design, made with Figma MCP, and made with Exact Design Spec at commit 45f1c51. With Figma MCP the card sits 3 px too high. With Exact Design Spec it is in place, but the picture in it is too faint." src="./docs/evaluation/img/comparison.en.light.png" width="800"></picture>

The same card on the About screen, made by Haiku 5.5. Below, its corner is enlarged, and the dashed line is where the design has the top edge.

- **Figma MCP:** the card sits 3 px too high, which is hard to see at normal size. The six cards on this screen are 1 to 3 px too high, and this is one of the two that are 3 px off.
- **Exact Design Spec:** the card is in place, but the picture in it is too faint. The scores do not show this defect of the evaluated version `45f1c51`. It was [fixed afterwards](./docs/evaluation.md#versions): 0 of 60 pictures were too faint in the check.

Both pages are scored runs, picked by rule: the run with the median icon and box score, and the first one if several have it.

### By model

Icon and box checks passed (%), for the Shop / About / Pricing screens:

| Model | Figma MCP | REST JSON | Exact Design Spec |
|---|---:|---:|---:|
| Haiku 5.5 | 64.8 / 70.8 / 71.1 | 100 / 100 / 97.9 | 100 / 100 / 100 |
| Opus 5.5 | 37.2 / 44.6 / 43.3 | 100 / 98.5 / 97.9 | 71.7 / 84.6 / 99.0 |
| GPT-6.3 Astra | 98.6 / 100 / 97.9 | 100 / 100 / 100 | 100 / 100 / 100 |

What that means under the rule we fixed before the runs, for all three measures:

| Model | Compared with | Icons and boxes | Text | Pixel difference |
|---|---|---|---|---|
| Haiku 5.5 | Figma MCP | **More accurate** | **More accurate** | **More accurate** |
| Opus 5.5 | Figma MCP | **More accurate** | **More accurate** | **More accurate** |
| GPT-6.3 Astra | Figma MCP | Ahead on one screen only | No clear difference | No clear difference |
| Haiku 5.5 | REST JSON | Ahead on one screen only | No clear difference | No clear difference |
| Opus 5.5 | REST JSON | **Less accurate** | **Less accurate** | Behind on one screen only |
| GPT-6.3 Astra | REST JSON | No clear difference | No clear difference | No clear difference |

"No clear difference" does not mean equal.

### How we measured

| Part | What we did |
|---|---|
| Task | Add one screen to a new React project. One answer, without seeing the result |
| Screens | Three frames of Figma's Simple Design System that were not used to develop the plugin: Shop and Pricing (1200 px wide), About (375 px) |
| Design data | One saved `get_design_context` response from Figma MCP, or JSON in the REST API's format exported from Figma's editor, or `spec.md`. Each came with its image files. The prompt, picture and fonts were the same |
| Runs | 5 for each model, screen and input: 135 in all. None failed |
| Scoring | By a program that compares the page with Figma's own render. No model judges anything |
| "More accurate" | Ahead by at least 2 points (0.5 for pixels) on two of three screens, and behind on none |

Good to know before you rely on it:

- All three screens come from one design system. Other designs may give other results.
- An agent that calls MCP several times while it works was not tested.
- One small shift makes everything below it count as wrong, so the gap to MCP looks larger in the scores than on the screen.
- In most runs with the spec or REST JSON, Haiku placed elements by fixed coordinates. That matches the picture, but is harder to maintain. We did not measure maintainability or other screen widths.
- The scores belong to commit `45f1c51`. Two defects were fixed after that, and the [check of the fix](./docs/evaluation.md#versions) is not a new score.

[Full method, every result and the data of each run](./docs/evaluation.md)

<sub>Screens: [Simple Design System](https://www.figma.com/community/file/1380235722331273046) by Figma, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The comparison picture shows crops of the design and of pages generated from it.</sub>

## About the name

Formerly `figma-lossless`. 1.0 renamed everything and retired the enforcement hooks. Coming from 0.7.1? The [changelog](./CHANGELOG.md) has the commands to switch.

"Figma" appears here only to say what the tool reads. This project is not made by or affiliated with Figma, Inc.

## Why

Hand an agent a Figma link and say "build this", and the design gets paraphrased: `#F7F8F9` becomes "light grey", an 8px gap becomes "some spacing". This tool reads the Figma REST data for the frames you name, pinned to one file version, and writes a short document with the exact values: one line per layer. A value it cannot express gets a `⚠` with what Figma sent, so a diamond gradient, which CSS does not have, is never mistaken for no gradient.

## What a spec looks like

Part of the tool's own output for a small made-up screen:

```markdown
## Before you start

- Graphics to export from Figma (3): `5:01` Mail, `5:11` Mail, `5:21` Mail. A `graphic` line gives place, size and colors, never the shape: export the node it names. The file already has its colors, opacity, effects and rotation.
- Layers filled with an image (1): `1:7`. The image is not in this spec; `imageRef` on the line is Figma's id for it. A picture exported from the layer already has the opacity, radius, shadows and rotation on its line, and the layers inside it: do not add those again. The original image has none of them.
- Fonts: Rubik 500, 600, 700.

## Layers

- frame "Create account" 393×852 at (0, 0): background #FFFFFF
  - frame "Form" 353×200 at (20, 60): column; gap 24; padding 4 0 0 0; width hug; height hug
    - text "Create account" 250×44 at (20, 64): Rubik 600 36/44; tracking -0.36; #404040
    - text "First line\nsecond\u00a0line" 120×24 at (20, 132): Rubik 500 16/24; #404040
    - text "Questions? Contact support" 120×24 at (20, 180): Rubik 500 16/24; #404040
      - "Contact support" → weight 700; #7797F0
  - rectangle "Card" 160×80 at (20, 280): background top linear-gradient(153.43deg, rgba(0, 0, 0, 0.5) 0%, rgba(255, 255, 255, 0) 100%), below #FF8383; border-bottom 2 solid rgba(0, 0, 0, 0.1) outside; radius 12 12 0 0; filter blur(4px) (Figma blur 8); shadow 0 4 12 rgba(0, 0, 0, 0.25)
  - rectangle "Photo" 80×80 at (200, 280): image fill cover (imageRef 0a1b2c); radius 40; opacity 0.8, which an export of this layer already has; `1:7`
  - frame "Row" 353×48 at (20, 400): row; gap 12; align center; padding 12 16; width fill; height hug; background #FFFFFF; border 1 solid #E6E6E6 inside, takes no room; radius 8
    - graphic "Mail" 16×16 at (36, 416): stroke #808080 1.5; export `5:01`
    - text "Email" 120×24 at (64, 412): Rubik 500 16/24; #404040
  - same as above at (20, 460); texts: "Phone"; ids: `5:11`
  - same as above at (20, 520); texts: "Password"; ids: `5:21`
```

Positions are measured from the screen's corner, sizes are CSS px, and text is quoted exactly. The top of every spec explains the words it uses. [More on reading one](#reading-a-spec).

## Terminal

Install once from git (there is no PyPI or npm package):

```bash
pipx install git+https://github.com/exact-design/exact-design-spec
```

`uv tool install` takes the same address. Then three commands. Both values come from the frame's URL: the file key is the part after `/design/`, and `node-id=12-34` becomes `12:34`. Separate several frames with commas.

```bash
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"
OUT="figma-spec/$FILE_KEY"

exact-design-spec collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output "$OUT/evidence" --include-images &&
exact-design-spec compile --rest-input "$OUT/evidence" --output "$OUT/bundle" --feature-id my-feature &&
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md"
```

Keep the `&&`. Without it, a failed `collect` is followed by a spec made from whatever an earlier run left behind. Give each Figma file its own directory for the same reason.

If only rendered images failed, `collect` still exits `2` and prints `"complete": true` with `"imagesComplete": false`. The spec does not use those images, so run the other two commands anyway. Run `collect` again later if you want the pictures.

To run all this without installing anything, put `uvx --from git+https://github.com/exact-design/exact-design-spec` in front of every `exact-design-spec`, in the examples below as well:

```bash
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"
OUT="figma-spec/$FILE_KEY"

uvx --from git+https://github.com/exact-design/exact-design-spec exact-design-spec collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output "$OUT/evidence" --include-images &&
uvx --from git+https://github.com/exact-design/exact-design-spec exact-design-spec compile --rest-input "$OUT/evidence" --output "$OUT/bundle" --feature-id my-feature &&
uvx --from git+https://github.com/exact-design/exact-design-spec exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md"
```

Leave out layers nobody should build, with everything inside them:

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --exclude "Status Bar,Home Indicator"
```

Export some of the screens. The spec says how many of the bundle's screens it covers:

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/home.md" --screens "12:34"
```

Get the content as JSON, with hidden layers and every compiled value. Or keep Markdown and end every line with its Figma node id, or print every property Figma returned under each line, for debugging:

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.json" --format json
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --node-ids
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/debug.md" --all-properties
```

Download the icons and illustrations the spec names, as SVG and at the version it was made from. Files already there at that version are not asked for again. For a photo, add `--format png`:

```bash
exact-design-spec collect-graphics --bundle "$OUT/bundle" --node-ids "5:01,I12:40;3:4" --output "$OUT/graphics"
```

Export only the copy, as JSON or CSV, to compare with a message catalog:

```bash
exact-design-spec export-copy --bundle "$OUT/bundle" --output "$OUT/copy.json"
exact-design-spec export-copy --bundle "$OUT/bundle" --output "$OUT/copy.csv" --format csv
```

From a source checkout, without installing:

```bash
PYTHONPATH=src python3 -m exact_design_spec --help
```

### The token

`collect` reads `~/.figma-token`, the file you name with `--token-file`, or the `FIGMA_TOKEN` environment variable, and sends the token only to `api.figma.com`. In a shared `.env`, it uses the `FIGMA_TOKEN` or `FIGMA_..._TOKEN` line and ignores the rest. If the file has other assignments and no such line, it is refused, so that another service's secret is never sent to Figma. Error messages never quote the file, and a response that contains the token is not written to disk.

### Figma's request limits

Figma limits how often the endpoints that return a design may be called. The limit follows the plan of the file, and files on the free plan get a small number per month, so `collect` asks as rarely as it can:

| Limited request | Per run |
|---|---|
| the frames, all together | 1 |
| rendered PNGs, with `--include-images` | 1 |
| the file version, if the token lacks `file_metadata:read` | 1 |
| graphics, with `collect-graphics` | 1 |

A very long list of frames takes more. So does a list that is too large for one answer: if Figma refuses it for its size or does not answer in time, `collect` asks for each half instead. Frames and images already collected at the current file version are not requested again, also when a run in between asked for other frames, and a run that was interrupted continues where it stopped. Name all the frames you need in one `--node-ids` list; one command per frame costs one run each.

When the limit is reached, `collect` stops and says when Figma allows the next request, which can be days away. What was collected is kept. Run the same command again after that time and it asks only for the rest. Trying sooner does not help. A wait of up to 60 seconds is sat out; `--max-wait` changes that number. All waits of one run together never pass 5 minutes, so a value above 300 changes nothing: the run stops, says so, and continues when you run the command again. Figma can change its limits at any time: see [its rate limit page](https://developers.figma.com/docs/rest-api/rate-limits/).

## What you get

| File | What it is |
|---|---|
| `evidence/` | What the Figma REST API returned, one file per frame with a SHA-256 hash, pinned to one file version, plus rendered PNGs (header checked, not decoded). Records what was asked for and what arrived. |
| `bundle/` | The compiled Design IR and per-property accounting. Machine-shaped; input to the exports. |
| `spec.md` | The document to build from: one line per visible layer, in Figma's order, with its exact text, size, position, layout, colors, type and effects. Lists up front what it does not hold: graphics to export, images, values it could not express. |
| `copy.json` | Every string exactly as Figma stores it, spaces and line breaks included, with its node id, its screen and `visible`. Text on hidden layers is included with `visible: false`. |

`evidence/` and `bundle/` contain local paths and short-lived asset URLs, so `collect` and `compile` write a `.gitignore` containing `*` into them. They never change an existing `.gitignore`, and never write one at the root of a git repository. If that leaves the output unignored, they warn on stderr.

## Exit codes

| Command | `0` | `2` | `1` |
|---|---|---|---|
| `collect` | everything expected was collected at the pinned version | incomplete: a node or image failed, Figma's request limit was reached, or a response reported another file version than the pinned one | bad input, no usable token, Figma refused the file, or its limit stopped the run before it wrote anything (earlier evidence is unchanged) |
| `collect-graphics` | every file is there | a graphic failed, or Figma's request limit was reached; what arrived is kept | bad input, no usable token, or a bundle that was not compiled from REST evidence |
| `compile` | compiled; missing screens are on stderr, and `accountingViolations` in the output counts properties this version does not know | | bad input, or evidence from another file version than its manifest says |
| `export-design` | spec written | refused: a requested screen was never collected, the bundle has no screens, or the collection is not marked complete (not checked with `--screens`) | bad input |
| `export-copy` | written | refused: for the same reasons | bad input |

A usage error, such as a misspelled option or a missing argument, exits `2` for every command and prints a line starting with `usage:`.

`compile` exits `0` even with screens missing. The exports are what refuse. To export anyway, with the missing screens named in the spec or, for copy, on stderr and in the printed summary:

```bash
exact-design-spec export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --allow-incomplete
exact-design-spec export-copy --bundle "$OUT/bundle" --output "$OUT/copy.json" --allow-incomplete
```

A property this version does not know, or cannot express, does not stop the export. It is marked in the spec. Unknown properties are counted on stderr; the number of layers with a value it cannot express is `layersNotFullyExpressed` in the JSON on stdout.

## Reading a spec

**Before you start** lists what is not in the layer lines:

- **Graphics to export.** Icons, logos and illustrations are one `graphic` line each: place, size, colors, and the node id after `export`. The shape is not in the spec. `collect-graphics` downloads all of them as SVG in one request (a list of hundreds takes a few). You can also export them in Figma: select the layer, then *Export* in the right panel.
- **Layers filled with an image.** The line says how the image fills the box and gives Figma's `imageRef`. The image itself is not downloaded. A PNG exported from the layer already has the layer's opacity, so the line says not to add it again; the original image does not have it. For a vector that is not a box, the line also has its `outline` as an SVG path; for a slice or a ring, its angles and hole.
- **⚠ Properties unknown to this version.** Figma returned something this version has never heard of. The raw JSON is on the layer, cut at 200 characters. It may or may not change the picture.
- **⚠ Layers with a value this version cannot express**, such as a mask or the blend mode of a single fill. The layer says `⚠ not expressed:` with Figma's value. Decide what to do about each one; the spec is not complete without them.
- **⚠ Text that could not be read.** Figma returned a text layer without its characters, so ask for that copy.
- **Variables.** The values are exact; only the names are missing. A table at the end lists each variable's id, value and use.

If screens are missing, or you exported only some of them with `--screens`, this part says so and names every screen that has a problem, including the ones you left out.

**Layers** is the screen. `same as above` repeats the layer before it, with new positions and, where they differ, new texts. Hidden layers are named at their parent as `hidden, not drawn` and must not be built; the JSON export has their details.

`16/22 (Figma 22.4)` is a font size and a line height. Figma's own value is 22.4, but it draws each line of that text 22 px high: a box with four lines is 88 px high, not 89.6. Use 22: in CSS, 22.4 would push everything below down by 0.4 px per line. The spec says this only where the height of the text box proves it.

### Variable names

Figma's REST API gives the id of a variable but not its name, unless the file is on an Enterprise plan. If you know the names, put them in a JSON file and pass it to `compile` with `--variable-defs`. Each name must be listed under its id, as in the table at the end of the spec:

```json
{"VariableID:12:34": {"name": "primary/500"}}
```

The spec then says `#FF8383 (primary/500)`. A list of names and values without ids, which is what Figma's MCP tool `get_variable_defs` returns, cannot be matched to layers.

## Known limits

- The extract path is only as complete as the Figma data: states nobody drew, responsive intent and locale rules are not in the file. Settle them with a PRD or a person.
- Some values are marked `⚠ not expressed` rather than solved: masks, the blend mode of a single fill, and gradients CSS cannot paint exactly.
- The shapes of graphics and the bytes of image fills are not in the spec; it says which nodes to get. An image that fills a layer with other layers in it can only be rendered together with them, so ask for the original.
- A line height with a fraction is turned into the whole number Figma draws only where the height of the text box leaves no other answer. Where that height is fixed, or has a part of paragraph spacing or of a second line height in it, the spec keeps Figma's own value, such as 22.4.
- The color of an underline is not in Figma's REST data. The spec says so where it matters.
- Rendered PNGs get a header check (signature, IHDR chunk, dimensions). Their pixels are not decoded.
- The MCP fallback (`compile --input`) extracts a narrower style contract, has trimmed rather than verbatim copy, and has no collection-completeness proof.
- Verify mode (below): a passing "real data in the slot" check is not proof of a real API connection; locale-dependent formats (`1` / `1 item`) can be misjudged as fixed copy; behavior is only checked as far as a human-written E2E test goes; pixel comparison is tolerance-based and secondary.

## Verify mode (experimental)

The tool also has a locked, experimental verify mode: Playwright capture of an implementation plus 12 gates that compare it to the compiled contract. It is off by default, is not part of the supported product, and may change. The Claude Code and Codex hooks that used to hold a session until verification finished were retired in 1.0: they added friction and setup steps without a demonstrated benefit for this tool. They remain at tag `v0.7.1`. See [docs/verification.md](./docs/verification.md) for how to unlock it (needs the `verify` extra for Pillow).

## Docs

| Doc | When to read |
|---|---|
| [Skill](./skills/exact-design-spec/SKILL.md) | The steps an agent follows |
| [Evaluation](./docs/evaluation.md) | How accuracy and cost were measured, full results, per-run data |
| [Supplementary measures](./docs/evaluation/details.md) | Shifts, tolerances, CSS values and what the spec leaves out |
| [Architecture](./docs/architecture.md) | How collection, compilation and export are split |
| [Verify mode](./docs/verification.md) | The experimental gates and their setup |
| [Gate design rationale](./docs/gate-design-rationale.md) | Why the gates judge the way they do |
| [Example contracts](./examples/sign-in/) | What the four verify-mode contract files look like |
| [Security](./SECURITY.md) | What evidence contains and how to handle it |
| [Changelog](./CHANGELOG.md) | What changed in each release |

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-version.sh
```

## License

[MIT](./LICENSE)

Made by [Junseong Jeon](https://jujeon42.github.io)
