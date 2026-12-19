---
name: exact-spec
description: Extract an exact implementation spec from a Figma design. Collects Figma REST evidence pinned to one file version, compiles it into a Design IR with per-property accounting, and exports spec.md (structure, exact copy, geometry, colors, type, effects) and copy.json, listing every value it could not compile instead of dropping it. Use when a Figma frame or screen must be implemented without paraphrasing the design, when you need the exact copy of a frame to compare with i18n catalogs, or when a Figma-to-code result looks incomplete.
---

# Exact Spec for Figma

Turn a Figma frame into a spec that can be implemented without guessing. The harness pins one file version, accounts for every property Figma returned, and exports `spec.md` and `copy.json`. A property it cannot turn into a value is listed in the spec as `Not compiled`, never dropped. The deliverable is the spec: hand it over and stop. Keep raw Figma responses and generated evidence out of source control.

## Find the launcher

The launcher is `scripts/run_harness.py` in the directory that holds this `SKILL.md`. You know the path you read this file from, so assign that launcher's path to `HARNESS`; do not assume the target repository contains the tool's source. If you do not know the path, this finds the installed copy. It works in Claude Code and Codex, whether or not `CLAUDE_PLUGIN_ROOT` is set:

```bash
for ROOT in "${CLAUDE_PLUGIN_ROOT}" "${CODEX_HOME:-$HOME/.codex}" "$HOME/.claude/plugins" "$PWD"; do
  HARNESS="$(find "$ROOT" -path '*/skills/exact-spec/scripts/run_harness.py' 2>/dev/null | sort -V | tail -n 1)"
  if [ -n "$HARNESS" ]; then break; fi
done
echo "$HARNESS"
python3 "$HARNESS" --help
```

The extract commands (`collect`, `compile`, `export-design`, `export-copy`) need only Python 3.9+ and the standard library; nothing is installed. The examples below use the variables `HARNESS` and `OUT`. If your shell does not keep variables between calls, repeat the assignments at the start of each call or write the paths out. Always start a command with `python3 "$HARNESS"`; never put a whole command in a variable and expand it (zsh does not split it into words).

## Input to confirm with the user

Only one thing needs a human decision: the **Figma URL(s)** of the frames to implement. The file key is the part of the URL after `/design/`, and node ids are written with a colon (`node-id=12-34` becomes `12:34`). Everything else has a default. Collect each frame the implementation needs; do not collect a whole page when one frame is asked for.

## Workflow

1. **Collect evidence.** Needs a Figma personal access token with the scope `file_content:read`, and preferably `file_metadata:read`, in `~/.figma-token` (the bare token, or a `FIGMA_TOKEN=` line, `export` allowed) or in the `FIGMA_TOKEN` environment variable. Never print the token or store it in any artifact.

```bash
OUT="figma-spec"
FILE_KEY="AbC123"
NODE_IDS="12:34,12:56"
python3 "$HARNESS" collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output "$OUT/evidence" --include-images
```

Exit `0` proves `expected == collected` (nodes and images) at one pinned file version. Exit `2` means the collection is incomplete, or Figma answered with a different version than the one pinned. Unless the limit below was reached, run the same command again: it keeps what was accepted and fetches the rest. If it still fails, stop and report the `failures` listed in `rest/collection-manifest.json`. `collect` writes a `.gitignore` containing `*` into its output directory; if it warns that the output is not ignored, keep the directory out of source control yourself.

Figma limits these requests, and a file on the free plan gets only a few per month. A run uses one limited request for all frames together, one more with `--include-images`, and one more if the token lacks `file_metadata:read`. So put every node id in one command, never one command per frame, and do not collect again "to be sure".

If `collect` prints `Figma's API limit was reached`, stop. Do not retry, loop, sleep, raise `--max-wait` or split the request: each attempt is refused until the time in the message. Tell the user how long Figma asks to wait, that what was collected is kept, and that the same command then asks only for what is missing. If every frame arrived and only rendered images are missing, continue: the spec does not need them. If some frames arrived, offer to continue with those.

2. **Compile.**

```bash
python3 "$HARNESS" compile --rest-input "$OUT/evidence" --output "$OUT/bundle" --feature-id my-feature
```

Read the printed counts and stderr. `compile` succeeds even when a screen is missing, and names it on stderr. `accountingViolations` must be `0`: a violation means Figma returned a property the compiler cannot classify. Do not ignore either one; stop and report it, or export with `--allow-incomplete` (next step) and say so in the report.

3. **Export the spec.**

```bash
python3 "$HARNESS" export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --exclude "Status Bar,Home Indicator"
```

It exits `2` and writes nothing when a requested screen was never collected, when the bundle has no screens, or when a screen has accounting violations. Only when the user accepts the gap, export anyway; the spec then lists what is missing:

```bash
python3 "$HARNESS" export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --allow-incomplete
```

To export some of the screens, name them. The spec and stderr say how many screens are covered and which of the others have problems:

```bash
python3 "$HARNESS" export-design --bundle "$OUT/bundle" --output "$OUT/home.md" --screens "12:34"
```

Read the lines above the **Fidelity** block first: they name missing screens. Then read the block itself:

- `Compiled` values are exact and can be implemented as written.
- `Not compiled` entries (a gradient type, a blend mode, a vector outline, a mask or another known value the compiler cannot express) appear as a warning line on the node they belong to. Look them up in the evidence JSON and implement them by hand, or tell the user they are open. Never treat the spec as complete while this count is nonzero.
- `Preserved opaque` properties stay in the evidence. One that can change the result is listed on its node under "also set in Figma" unless it has its default value; implement those too.
- `Accounting violations` must be `0` unless `--allow-incomplete` was passed.
- `Unresolved variables` have an exact value but no known token name. Use the value, and report the variable id if the project uses tokens.
- `Unreadable text nodes` are missing their copy. Ask for it.

Text in the spec is a JSON string: `\n` is a line break, and spaces inside the quotes belong to the text.

4. **Optional: copy export** for a locale copy audit. Collect the locale frames (`--include-images` is not needed), compile, then:

```bash
python3 "$HARNESS" export-copy --bundle "$OUT/bundle" --output "$OUT/copy.json"
```

For CSV instead:

```bash
python3 "$HARNESS" export-copy --bundle "$OUT/bundle" --output "$OUT/copy.csv" --format csv
```

Each entry is the exact string, spaces and line breaks included. Entries with `visible: false` sit on hidden layers; leave them out of the comparison unless the user wants them. Like `export-design`, it exits `2` when a requested screen is missing, and accepts `--allow-incomplete`. Diff the result against the message catalogs the user names and report matched, missing, and mismatched entries per locale.

## Ask back when the request is defective

Check the request against the evidence once the spec exists. Stop and ask targeted questions only when the request itself is defective: **unconsidered** (states or locales in the design but not in the request), **insufficient** (no safe default), **wrong** (names a frame that does not exist), or **contradictory**. Batch the questions into one round with a proposed default for each. Anything with a sensible default is not a question.

## Fallback: saved MCP evidence

When REST access is unavailable, build a raw-evidence directory containing one root inventory `*.get-design-context.raw.json` plus a detailed context and matching `*.metadata.raw.json` per frame (complete `CallToolResult` objects including `isError`, `content`, `_meta`, image data, node ids) and compile with `--input` and that directory instead of `--rest-input`. The MCP path extracts a narrower style contract, has trimmed rather than verbatim copy, and has no collection-completeness proof. With `--rest-input` alone, MCP files in the same directory are not read.

## Integrity rules

- Never summarize Figma evidence into prose and discard the raw response. Pass the spec, the evidence directory, hashes and node ids between agents.
- Never silently omit a screen, state, asset or unsupported property. A `Not compiled` line is a visible gap; keep it visible in your own report.
- Do not commit raw REST responses, compiled bundles, screenshots, local paths or short-lived asset URLs.
- The token file must never be read into logs, artifacts or chat output. From a shared `.env` the collector uses only the Figma entry, and it refuses a file that has other assignments and no Figma entry. Do not work around that refusal.

## Experimental: verify mode

The harness also has a locked, experimental verify mode (Playwright capture plus gates that judge an implementation against the compiled contract). It is off by default, is not part of this workflow, and must not be unlocked unless the user explicitly asks to check an implementation against the design. If they do, first read `docs/verification.md` in the plugin's root, three levels above the launcher's `scripts` directory; `python3 "$HARNESS" mode --set verify` unlocks it for the directory.

## Completion report

Report the collection proof (expected, collected, pinned version), compiled screen counts, missing or left-out screens, the Fidelity counts (including every `Not compiled` entry by node), the commands actually run, and the path of `spec.md`. State plainly that the implementation was not verified.
