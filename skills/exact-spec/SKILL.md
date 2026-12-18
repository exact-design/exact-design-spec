---
name: exact-spec
description: Extract an exact implementation spec from a Figma design. Collects Figma REST evidence pinned to one file version, compiles it into a Design IR with per-property accounting, and exports spec.md (structure, exact copy, geometry, colors, type, effects) and copy.json, listing every value it could not compile instead of dropping it. Use when a Figma frame or screen must be implemented without paraphrasing the design, when you need the exact copy of a frame to compare with i18n catalogs, or when a Figma-to-code result looks incomplete.
---

# Exact Spec for Figma

Turn a Figma frame into a spec that can be implemented without guessing. The harness pins one file version, accounts for every property Figma returned, and exports `spec.md` and `copy.json`. A property it cannot turn into a value is listed in the spec as `Not compiled`, never dropped. The deliverable is the spec: hand it over and stop. Keep raw Figma responses and generated evidence out of source control.

## Resolve the installed runtime

Resolve the plugin root before anything else; do not assume the target repository contains the harness source. Claude Code injects `CLAUDE_PLUGIN_ROOT`, so prefer it and fall back to the directory two levels above this `SKILL.md`:

```bash
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT:-<absolute path to the directory containing this skills/ directory>}"
HARNESS="${PLUGIN_ROOT}/skills/exact-spec/scripts/run_harness.py"
```

Run `python3 "$HARNESS" --help` before the first operation. The extract commands (`collect`, `compile`, `export-design`, `export-copy`) need only Python 3.9+ and the standard library; nothing is installed. Always invoke the launcher as `python3 "$HARNESS" <command>`; never put the command in a shell variable and expand it unquoted (zsh does not word-split).

## Input to confirm with the user

Only one thing needs a human decision: the **Figma URL(s)** of the frames to implement. Convert URL node ids to API form (`node-id=22143-63319` becomes `22143:63319`). Everything else has a default. Collect each frame the implementation needs; do not collect a whole page when one frame is asked for.

## Workflow

1. **Collect evidence.** Needs a Figma personal access token in `~/.figma-token` (bare token, or a `FIGMA_TOKEN=` line; `export` prefix allowed) or the `FIGMA_TOKEN` environment variable. Scope `file_content:read` is enough. Never print or store the token in any artifact.

```bash
python3 "$HARNESS" collect \
  --file-key <file-key-from-url> \
  --node-ids "<id1>,<id2>,..." \
  --output <artifact-dir>/evidence \
  --include-images
```

Exit `0` proves `expected == collected` (nodes and images) at one pinned file version. Exit `2` means the collection is incomplete, or Figma answered with a different version than the one pinned; stop and resolve before compiling. `collect` writes a `.gitignore` containing `*` into its output directory so the evidence cannot be committed by accident.

2. **Compile.**

```bash
python3 "$HARNESS" compile \
  --rest-input <artifact-dir>/evidence \
  --output <artifact-dir>/bundle \
  --feature-id <stable-feature-id>
```

Read the printed counts. `accountingViolations` must be `0`: a violation means Figma returned a property the compiler cannot classify. Do not proceed past a nonzero count by ignoring it; either stop and report it, or export with `--allow-incomplete` (next step) and say so in the report.

3. **Export the spec.**

```bash
python3 "$HARNESS" export-design \
  --bundle <artifact-dir>/bundle \
  --output <artifact-dir>/spec.md \
  --exclude "Status Bar,Home Indicator"
```

`export-design` exits non-zero and writes nothing when accounting violations exist; `--allow-incomplete` writes the spec anyway and lists the violations in it. Read the **Fidelity** block at the top of `spec.md`:

- `Compiled` values are exact and can be implemented as written.
- `Not compiled` entries (a gradient type, blend mode, or other known value the compiler cannot express) appear as a warning line on the node they belong to. Look them up in the evidence JSON and implement them by hand, or tell the user they are open. Never treat the spec as complete while this count is nonzero.
- `Preserved opaque` values are properties Figma returns that carry no visual contract (for example `isFixed`); they are recorded, not lost.
- `Accounting violations` must be `0` unless `--allow-incomplete` was passed.

4. **Optional: copy export** for a locale copy audit. Collect the locale frames (omit `--include-images`), compile, then:

```bash
python3 "$HARNESS" export-copy --bundle <artifact-dir>/bundle --output <artifact-dir>/copy.json [--format csv]
```

Diff it against the message catalogs the user names and report matched, missing, and mismatched entries per locale.

## Ask back when the request is defective

Check the request against the evidence once the spec exists. Stop and ask targeted questions only when the request itself is defective: **unconsidered** (states or locales in the design but not in the request), **insufficient** (no safe default), **wrong** (names a frame that does not exist), or **contradictory**. Batch the questions into one round with a proposed default for each. Anything with a sensible default is not a question.

## Fallback: saved MCP evidence

When REST access is unavailable, build a raw-evidence directory containing one root inventory `*.get-design-context.raw.json` plus a detailed context and matching `*.metadata.raw.json` per frame (complete `CallToolResult` objects including `isError`, `content`, `_meta`, image data, node ids) and compile with `--input <raw-evidence-dir>` instead of `--rest-input`. The MCP path extracts a narrower style contract and has no collection-completeness proof.

## Integrity rules

- Never summarize Figma evidence into prose and discard the raw response. Pass the spec, the evidence directory, hashes and node ids between agents.
- Never silently omit a screen, state, asset or unsupported property. A `Not compiled` line is a visible gap; keep it visible in your own report.
- Do not commit raw REST responses, compiled bundles, screenshots, local paths or short-lived asset URLs.
- The token file must never be read into logs, artifacts or chat output; the collector refuses non-Figma key names. Do not work around that refusal.

## Experimental: verify mode

The harness also has a locked, experimental verify mode (Playwright capture plus gates that judge an implementation against the compiled contract). It is off by default, is not part of this workflow, and must not be unlocked unless the user explicitly asks to check an implementation against the design. If they do, read `${PLUGIN_ROOT}/docs/verification.md` first; `python3 "$HARNESS" mode --set verify` unlocks it for the directory.

## Completion report

Report the collection proof (expected, collected, pinned version), compiled screen counts, the Fidelity counts (including every `Not compiled` entry by node), the commands actually run, and the path of `spec.md`. State plainly that the implementation was not verified.
