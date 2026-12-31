"""Nothing visible may be missing from a spec: the guard for `spec_lines`.

Walks the Figma JSON on its own, without the code that writes the spec, and
returns what it cannot find: a visible string, solid color, font, radius,
stroke width, effect, gap, padding or size that is neither stated nor behind a
`⚠`. Two exports are checked, because they fail in different ways:

- the JSON export has one `specLine` per layer, so each value is looked up on
  the very layer it belongs to;
- the Markdown document merges, repeats and folds layers, so there every value
  only has to be somewhere, after `expand` has undone the folding.

Run it over recorded files with:

    EXACT_DESIGN_SPEC_CORPUS=<folder of *.nodes.json> \\
        PYTHONPATH=src python3 -m unittest tests.test_spec_audit
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable


SIDES = ("top", "right", "bottom", "left")
# These are their outline; the spec gives size, place and colors.
OUTLINED = {"VECTOR", "BOOLEAN_OPERATION", "STAR", "REGULAR_POLYGON"}


# ---- the source ---------------------------------------------------------------


def visible_nodes(
    node: dict[str, Any], masking: bool = False
) -> Iterable[tuple[dict[str, Any], bool]]:
    """(layer, whether it only cuts a mask), without layers that are switched off.

    The inputs of a boolean shape are left out: only their outline counts.
    """

    if node.get("visible") is False:
        return
    masking = masking or bool(node.get("isMask"))
    yield node, masking
    if node.get("type") != "BOOLEAN_OPERATION":
        for child in node.get("children") or []:
            yield from visible_nodes(child, masking)


def leaves_a_mark(node: dict[str, Any]) -> bool:
    """Whether anything at all is drawn for this layer and what is in it."""

    return any(
        colors(item.get("fills"))
        or any(paint.get("type") == "IMAGE" for paint in seen(item.get("fills")))
        or stroke_widths(item)
        or seen(item.get("effects"))
        or item.get("characters")
        for item, _ in visible_nodes(node)
    )


def num(value: Any) -> str:
    # The evidence has float32 noise; the bundle keeps four decimals.
    text = f"{round(float(value or 0), 4):.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def alpha(color: dict[str, Any], opacity: float) -> float:
    return color.get("a", 1.0) * opacity


def color_text(color: dict[str, Any], opacity: float = 1.0) -> str:
    """The spelling a spec uses."""

    red, green, blue = (int(color.get(key, 0) * 255 + 0.5) for key in "rgb")
    shown = alpha(color, opacity)
    if int(shown * 255 + 0.5) >= 255:
        return f"#{red:02X}{green:02X}{blue:02X}"
    return f"rgba({red}, {green}, {blue}, {f'{shown:.4f}'.rstrip('0').rstrip('.')})"


def seen(items: Any) -> list[dict[str, Any]]:
    return [item for item in items or [] if item.get("visible") is not False]


def colors(paints: Any) -> list[str]:
    """Every color of the paints that can be seen, gradient stops included."""

    found = []
    for paint in seen(paints):
        opacity = paint.get("opacity", 1.0)
        holders = [paint] if paint.get("type") == "SOLID" else paint.get("gradientStops") or []
        if any(alpha(item["color"], opacity) > 0 for item in holders):
            found.extend(color_text(item["color"], opacity) for item in holders)
    return found


def stroke_widths(node: dict[str, Any]) -> list[float] | None:
    if not colors(node.get("strokes")):
        return None
    uniform = node.get("strokeWeight", 0)
    each = node.get("individualStrokeWeights") or {}
    widths = [each.get(side, uniform) for side in SIDES]
    return widths if any(widths) else None


def in_flow(node: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        child
        for child in seen(node.get("children"))
        if child.get("layoutPositioning") != "ABSOLUTE" and not child.get("isMask")
    ]


# ---- the spec -----------------------------------------------------------------


def sides(text: str) -> list[str]:
    """`4 8` as the four values it stands for, variable names dropped."""

    values = re.sub(r" ?\([^)]*\)", "", text).split()
    if len(values) == 2:
        values *= 2
    return values * 4 if len(values) == 1 else values


def phrase(line: str, word: str) -> str | None:
    """What follows `word` up to the next phrase of a line."""

    found = re.search(rf"(?:: |; ){re.escape(word)} ([^;]*)", line)
    return found[1].strip() if found else None


def strings(text: str) -> set[str]:
    """Every JSON string in a piece of the spec, decoded."""

    return {json.loads(item) for item in re.findall(r'"(?:[^"\\]|\\.)*"', text)}


def _utf16(text: str, start: int, end: int) -> str:
    data = text.encode("utf-16-le")
    return data[start * 2 : end * 2].decode("utf-16-le", "replace")


# ---- the audit ----------------------------------------------------------------


def audit(document: dict[str, Any], spec_json: dict[str, Any], spec_text: str) -> list[str]:
    """What the two exports of one screen lose, as one sentence each."""

    elements = {item["nodeId"]: item for item in spec_json["screens"][0]["elements"]}
    parents: dict[str, dict[str, Any]] = {}
    lost: list[str] = []
    expanded = "\n".join(expand(body(spec_text)))
    shown = strings(expanded)

    def home(node_id: str) -> tuple[str, bool]:
        """The line that covers a layer, and whether it is the layer's own."""

        own = True
        while "specLine" not in elements[node_id] and node_id in parents:
            node_id, own = parents[node_id]["id"], False
        item = elements[node_id]
        return "\n".join([item.get("specLine", ""), *item.get("specNotes", [])]), own

    for node, masking in visible_nodes(document):
        for child in node.get("children") or []:
            parents[child["id"]] = node
        line, own = home(node["id"])
        name = f"{node['id']} {node.get('name')!r}"

        def need(what: str, found: bool) -> None:
            if not found:
                lost.append(f"{name}: {what} is not in: {line}")

        def anywhere(what: str, text: str) -> None:
            if text not in expanded:
                lost.append(f"{name}: {what} is not in the document")

        if not own and "graphic" not in line.split(" ", 1)[0]:
            lost.append(f"{name}: no line, and no graphic around it")
            continue
        painted = node.get("absoluteRenderBounds", "") is not None and not masking
        for text in colors(node.get("fills")) if painted else ():
            if own or node.get("type") in OUTLINED:
                need(f"fill {text}", text in line)
                anywhere(f"fill {text}", text)
        widths = stroke_widths(node) if painted else None
        if widths:
            for text in colors(node.get("strokes")):
                need(f"stroke {text}", text in line)
                anywhere(f"stroke {text}", text)
            need(f"stroke width {widths}", _has_widths(line, widths))
        if not own:
            # Everything else is inside the exported file.
            continue

        box = node.get("absoluteBoundingBox")
        if box:
            size = f"{num(box['width'])}×{num(box['height'])}"
            need(f"size {size}", size in line)
            if leaves_a_mark(node):
                anywhere(f"size {size}", size)
        for paint in seen(node.get("fills")):
            if paint.get("type") == "IMAGE":
                need(f"image {paint.get('imageRef')}", str(paint.get("imageRef")) in line)
                anywhere(f"image {paint.get('imageRef')}", str(paint.get("imageRef")))
        if node.get("opacity", 1) != 1:
            text = f"opacity {node['opacity']:.4f}".rstrip("0").rstrip(".")
            need(text, text in line)
            if leaves_a_mark(node):
                anywhere(text, text)
        for effect in seen(node.get("effects")):
            numbers = [f"blur {num(effect.get('radius'))}"]
            if "color" in effect:
                if not alpha(effect["color"], 1.0):
                    continue
                text = color_text(effect["color"])
                offset = effect.get("offset") or {}
                numbers = [
                    num(offset.get("x")), num(offset.get("y")), num(effect.get("radius")), text,
                ]
                if effect.get("spread"):
                    numbers.insert(3, num(effect["spread"]))
            need(f"effect {numbers}", " ".join(numbers) in line or "⚠" in line)
            anywhere(f"effect {numbers}", " ".join(numbers))
        if node.get("type") == "TEXT":
            _audit_text(node, line, need, anywhere, shown)
            continue
        if line.startswith("graphic"):
            continue
        _audit_box(node, line, need, anywhere, painted)
    return lost


def _has_widths(line: str, widths: list[float]) -> bool:
    found = re.search(r"border(?:-(\w+))? ([\d. ]+?)(?: \([^)]*\))? (?:solid|dashed)", line)
    if found:
        values = (
            [found[2] if side == found[1] else "0" for side in SIDES]
            if found[1]
            else sides(found[2])
        )
        return values == [num(value) for value in widths]
    return bool(re.search(rf"(^|[ (]){re.escape(num(max(widths)))}($|[ ;\n])", line))


def _audit_box(node: Any, line: str, need: Any, anywhere: Any, painted: bool) -> None:
    flow = in_flow(node)
    mode = node.get("layoutMode")
    if mode in ("HORIZONTAL", "VERTICAL") and flow:
        need(f"direction {mode}", re.search(r"[:;] (row|column)\b", line) is not None)
        gap = node.get("itemSpacing", 0)
        if node.get("primaryAxisAlignItems") == "SPACE_BETWEEN":
            need("no gap next to space-between", phrase(line, "gap") is None)
        elif gap and len(flow) > 1:
            need(f"gap {num(gap)}", (phrase(line, "gap") or "").split(" ")[0] == num(gap))
            anywhere(f"gap {num(gap)}", f"gap {num(gap)}")
        padding = [num(node.get(f"padding{side.title()}")) for side in SIDES]
        if any(value != "0" for value in padding):
            need(f"padding {padding}", sides(phrase(line, "padding") or "") == padding)
    radii = node.get("rectangleCornerRadii") or [node.get("cornerRadius", 0)] * 4
    shows_corners = painted and (
        colors(node.get("fills")) or stroke_widths(node) or node.get("clipsContent")
    )
    if any(radii) and shows_corners and node.get("type") != "ELLIPSE":
        expected = [num(value) for value in radii]
        need(f"radius {expected}", sides(phrase(line, "radius") or "") == expected)


def _only_its_lines(node: Any) -> bool:
    """Whether nothing but equal lines of text makes the box as high as it is."""

    style = node.get("style") or {}
    return (
        style.get("textAutoResize") in ("HEIGHT", "WIDTH_AND_HEIGHT")
        and node.get("layoutSizingVertical", "HUG") == "HUG"
        and ("size" in node or not node.get("rotation"))
        and not any(
            {"lineHeightPx", "fontSize", "paragraphSpacing", "listSpacing"} & set(entry)
            for entry in (node.get("styleOverrideTable") or {}).values()
        )
        and not any(
            style.get(key, node.get(key)) not in (None, 0, "NONE")
            for key in (
                "paragraphSpacing", "listSpacing", "leadingTrim", "maxLines", "minHeight",
                "maxHeight",
            )
        )
    )


def _audit_line_height(node: Any, line: str, need: Any, anywhere: Any) -> None:
    """A line height with a fraction: what is printed first has to explain the box.

    It is Figma's own or a whole number next to it, and it fills the box with a
    number of lines the text can have.
    """

    own = node["style"]["lineHeightPx"]
    height = (node.get("size") or {}).get("y", node["absoluteBoundingBox"]["height"])
    start = line.find('"')
    after = line[start + json.JSONDecoder().raw_decode(line[start:])[1] :] if start >= 0 else ""
    printed = re.search(r" [\d.]+/(?:normal \()?([\d.]+)(?: \(Figma [^)]*\))?", after)
    each = float(printed[1]) if printed else 0.0
    rows = round(height / each) if each else 0
    typed = len(re.split("[\n\u2028\u2029]", node["characters"]))
    wraps = node["style"]["textAutoResize"] == "HEIGHT" or node.get("maxWidth")
    need(
        f"a line height near {num(own)} that fills {num(height)}",
        abs(each - own) <= 0.51
        and abs(rows * each - height) < 0.02
        and (rows >= typed if wraps else rows == typed),
    )
    if printed:
        anywhere(f"line height {printed[0]}", printed[0])


def _audit_text(node: Any, line: str, need: Any, anywhere: Any, shown: set[str]) -> None:
    characters = node.get("characters", "")
    need(f"text {characters!r}", characters in strings(line))
    if characters and characters not in shown:
        need(f"text {characters!r} in the document", False)
    if not characters:
        return
    if (
        abs(((node.get("style") or {}).get("lineHeightPx") or 0) % 1 - 0.5) < 0.495
        and _only_its_lines(node)
    ):
        _audit_line_height(node, line, need, anywhere)
    ranges = [(characters, {**(node.get("style") or {}), "fills": None})]
    overrides = node.get("characterStyleOverrides") or []
    table = node.get("styleOverrideTable") or {}
    for index, style_id in enumerate(overrides):
        if style_id and (index == 0 or overrides[index - 1] != style_id):
            end = index
            while end < len(overrides) and overrides[end] == style_id:
                end += 1
            ranges.append((_utf16(characters, index, end), table.get(str(style_id)) or {}))
    for part, style in ranges:
        for key in ("fontFamily", "fontWeight", "fontSize"):
            if style.get(key) is not None:
                value = style[key]
                text = value if isinstance(value, str) else num(value)
                found = re.search(rf"(?<!\d){re.escape(text)}(?!\d)", line)
                need(f"{key} {text} of {part!r}", found is not None)
                anywhere(f"{key} {text}", text)
        if style.get("letterSpacing"):
            text = f"tracking {style['letterSpacing']:.4f}".rstrip("0").rstrip(".")
            need(f"{text} of {part!r}", text in line)
        if style.get("lineHeightPx"):
            text = num(style["lineHeightPx"])
            found = re.search(rf"[/( ]{re.escape(text)}\b", line)
            need(f"line height {text} of {part!r}", found is not None)
        for text in colors(style.get("fills")):
            need(f"color {text} of {part!r}", text in line)
            anywhere(f"color {text}", text)


# ---- undoing the short form -----------------------------------------------------


def body(spec_text: str) -> list[str]:
    """The lines under `## Layers`."""

    lines = spec_text.split("\n")
    start = next(i for i, line in enumerate(lines) if re.match(r"##+ Layers$", line))
    rest = lines[start + 1 :]
    end = next((i for i, line in enumerate(rest) if line.startswith("#")), len(rest))
    return [line for line in rest[:end] if line.strip()]


_PLACE = re.compile(r"at \((-?[\d.]+), (-?[\d.]+)\)")
_REPEAT = re.compile(r"( *)- same as above (at [^;]*?\))(?:; texts: (.*?))?(?:; ids: (.*))?$")


def expand(lines: list[str]) -> list[str]:
    """The long form, from the printed short form alone.

    Replaces every `same as above` with a moved copy of the layer before it,
    which is what the legend of the document tells its reader to do.
    """

    result: list[str] = []
    for line in lines:
        repeat = _REPEAT.match(line)
        if repeat is None:
            result.append(line)
            continue
        pad, places, texts, ids = repeat.groups()
        start = max(
            index for index, item in enumerate(result)
            if item.startswith(f"{pad}- ")
        )
        block = result[start:]
        for x, y in re.findall(r"\((-?[\d.]+), (-?[\d.]+)\)", places):
            result.extend(_moved(block, float(x), float(y), texts, ids))
    return result


def _moved(
    block: list[str], x: float, y: float, texts: str | None, ids: str | None
) -> list[str]:
    first = _PLACE.search(block[0])
    assert first is not None
    shift = x - float(first[1]), y - float(first[2])
    labels = iter(re.findall(r'"(?:[^"\\]|\\.)*"', texts)) if texts else None
    codes = iter(re.findall(r"`([^`]+)`", ids)) if ids else None
    moved = []
    for line in block:
        if labels and line.lstrip().startswith("- text "):
            line = re.sub(r'"(?:[^"\\]|\\.)*"', lambda _: next(labels), line, count=1)
        if codes:
            line = re.sub(r"`[^`]+`", lambda _: f"`{next(codes)}`", line)
        moved.append(
            _PLACE.sub(
                lambda at: f"at ({num(float(at[1]) + shift[0])}, {num(float(at[2]) + shift[1])})",
                line,
            )
        )
    return moved
