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

**1. Install the plugin.**

```bash
# Claude Code
claude plugin marketplace add joonseong11/exact-spec
claude plugin install exact-spec@exact-spec

# Codex
codex plugin marketplace add joonseong11/exact-spec
codex plugin add exact-spec@exact-spec
```

**2. Give it a Figma token.** Create a personal access token with only the `file_content:read` scope and put it in `~/.figma-token` (a bare token, `FIGMA_TOKEN=figd_...`, or `export FIGMA_TOKEN=figd_...`). A file that also holds other services' secrets, such as a whole `.env`, is refused rather than guessed at.

**3. Ask the agent.**

```text
/exact-spec Extract an implementation spec from this Figma frame: <Figma URL>
```

The agent collects the frame, compiles it, and hands you `spec.md`. Nothing obliges you to verify anything afterwards.

## Terminal

Install once from git (there is no PyPI or npm package):

```bash
pipx install git+https://github.com/joonseong11/exact-spec
# or: uv tool install git+https://github.com/joonseong11/exact-spec
# or run without installing, prefixing each command below with:
#   uvx --from git+https://github.com/joonseong11/exact-spec
```

Then three commands. Turn the URL's `node-id=22137-49538` into `22137:49538`.

```bash
exact-spec collect --file-key <file key> --node-ids "22137:49538,22137:49564" \
  --output evidence --include-images
exact-spec compile --rest-input evidence --output bundle --feature-id my-feature
exact-spec export-design --bundle bundle --output spec.md \
  --exclude "Status Bar,Home Indicator"
```

From a source checkout, use `PYTHONPATH=src python3 -m exact_spec` in place of `exact-spec`. To pull just the copy for a catalog diff: `exact-spec export-copy --bundle bundle --output copy.json` (`--format csv` also works).

## What you get

| File | What it is |
|---|---|
| `evidence/` | Raw Figma REST responses with SHA-256 hashes, pinned to one file version, plus rendered PNGs. Proof that what was expected was collected. |
| `bundle/` | The compiled Design IR and per-property accounting. Machine-shaped; input to the exports. |
| `spec.md` | One readable document: element tree in Figma's parent/child order, exact copy on the node that shows it, geometry, color, type, effects, design tokens. Layers hidden in the design are marked "must not render". |
| `copy.json` | Every string with its node id and screen, for diffing against i18n catalogs. |

`evidence/` and `bundle/` contain local paths and short-lived asset URLs. `collect` and `compile` write a `.gitignore` containing `*` into them (an existing one is left alone), so they do not get committed by accident.

## Exit codes

| Command | `0` | `2` | `1` |
|---|---|---|---|
| `collect` | everything expected was collected at the pinned version | incomplete: a node or image failed, or a node response reported a different file version than the one pinned | bad input |
| `compile` | compiled; read `accountingViolations` in its output | | bad input |
| `export-design` | spec written | refused: accounting violations exist and `--allow-incomplete` was not given | bad input |
| `export-copy` | written | | bad input |

`compile` exits `0` even with accounting violations, so look at its printed `accountingViolations`; `export-design` is the gate that refuses.

## Reading the Fidelity summary

`spec.md` opens with a Fidelity block:

```text
- Compiled: 30 property kinds across 3 nodes; values below are exact.
- Not compiled: 3 — each is marked `⚠ Not compiled` on its node; implement it from the raw evidence.
- Preserved opaque: 1 property kinds kept verbatim in the evidence (no visual contract).
- Accounting violations: 0
```

- **Compiled** values are exact. Implement them as written.
- **Not compiled** is a value Figma returned and the compiler knows about but cannot express yet (for example a `GRADIENT_RADIAL` fill or a non-default `blendMode`). Each one appears as a `⚠ Not compiled: ...` line on its node. Read the value from the raw evidence file named under the screen heading, or tell whoever owns the design that it is open. Do not treat the spec as complete while this count is above zero.
- **Preserved opaque** properties carry no visual contract (for example `isFixed`); they are kept verbatim in the evidence, not lost.
- **Accounting violations** are properties the compiler could not classify at all. `export-design` refuses to run until there are none. `--allow-incomplete` writes the spec anyway and lists each violation in it and on its node.

Image fills that the REST path does not download are flagged the same way, because `assets` being empty does not mean the design has no images.

## Known limits

- The extract path is only as complete as the Figma data: states nobody drew, responsive intent and locale rules are not in the file. Settle them with a PRD or a person.
- Some values are listed as `Not compiled` rather than expressed (radial and other non-linear gradients, non-default blend modes, vector fills). They are visible, not solved.
- Image fills are detected but their image bytes are not fetched.
- Variable (design token) names need the Figma MCP `get_variable_defs` output; the REST Variables API is Enterprise-only.
- The MCP fallback (`compile --input`) extracts a narrower style contract and has no collection-completeness proof.
- Verify mode (below): a passing "real data in the slot" check is not proof of a real API connection; locale-dependent formats (`1` / `1 item`) can be misjudged as fixed copy; behavior is only checked as far as a human-written E2E test goes; pixel comparison is tolerance-based and secondary.

## Verify mode (experimental)

The tool also has a locked, experimental verify mode: Playwright capture of an implementation plus 12 gates that compare it to the compiled contract. It is off by default, is not part of the supported product, and may change. The Claude Code and Codex enforcement hooks that used to hold a session until verification finished were retired in 1.0: internal A/B experiments showed enforcement roughly doubled cost without catching product defects that ordinary review missed. They remain at tag `v0.7.1`. See [docs/verification.md](./docs/verification.md) for how to unlock it (needs the `verify` extra for Pillow).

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
