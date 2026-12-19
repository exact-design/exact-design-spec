# Exact Spec for Figma

[한국어](./README.ko.md)

<p align="center">
  <strong>Turn a Figma frame into a spec an agent can implement exactly, with nothing silently dropped.</strong>
</p>

<p align="center">
  <img alt="version" src="https://img.shields.io/badge/version-1.0.0-blue">
  <img alt="license" src="https://img.shields.io/badge/License-MIT-yellow.svg">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-brightgreen">
</p>

Works as a plugin for Claude Code and Codex, and as a plain command-line tool. Python 3.9+ standard library only; no packages to install for the main path.

Formerly `figma-lossless`. 1.0 renamed everything and retired the enforcement hooks; see the [changelog](./CHANGELOG.md).

"Figma" appears here only to say what the tool reads. This project is not made by or affiliated with Figma, Inc.

## Why

Hand an agent a Figma link and say "build this", and the design gets paraphrased: `#F7F8F9` becomes "light grey", an 8px gap becomes "some spacing". This tool reads the Figma REST data for the frames you name, pinned to one file version, accounts for every property Figma returned, and writes a document with the exact values. Anything it cannot turn into a value is listed as such, so a gradient it could not express is never mistaken for a gradient that did not exist.

## Quickstart

**1. Install the plugin.** In Claude Code:

```bash
claude plugin marketplace add joonseong11/exact-spec
claude plugin install exact-spec@exact-spec
```

In Codex:

```bash
codex plugin marketplace add joonseong11/exact-spec
codex plugin add exact-spec@exact-spec
```

**2. Give it a Figma token.** Create a personal access token with the scopes `file_content:read` (required) and `file_metadata:read` (recommended, it saves one [limited request](#figmas-request-limits) per run). Save it in `~/.figma-token`, either as the bare token or as a `FIGMA_TOKEN=figd_...` line (an `export` prefix is fine).

**3. Ask the agent.** Paste the link to your own frame:

```text
/exact-spec Extract an implementation spec from this Figma frame: https://www.figma.com/design/AbC123/Shop?node-id=12-34
```

The agent collects the frame, compiles it, and hands you `spec.md`. Nothing obliges you to verify anything afterwards.

## Terminal

Install once from git (there is no PyPI or npm package):

```bash
pipx install git+https://github.com/joonseong11/exact-spec
```

`uv tool install` takes the same address. To run it without installing anything:

```bash
uvx --from git+https://github.com/joonseong11/exact-spec exact-spec --help
```

Then three commands. Both values come from the frame's URL: the file key is the part after `/design/`, and `node-id=12-34` becomes `12:34`. Separate several frames with commas.

```bash
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"

exact-spec collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output evidence --include-images
exact-spec compile --rest-input evidence --output bundle --feature-id my-feature
exact-spec export-design --bundle bundle --output spec.md
```

Leave out layers nobody should build, with everything inside them:

```bash
exact-spec export-design --bundle bundle --output spec.md --exclude "Status Bar,Home Indicator"
```

Export some of the screens. The spec says how many of the bundle's screens it covers:

```bash
exact-spec export-design --bundle bundle --output home.md --screens "12:34"
```

Get the same content as JSON, or a Markdown spec that also keeps zero values and the style of hidden layers:

```bash
exact-spec export-design --bundle bundle --output spec.json --format json
exact-spec export-design --bundle bundle --output spec.md --all-properties
```

Export only the copy, as JSON or CSV, to compare with a message catalog:

```bash
exact-spec export-copy --bundle bundle --output copy.json
exact-spec export-copy --bundle bundle --output copy.csv --format csv
```

From a source checkout, without installing:

```bash
PYTHONPATH=src python3 -m exact_spec --help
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

A very long list of frames, or one Figma cannot serve in one answer, takes more. Frames and images already collected at the current file version are not requested again. Name all the frames you need in one `--node-ids` list; one command per frame costs one run each.

When the limit is reached, `collect` stops and says when Figma allows the next request, which can be days away. What was collected is kept. Run the same command again after that time and it asks only for the rest. Trying sooner does not help. A wait of up to 60 seconds is sat out; `--max-wait` changes that number. Figma can change its limits at any time: see [its rate limit page](https://developers.figma.com/docs/rest-api/rate-limits/).

## What you get

| File | What it is |
|---|---|
| `evidence/` | What the Figma REST API returned, one file per frame with a SHA-256 hash, pinned to one file version, plus rendered PNGs (header checked, not decoded). Records what was asked for and what arrived. |
| `bundle/` | The compiled Design IR and per-property accounting. Machine-shaped; input to the exports. |
| `spec.md` | One readable document: element tree in Figma's parent/child order, exact copy on the node that shows it, geometry, color, type, effects, layout, per-range text styles, design tokens. Layers hidden in the design are marked "must not render". |
| `copy.json` | Every string exactly as Figma stores it, spaces and line breaks included, with its node id, its screen and `visible`. Text on hidden layers is included with `visible: false`. |

`evidence/` and `bundle/` contain local paths and short-lived asset URLs, so `collect` and `compile` write a `.gitignore` containing `*` into them. They never change an existing `.gitignore`, and never write one at the root of a git repository. If that leaves the output unignored, they warn on stderr.

## Exit codes

| Command | `0` | `2` | `1` |
|---|---|---|---|
| `collect` | everything expected was collected at the pinned version | incomplete: a node or image failed, Figma's request limit was reached, or a response reported another file version than the pinned one | bad input, no usable token, Figma refused the file, or its limit stopped the run before it wrote anything (earlier evidence is unchanged) |
| `compile` | compiled; missing screens are on stderr, `accountingViolations` is in the output | | bad input, or evidence from another file version than its manifest says |
| `export-design` | spec written | refused: a requested screen was never collected, the bundle has no screens, or a selected screen has accounting violations | bad input |
| `export-copy` | written | refused: a requested screen was never collected, or the bundle has no screens | bad input |

A usage error, such as a misspelled option or a missing argument, exits `2` for every command and prints a line starting with `usage:`.

`compile` exits `0` even with screens missing or accounting violations. The exports are what refuse. To export anyway, with the gap written into the spec or, for copy, reported on stderr and in the printed summary:

```bash
exact-spec export-design --bundle bundle --output spec.md --allow-incomplete
exact-spec export-copy --bundle bundle --output copy.json --allow-incomplete
```

## Reading the Fidelity summary

`spec.md` opens with a Fidelity block:

```text
- Compiled: 39 property kinds across 8 nodes; values below are exact.
- Not compiled: 7 — each is marked `⚠ Not compiled` on its node; implement it from the raw evidence.
- Preserved opaque: 17 property kinds kept verbatim in the evidence. Metadata is not repeated here; one that changes the result is stated on its node unless it has its default value.
- Accounting violations: 0
- Unresolved variables: 1 — the value is exact, only the token name is unknown; the variable id is on the node. Compile with `--variable-defs` to name them.
```

- **Compiled** values are exact. Implement them as written.
- **Not compiled** is something Figma returned and the tool knows about but cannot express, such as a `GRADIENT_RADIAL` fill, a vector outline or a mask. Each one is a `⚠ Not compiled: ...` line on its node. Read the value from the raw evidence file named under the screen heading, or tell whoever owns the design that it is open. Do not treat the spec as complete while this count is above zero.
- **Preserved opaque** properties stay in the evidence. Identifiers and other metadata are not repeated in the spec. One that can change the result, such as a rotation, clipping or a dashed stroke, is listed on its node under "also set in Figma" unless it has its default value.
- **Accounting violations** are properties the compiler could not classify at all. `export-design` refuses to run until there are none, or lists each one when you pass `--allow-incomplete`.
- **Unresolved variables** are bound to a design token whose name the evidence does not contain. The value is exact and the variable id is next to it.
- **Unreadable text nodes** came back from Figma without characters, so their copy is missing. The line appears only when there are any, and each node is listed.

Image fills are flagged the same way, because the tool does not download them and an empty asset list does not mean the design has no images.

If screens are missing, or you exported only some of them with `--screens`, the lines above the Fidelity block say so and name every screen that has a problem, including the ones you left out.

## Known limits

- The extract path is only as complete as the Figma data: states nobody drew, responsive intent and locale rules are not in the file. Settle them with a PRD or a person.
- Some values are listed as `Not compiled` rather than expressed: radial and other non-linear gradients, layer blend modes, vector outlines, masks, grid auto layout. They are visible, not solved.
- Image fills are detected but their image bytes are not fetched.
- Variable (design token) names need the Figma MCP `get_variable_defs` output, passed with `--variable-defs`; the REST Variables API is Enterprise-only.
- Rendered PNGs get a header check (signature, IHDR chunk, dimensions). Their pixels are not decoded.
- The MCP fallback (`compile --input`) extracts a narrower style contract, has trimmed rather than verbatim copy, and has no collection-completeness proof.
- Verify mode (below): a passing "real data in the slot" check is not proof of a real API connection; locale-dependent formats (`1` / `1 item`) can be misjudged as fixed copy; behavior is only checked as far as a human-written E2E test goes; pixel comparison is tolerance-based and secondary.

## Verify mode (experimental)

The tool also has a locked, experimental verify mode: Playwright capture of an implementation plus 12 gates that compare it to the compiled contract. It is off by default, is not part of the supported product, and may change. The Claude Code and Codex hooks that used to hold a session until verification finished were retired in 1.0: they added friction and setup steps without a demonstrated benefit for this tool. They remain at tag `v0.7.1`. See [docs/verification.md](./docs/verification.md) for how to unlock it (needs the `verify` extra for Pillow).

## Benchmark

Benchmark results will be published here.

## Docs

| Doc | When to read |
|---|---|
| [Skill](./skills/exact-spec/SKILL.md) | The steps an agent follows |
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
