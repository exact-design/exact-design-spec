---
name: exact-design-spec
description: Extract an exact implementation spec from a Figma design. Collects Figma REST evidence pinned to one file version, compiles it, and exports spec.md (one line per layer with exact copy, position, size, layout, colors, type, effects) and copy.json, marking every value it cannot express instead of dropping it. Use when a Figma frame or screen must be implemented without paraphrasing the design, when you need the exact copy of a frame to compare with i18n catalogs, or when a Figma-to-code result looks incomplete.
---

# Exact Design Spec

Turn a Figma frame into a spec that can be implemented without guessing. The harness pins one file version and exports `spec.md`, one line per layer, and `copy.json`. A value it cannot express is marked `⚠` in the spec, never dropped. The deliverable is the spec: hand it over and stop. Keep raw Figma responses and generated evidence out of source control.

## Find the launcher

The launcher is `scripts/run_harness.py` in the directory that holds this `SKILL.md`. Do not look for it in the target repository.

```bash
SKILL_DIR="${CLAUDE_SKILL_DIR}"
HARNESS="$SKILL_DIR/scripts/run_harness.py"
if [ ! -f "$HARNESS" ]; then HARNESS=""; fi
for SKIP in '*/marketplaces/*' ''; do
  for ROOT in "${CLAUDE_PLUGIN_ROOT}" "${CODEX_HOME:-$HOME/.codex}" "$HOME/.claude/plugins"; do
    if [ -z "$HARNESS" ]; then
      HARNESS="$(find "$ROOT" -path '*/skills/exact-design-spec/scripts/run_harness.py' ! -path "$SKIP" 2>/dev/null | sort -V | tail -n 1)"
    fi
  done
done
echo "$HARNESS"
python3 "$HARNESS" --help
```

Claude Code fills in the first line. If you see a variable name there instead of a path, replace it with the directory you read this file from. Only if you do not know that directory, leave it: the loop then finds the newest installed copy, and takes one under `marketplaces/`, which may be another version, only when there is no other.

## Workflow

1. **Collect evidence.** Needs a Figma personal access token with the scope `file_content:read`, and preferably `file_metadata:read`, in `~/.figma-token` (the bare token, or a `FIGMA_TOKEN=` line, `export` allowed) or in the `FIGMA_TOKEN` environment variable. Never print the token or store it in any artifact.

```bash
FILE_KEY="AbC123"
OUT="figma-spec/$FILE_KEY"
NODE_IDS="12:34,12:56"
python3 "$HARNESS" collect --file-key "$FILE_KEY" --node-ids "$NODE_IDS" --output "$OUT/evidence" --include-images
```

Use one `OUT` directory per Figma file. It keeps the frames collected earlier at the same version, so coming back for one of them does not ask for it again. Run the next step only after this one succeeded, or after you decided to go on with what arrived: the later commands read whatever is in the directory, also what an earlier run left there.

Exit `0` proves `expected == collected` (nodes and images) at one pinned file version. Exit `2` means the collection is incomplete, or Figma answered with a different version than the one pinned. Unless the limit below was reached, run the same command again: it keeps the frames and images it already has and fetches the rest, also after an interrupted run. If only rendered images are missing (`"complete": true`, `"imagesComplete": false`), continue: the spec does not need them. If frames still fail, stop and report the `failures` listed in `rest/collection-manifest.json`. `collect` writes a `.gitignore` containing `*` into its output directory; if it warns that the output is not ignored, keep the directory out of source control yourself.

Figma limits these requests, and a file on the free plan gets only a few per month. A run uses one limited request for all frames together (a few when the list is hundreds of ids long), one more with `--include-images`, and one more if the token lacks `file_metadata:read`. So put every node id in one command, never one command per frame, and do not collect again "to be sure".

If `collect` prints `Figma's API limit was reached`, stop. Do not retry, loop, sleep, raise `--max-wait` or split the request: each attempt is refused until the time in the message. Tell the user how long Figma asks to wait, that what was collected is kept, and that the same command then asks only for what is missing. If some frames arrived, offer to continue with those.

If it says the next wait would take the run past 5 minutes of waiting in total, it has already retried for you. Do not loop on it either: tell the user, and run the same command once more later. It continues where it stopped.

2. **Compile.**

```bash
python3 "$HARNESS" compile --rest-input "$OUT/evidence" --output "$OUT/bundle" --feature-id my-feature
```

Read stderr. `compile` succeeds even when a screen is missing, and names it there. Do not ignore that: stop and report it, or export with `--allow-incomplete` (next step) and say so in the report. `accountingViolations` above `0` means Figma returned properties this version does not know; the spec marks them.

3. **Export the spec.**

```bash
python3 "$HARNESS" export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --exclude "Status Bar,Home Indicator"
```

It exits `2` and writes nothing when a requested screen was never collected or the bundle has no screens. Only when the user accepts the gap, export anyway; the spec then names what is missing:

```bash
python3 "$HARNESS" export-design --bundle "$OUT/bundle" --output "$OUT/spec.md" --allow-incomplete
```

To export some of the screens, name them. The spec and stderr say how many screens are covered and which of the others have problems:

```bash
python3 "$HARNESS" export-design --bundle "$OUT/bundle" --output "$OUT/home.md" --screens "12:34"
```

Read the whole spec, starting with the explanation of its words and `Before you start`. Every value on a layer line is Figma's own and can be implemented as written. What needs more than that:

- `16/22 (Figma 22.4)`: set the line height in front, in px. Figma drew each line with it; the value in parentheses is Figma's own, and `normal` there is the font's own line height. Tell the user if the project has a type token with the fraction, because it moves everything below by the difference on every line.
- A `graphic` line is an icon, logo or illustration. The line has its place, size and colors, but not its shape. Get the file (below). Never draw it yourself from the name or the colors.
- `image fill` has an `imageRef` but no picture. Ask for the image, or get the node id on that line as a PNG (below). With the original image, cut it to the `outline` if the line has one, and add the opacity, radius and effects of the line. A PNG of the layer already has its opacity, radius and shadows: `opacity 0.2, which an export of this layer already has` must not be applied to it a second time. It is already cut, too, and covers the `drawn` area if the line has one, not the box.
- `takes no room` on a border: in CSS, draw the border as a box-shadow, or take its width off the padding where there is enough. Otherwise everything inside moves.
- `⚠ not expressed` is a value Figma sent that has no CSS equivalent, such as a mask. Implement it by hand from the raw value on the line, or tell the user it is open.
- `⚠ Unknown to this version` is a property newer than this tool, with its raw JSON. Check whether it changes the picture, and report it.
- `⚠ Text that could not be read` is missing copy. Ask for it.
- `hidden, not drawn` layers must not be built.
- The `Variables` table lists design tokens whose names are unknown. The values are exact. If the project has tokens, match them by value and say that you did.

Text is a JSON string: `\n` is a line break, and spaces inside the quotes belong to the text. If you need to point at a layer in Figma, add `--node-ids` to the export.

4. **Get the graphics.** `Before you start` lists the node ids. Use an icon the project already has only if it is the same drawing. Otherwise name all the ids in one command, because Figma limits these requests too:

```bash
python3 "$HARNESS" collect-graphics --bundle "$OUT/bundle" --node-ids "5:01,I12:40;3:4" --output "$OUT/graphics"
```

It downloads them as SVG, asking for the file version the bundle was compiled from, and prints the file name for each id. For a layer with an `image fill`, use `--format png` (twice the size unless `--scale` says otherwise); a PNG also shows whatever lies inside that layer, so if it has children, ask the user for the original image. The files already have the colors, opacity, effects and rotation from the line, so do not apply those again. Exit `2` names what failed under `failures`. If Figma refuses, or the user prefers to do it, ask them to select those layers in Figma and use Export, SVG.

5. **Optional: copy export** for a locale copy audit. Collect the locale frames (`--include-images` is not needed), compile, then:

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
- Never silently omit a screen, state, asset or unsupported property. A line with `⚠` is a visible gap; keep it visible in your own report.
- Do not commit raw REST responses, compiled bundles, screenshots, local paths or short-lived asset URLs.
- The token file must never be read into logs, artifacts or chat output. From a shared `.env` the collector uses only the Figma entry, and it refuses a file that has other assignments and no Figma entry. Do not work around that refusal.

## Experimental: verify mode

The harness also has a locked, experimental verify mode (Playwright capture plus gates that judge an implementation against the compiled contract). It is off by default, is not part of this workflow, and must not be unlocked unless the user explicitly asks to check an implementation against the design. If they do, first read `docs/verification.md` in the plugin's root, three levels above the launcher's `scripts` directory; `python3 "$HARNESS" mode --set verify` unlocks it for the directory.

## Completion report

Report the collection proof (expected, collected, pinned version), compiled screen counts, missing or left-out screens, every `⚠` line of the spec with its node id and what you did about it, the graphics and images that still have to be exported, the commands actually run, and the path of `spec.md`. State plainly that the implementation was not verified.
