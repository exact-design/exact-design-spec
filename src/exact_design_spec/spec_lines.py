"""One line per layer: the body of spec.md.

Reads the Figma properties the compiler kept on each element (`figma`) and
writes what changes the picture, once, in the fewest words. Three rules hold
everywhere:

- a value Figma returned that is at its default, or that cannot be seen, is
  left out;
- a value that cannot be said in CSS or in plain words is said to be missing,
  with Figma's own value behind a `⚠`;
- a property nobody here knows is shown raw, behind a `⚠` as well.

Nothing in this module feeds a gate. The gated contract is `style`, compiled
in `compiler`; where the two differ (the gap of a space-between row, the
gradient of a rotated layer) the line is right and the contract is not.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable

from .css_values import (
    collapse,
    color_alpha,
    css_color,
    css_gradient,
    css_shadow,
    fine,
    fmt,
    gradient_in_words,
    paint_opacity,
)
from .figma_values import number
from .spec_properties import (
    FONT_STYLE_WORDS,
    NEUTRAL_BLEND_MODES,
    NON_VISUAL_STYLE_KEYS,
    VISUAL_STYLE_KEYS,
    visible_paints,
)
from .spec_tree import (
    CORNERS,
    OUTLINED,
    Bindings,
    Node,
    bound_value,
    build_tree,
    corner_radii,
    is_picture,
    scalar,
    variable_kind,
)


# ---- words ------------------------------------------------------------------

_KINDS = {
    "BOOLEAN_OPERATION": "graphic",
    "COMPONENT": "component",
    "COMPONENT_SET": "component set",
    "ELLIPSE": "ellipse",
    "FRAME": "frame",
    "GROUP": "group",
    "INSTANCE": "instance",
    "LINE": "line",
    "RECTANGLE": "rectangle",
    "REGULAR_POLYGON": "graphic",
    "ROUNDED_RECTANGLE": "rectangle",
    "SECTION": "section",
    "SLOT": "slot",
    "STAR": "graphic",
    "SYMBOL": "component",
    "TEXT": "text",
    "VECTOR": "graphic",
}
_GRAPHIC = "graphic"
# Said on the line and not only at the top: whoever builds the layer from a file
# exported from it copies the opacity from here, and fades the picture twice.
_IN_EXPORT = ", which an export of this layer already has"
# Names Figma gives a layer by itself. They say nothing the line does not.
_GENERIC_NAME = re.compile(
    r"(?:frame|group|rectangle|ellipse|line|vector|polygon|star|union|subtract|"
    r"intersect|exclude|section|component|instance|slot|image|img|shape|path|"
    r"combined[- ]shape|mask group|oval|text|icon)?[\s_\-]*\d*[\s_]*",
    re.IGNORECASE,
)
_MIX_BLEND_MODES = frozenset(
    """MULTIPLY SCREEN OVERLAY DARKEN LIGHTEN COLOR_DODGE COLOR_BURN HARD_LIGHT
    SOFT_LIGHT DIFFERENCE EXCLUSION HUE SATURATION COLOR LUMINOSITY""".split()
)
_ALIGN = {"MIN": "start", "CENTER": "center", "MAX": "end", "BASELINE": "baseline"}
_JUSTIFY = {**_ALIGN, "SPACE_BETWEEN": "space-between"}
_PIN = {
    "horizontal": {
        "RIGHT": "right", "CENTER": "center x", "LEFT_RIGHT": "left and right",
        "SCALE": "scale x",
    },
    "vertical": {
        "BOTTOM": "bottom", "CENTER": "center y", "TOP_BOTTOM": "top and bottom",
        "SCALE": "scale y",
    },
}
_SCROLL = {
    "HORIZONTAL_SCROLLING": "scrolls horizontally",
    "VERTICAL_SCROLLING": "scrolls vertically",
    "HORIZONTAL_AND_VERTICAL_SCROLLING": "scrolls both ways",
}
_CASE = {
    "UPPER": "uppercase", "LOWER": "lowercase", "TITLE": "capitalize",
    "SMALL_CAPS": "small-caps", "SMALL_CAPS_FORCED": "all-small-caps",
}
_DECORATION = {
    "UNDERLINE": "underline (color not in REST data)",
    "STRIKETHROUGH": "line-through",
}
# Grid auto layout, as the API documents it. The gated contract has no place
# for these, so they stay unknown there; the spec can say them.
GRID_KEYS = frozenset(
    {
        "gridChildHorizontalAlign", "gridChildVerticalAlign", "gridColumnAnchorIndex",
        "gridColumnCount", "gridColumnGap", "gridColumnSpan", "gridColumnsSizing",
        "gridRowAnchorIndex", "gridRowCount", "gridRowGap", "gridRowSpan",
        "gridRowsSizing",
    }
)

MAX_RAW = 200
# A longer outline is a drawing nobody would copy out of a document.
MAX_OUTLINE = 600
# A container of nothing but graphics is one picture when it is icon-sized, or
# when it has so many parts that nobody would export them one by one.
ICON_SIDE = 64
ILLUSTRATION_PARTS = 10


def quote(value: Any) -> str:
    """A string as a JSON literal, with every invisible character escaped.

    Plain JSON leaves a no-break space or a Unicode line separator as is,
    where a reader cannot tell it from a space or does not see it at all.
    """

    return "".join(
        json.dumps(character)[1:-1]
        if character != " " and unicodedata.category(character) in _INVISIBLE
        else character
        for character in json.dumps(value, ensure_ascii=False)
    )


_INVISIBLE = frozenset({"Cc", "Cf", "Co", "Cs", "Zl", "Zp", "Zs"})


# Stands for a raw value the bundle does not hold.
NO_VALUE = object()


def raw_json(value: Any) -> str:
    """A raw value on one line, cut where it stops being readable."""

    if value is NO_VALUE:
        return "(only in the collected evidence)"
    text = quote(value) if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if len(text) <= MAX_RAW:
        return text
    return f"{text[:MAX_RAW]}… (cut at {MAX_RAW} of {len(text)} characters)"


def layer_name(value: Any) -> str | None:
    """A layer's name on one line, or None when Figma made it up."""

    name = " ".join(str(value or "").split())
    if not name or _GENERIC_NAME.fullmatch(name):
        return None
    return name


def _named(text: str, name: str | None) -> str:
    return f"{text} ({name})" if name else text


# ---- lines ------------------------------------------------------------------


@dataclass
class Line:
    """One layer as it is printed, before indentation."""

    kind: str
    label: str | None
    size: str
    at: tuple[Any, Any]
    phrases: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Shown as `node` at the end of the line when set.
    shown_id: str | None = None
    # The node to export, on graphics.
    export: str | None = None
    # Indented lines that belong to this one: text ranges, unknown properties.
    notes: list[str] = field(default_factory=list)
    # With --all-properties: "key: value" for everything Figma returned.
    details: list[str] = field(default_factory=list)
    children: list["Line"] = field(default_factory=list)
    closing: list[str] = field(default_factory=list)
    node: Node | None = None
    # Width and height sizing once wrappers are merged into this line.
    sizing: tuple[str, str] | None = None

    def text(self) -> str:
        head = " ".join(
            part
            for part in (self.kind, self.label, self.size, place(self.at))
            if part
        )
        parts = [*self.phrases, *self.warnings]
        if self.export:
            parts.append(f"export `{self.export}`")
        if self.shown_id:
            parts.append(f"`{self.shown_id}`")
        return f"{head}: {'; '.join(parts)}" if parts else head


def place(at: tuple[Any, Any]) -> str:
    x, y = at
    if x is None or y is None:
        return "with no position in the evidence"
    return f"at ({fmt(x)}, {fmt(y)})"


@dataclass
class Options:
    node_ids: bool = False
    # Off: every layer on its own line, nothing merged or shortened.
    shorten: bool = True
    # Every Figma property under its layer, and the layers that have no line.
    all_properties: bool = False


class ScreenWriter:
    """Writes the lines of one screen and remembers what the header counts."""

    def __init__(
        self,
        screen: dict[str, Any],
        copy: list[dict[str, Any]],
        unreadable: Iterable[str],
        names: dict[str, str],
        unknown: dict[str, list[tuple[str, Any]]],
        options: Options,
        gaps: dict[str, list[str]] | None = None,
    ) -> None:
        """`unknown` is per node id, as (property path, raw value).

        `gaps` are the compiler's own notes, for nodes whose Figma properties
        the bundle does not hold.
        """

        self.roots = build_tree(screen, copy, unreadable)
        self.options = options
        self.names = names
        self._unknown = {key: list(value) for key, value in unknown.items()}
        self._gaps = dict(gaps or {})
        self._seen_unknown: set[tuple[str, str]] = set()
        # Property path -> how many layers have it.
        self.unknown_keys: dict[str, int] = {}
        self._graphic_memo: dict[str, bool] = {}
        self._drawings: dict[Any, str] = {}
        # Export id -> [name, how many times it is placed].
        self.graphics: dict[str, list[Any]] = {}
        self.images: list[tuple[str, str]] = []
        self.warned: list[str] = []
        self.unreadable: list[str] = []
        self.fonts: dict[str, set[str]] = {}
        self.words: set[str] = set()
        # Variable id -> {"values", "kinds", "nodes"}.
        self.variables: dict[str, dict[str, set[str]]] = {}
        self.lines = [line for root in self.roots for line in self._write(root)]
        # On layers that have no line: hidden ones, and ones left out on request.
        self.stray_unknown = [
            f"{self._unknown_line(key, value)}; `{node_id}`"
            for node_id, items in self._unknown.items()
            for key, value in items
        ]

    def walk_lines(self) -> Iterable[Line]:
        for line in self.lines:
            yield from _walk_lines(line)

    # ---- tree to lines ----------------------------------------------------

    def _write(self, node: Node) -> list[Line]:
        full = self.options.all_properties
        if node.state != "drawn" and node.state != "mask":
            return self._undrawn(node, "hidden, not drawn") if full else []
        if self.options.shorten and self._paints_nothing(node):
            return []
        line = self._line(node)
        if full:
            line.details = _details(node)
        if line.kind == _GRAPHIC:
            self._register_graphic(node, line)
            for inner in node.walk():
                self._count_variables(inner)
            line.notes.extend(self._unknown_lines(node, whole=True))
            if full:
                for child in node.children:
                    line.children.extend(self._undrawn(child, "part of the graphic"))
            return [line]
        self._count_variables(node)
        line.notes.extend(self._unknown_lines(node))
        for child in node.children:
            line.children.extend(self._write(child))
        if not full:
            line.closing.extend(self._hidden_lines(node))
        if self.options.shorten:
            merged = self._merge_wrapper(node, line)
            if merged is not None:
                return [merged]
        return [line]

    def _undrawn(self, node: Node, why: str) -> list[Line]:
        """A layer without a line of its own, for --all-properties."""

        why = {
            "hidden": "hidden, not drawn", "operand": "part of the boolean shape",
        }.get(node.state, why)
        kind = _KINDS.get(node.type, node.type.lower().replace("_", " "))
        line = Line(
            kind=kind, label=self._label(node, kind), size=self._size_text(node),
            at=(node.rect[0], node.rect[1]), phrases=[why], details=_details(node), node=node,
            shown_id=node.id if self.options.node_ids else None,
        )
        line.notes.extend(self._unknown_lines(node))
        for child in node.children:
            line.children.extend(self._undrawn(child, why))
        return [line]

    def _line(self, node: Node) -> Line:
        source = node.source
        bound = Bindings(source, self.names)
        kind = self._kind(node)
        line = Line(
            kind=kind,
            label=self._label(node, kind),
            size=self._size_text(node),
            at=(node.rect[0], node.rect[1]),
            node=node,
        )
        if node.state == "mask":
            self._mask(node, line, "its shape")
        if kind == "text":
            self._text(node, line, bound)
        elif kind == _GRAPHIC:
            self._graphic(node, line)
        else:
            self._layout(node, line, bound)
        self._placement(node, line)
        if node.in_flow and not node.children and kind != "text" and not (
            self._own_paint(node) or _drawn_effects(node)
        ):
            line.phrases.append("empty")
        if kind not in ("text", _GRAPHIC):
            self._box(node, line, bound)
        self._effects(node, line, bound)
        self._compositing(node, line, bound)
        self._rotation(node, line)
        self._extras(node, line)
        if self.options.node_ids or line.warnings:
            line.shown_id = node.id
        if line.warnings:
            self.warned.append(node.id)
        return line

    def _kind(self, node: Node) -> str:
        if self._is_graphic(node):
            return _GRAPHIC
        if _is_straight_line(node):
            return "line"
        kind = _KINDS.get(node.type)
        if kind == _GRAPHIC:
            # Shapes that hold something a picture cannot: a photo to fetch.
            return "shape"
        return kind or (node.type.lower().replace("_", " ") or "layer")

    def _label(self, node: Node, kind: str) -> str | None:
        if kind == "text":
            value = node.copy.get("textContent", node.source.get("characters"))
            return quote(value) if isinstance(value, str) else None
        name = layer_name(node.name)
        return quote(name) if name else None

    def _size_text(self, node: Node) -> str:
        width, height = node.rect[2], node.rect[3]
        if width is None and height is None:
            return ""
        return "×".join("?" if side is None else fmt(side) for side in (width, height))

    def _warn(self, line: Line, text: str) -> None:
        line.warnings.append(f"⚠ not expressed: {text}")

    # ---- what is drawn at all ---------------------------------------------

    def _paints_nothing(self, node: Node) -> bool:
        """Draws nothing and takes no room, so there is nothing to build."""

        if node.state == "mask" or node.in_flow or node.parent is None:
            return False
        if any(item.id in self._unknown for item in node.walk()):
            return False
        if node.type == "TEXT":
            return not node.unreadable and not str(
                node.copy.get("textContent", node.source.get("characters", "x"))
            )
        if self._own_paint(node) or _drawn_effects(node) or node.source.get("annotations"):
            return False
        if node.copy:
            # A placeholder or a label the MCP capture found on it.
            return False
        if node.type not in _KINDS:
            return False
        return all(
            child.state in ("hidden", "operand") or self._paints_nothing(child)
            for child in node.children
        )

    def _own_paint(self, node: Node) -> bool:
        return bool(
            _paints(node.source, "fills")
            or any(_paints({"fills": fills}, "fills") for _, fills in _area_fills(node.source))
            or _stroke_widths(node.source)
        )

    def _is_graphic(self, node: Node) -> bool:
        known = self._graphic_memo.get(node.id)
        if known is None:
            known = self._graphic_memo[node.id] = self._judge_graphic(node)
        return known

    def _judge_graphic(self, node: Node) -> bool:
        if node.state != "drawn" or _has_image(node) or node.source.get("isMask"):
            return False
        if node.type in OUTLINED:
            return not _is_straight_line(node)
        if node.type == "ELLIPSE":
            return _is_arc(node)
        children = node.drawn_children
        if not children or self._own_paint(node):
            return False
        parts = [item for child in children for item in _leaves(child)]
        if any(item.type == "TEXT" or _has_image(item) for item in parts):
            return False
        masks = [
            item for item in node.walk() if item.state == "mask" or item.source.get("isMask")
        ]
        if any(item.type == "TEXT" for mask in masks for item in mask.walk()):
            return False
        drawn = [item for item in parts if self._own_paint(item) or _drawn_effects(item)]
        shapes = [item for item in drawn if self._is_graphic(item)]
        if not shapes:
            return False
        if masks or (len(drawn) >= ILLUSTRATION_PARTS and len(shapes) * 2 > len(drawn)):
            # One picture whatever its size. But a box beside the drawing is
            # something of its own, and a whole screen is never one picture.
            return not _is_screen(node) and all(
                _touches(item, shapes) for item in drawn if not self._is_graphic(item)
            )
        if any(not self._is_graphic(item) and not _is_straight_line(item) for item in drawn):
            return False
        if any(
            self._own_paint(item)
            for item in node.walk()
            if item.children and item.type not in OUTLINED
        ):
            return False
        if len(children) == 1 and _stretches_alone(node, children[0]):
            return False
        width, height = node.rect[2] or 0, node.rect[3] or 0
        if max(width, height) <= ICON_SIDE:
            # Two icons side by side in a row are two controls, not one picture.
            return not (node.auto_layout and len(children) > 1)
        return len(children) == 1 and self._is_graphic(children[0]) and _same_box(node, children[0])

    # ---- graphics -----------------------------------------------------------

    def _graphic(self, node: Node, line: Line) -> None:
        fills: list[str] = []
        strokes: list[str] = []
        for item in _painted(node):
            bound = Bindings(item.source, self.names)
            for text in self._picture_colors(item, bound, "fills", line):
                fills.append(text)
            widths = _stroke_widths(item.source)
            if widths:
                weight = fmt(max(widths.values()))
                for text in self._picture_colors(item, bound, "strokes", line):
                    strokes.append(f"stroke {text} {weight}")
        phrase = ", ".join(_distinct(fills))
        if phrase:
            line.phrases.append(phrase)
        line.phrases.extend(_distinct(strokes))
        self._picture_area(node, line)

    def _picture_area(self, node: Node, line: Line) -> None:
        """What the exported file covers, where that is not the layer's box."""

        drawn = node.source.get("renderBox")
        if not isinstance(drawn, dict) or None in node.rect:
            return
        x, y, width, height = node.rect
        past = (
            x - drawn["x"],
            y - drawn["y"],
            drawn["x"] + drawn["width"] - x - width,
            drawn["y"] + drawn["height"] - y - height,
        )
        # A drawing may leave the edges of its own box empty by itself; a photo never does.
        if max(past) > 0.5 or (
            min(past) < -0.5 and (line.kind != _GRAPHIC or _is_cut(node))
        ):
            self.words.add("drawn")
            line.phrases.append(
                f"drawn {fmt(drawn['width'])}×{fmt(drawn['height'])} "
                f"{place((drawn['x'], drawn['y']))}"
            )

    def _picture_colors(
        self, node: Node, bound: Bindings, key: str, line: Line
    ) -> list[str]:
        """The colors in a drawing: enough to recognise or recolor it."""

        found = []
        lists = [(key, node.source.get(key))]
        if key == "fills":
            lists.extend(_area_fills(node.source))
        for path, paints in lists:
            for index, paint in _paints({key: paints}, key):
                if paint.get("type") == "SOLID":
                    color = css_color(paint.get("color"), paint_opacity(paint))
                    if color:
                        found.append(_named(color, bound.name(f"{path}[{index}]")))
                        continue
                stops = [
                    css_color(stop.get("color"), paint_opacity(paint))
                    for stop in paint.get("gradientStops") or []
                    if isinstance(stop, dict)
                ]
                if stops and all(stops):
                    found.append(f"gradient {' to '.join(stops)}")  # type: ignore[arg-type]
                else:
                    self._warn(line, f"paint {raw_json(_short_paint(paint))}")
        return found

    def _register_graphic(self, node: Node, line: Line) -> None:
        """Give the same drawing the same export id wherever it is placed."""

        key = _drawing(node)
        first = self._drawings.setdefault(key, node.id)
        line.export = first
        entry = self.graphics.setdefault(first, [layer_name(node.name), 0])
        entry[1] += 1
        if self.options.node_ids and first != node.id:
            line.shown_id = node.id

    # ---- layout -------------------------------------------------------------

    def _layout(self, node: Node, line: Line, bound: Bindings) -> None:
        source = node.source
        mode = source.get("layoutMode")
        flow = [child for child in node.drawn_children if child.in_flow]
        if node.auto_layout and flow:
            spread = source.get("primaryAxisAlignItems") == "SPACE_BETWEEN"
            wraps = source.get("layoutWrap") == "WRAP"
            if mode in ("HORIZONTAL", "VERTICAL"):
                line.phrases.append("row" if mode == "HORIZONTAL" else "column")
                if wraps:
                    line.phrases.append("wrap")
            elif mode == "GRID":
                self._grid(source, line, bound)
            else:
                self._warn(line, f"auto layout {raw_json(mode)}")
            gap = number(source.get("itemSpacing")) or 0.0
            lines_gap = number(source.get("counterAxisSpacing")) or 0.0
            # With space between, Figma ignores the spacing it still stores.
            if gap and not spread and len(flow) > 1 and mode != "GRID":
                line.phrases.append(f"gap {_named(fmt(gap), bound.name('itemSpacing'))}")
            if wraps and mode != "GRID":
                apart = source.get("counterAxisAlignContent") == "SPACE_BETWEEN"
                across = "row" if mode == "HORIZONTAL" else "column"
                if apart:
                    line.phrases.append("align-content space-between")
                elif lines_gap != gap or spread:
                    line.phrases.append(
                        f"{across}-gap {_named(fmt(lines_gap), bound.name('counterAxisSpacing'))}"
                    )
            for key, word, words in (
                ("counterAxisAlignItems", "align", _ALIGN),
                ("primaryAxisAlignItems", "justify", _JUSTIFY),
            ):
                value = source.get(key)
                if value in (None, "MIN"):
                    continue
                if value in words:
                    line.phrases.append(f"{word} {words[value]}")
                else:
                    self._warn(line, f"{key} {raw_json(value)}")
            paddings = {
                key: number(source.get(key)) or 0.0
                for key in ("paddingTop", "paddingRight", "paddingBottom", "paddingLeft")
            }
            padding = collapse(
                _named(fmt(value), bound.name(key)) if value else "0"
                for key, value in paddings.items()
            )
            if padding != "0":
                line.phrases.append(f"padding {padding}")
            if source.get("itemReverseZIndex") is True:
                line.phrases.append("first child on top")
            if source.get("strokesIncludedInLayout") is True and _stroke_widths(source):
                line.phrases.append("border takes layout space")
        factor = number(source.get("uniformScaleFactor"))
        if factor is not None and abs(factor - 1) > 1e-6 and _has_spacing(node):
            self._warn(
                line,
                f"this instance is scaled ×{fine(factor)}; the gaps and padding in "
                "it may be the unscaled ones",
            )

    def _grid(self, source: dict[str, Any], line: Line, bound: Bindings) -> None:
        line.phrases.append("grid")
        for key, word in (("gridColumnsSizing", "columns"), ("gridRowsSizing", "rows")):
            count = source.get(key.replace("sSizing", "Count"))
            value = source.get(key) or count
            if value is not None:
                line.phrases.append(f"{word} {value if isinstance(value, str) else fmt(value)}")
        for key, word in (("gridColumnGap", "column-gap"), ("gridRowGap", "row-gap")):
            value = number(source.get(key))
            if value:
                line.phrases.append(f"{word} {_named(fmt(value), bound.name(key))}")

    def _placement(self, node: Node, line: Line) -> None:
        """How the layer sits in its parent, and what decides its size."""

        source = node.source
        bound = Bindings(source, self.names)
        absolute = source.get("layoutPositioning") == "ABSOLUTE"
        if absolute and node.parent and node.parent.auto_layout:
            line.phrases.append("absolute")
        across, down = _sizing(node)
        for axis, value, side in (("width", across, "x"), ("height", down, "y")):
            token = bound.name(f"size.{side}", axis) if value == "FIXED" else None
            if token and line.kind != "text":
                line.phrases.append(f"{axis} {token}")
            elif value != _usual_sizing(line) and (node.recorded or line.kind != "text"):
                line.phrases.append(f"{axis} {value.lower()}")
        if line.kind == "text" and not node.recorded:
            # Nothing printed would mean that it hugs.
            line.phrases.append("sizing not recorded")
        if _ratio(source):
            self.words.add("ratio")
            line.phrases.append(_locked(_ratio(source), node.size))
        for key, word in (
            ("minWidth", "min-width"), ("maxWidth", "max-width"),
            ("minHeight", "min-height"), ("maxHeight", "max-height"),
        ):
            value = number(source.get(key))
            if value:
                line.phrases.append(f"{word} {_named(fmt(value), bound.name(key))}")
        if node.parent and node.parent.source.get("layoutMode") == "GRID" and not absolute:
            self._grid_cell(source, line)
        pins = _pins(node)
        if pins:
            line.phrases.append(f"pin {pins}")
        scroll = source.get("overflowDirection")
        if scroll not in (None, "NONE"):
            line.phrases.append(_SCROLL.get(scroll, f"overflow {raw_json(scroll)}"))
        behavior = _scroll_behavior(node)
        if behavior:
            line.phrases.append(behavior)
        if (
            node.parent
            and source.get("renderBox", "") is None
            and node.parent.source.get("renderBox", "") is not None
            and (self._own_paint(node) or node.children)
        ):
            self.words.add("outside")
            line.phrases.append("outside the visible area")

    def _grid_cell(self, source: dict[str, Any], line: Line) -> None:
        for key, word in (("gridColumn", "column"), ("gridRow", "row")):
            anchor = number(source.get(f"{key}AnchorIndex"))
            span = number(source.get(f"{key}Span")) or 1
            if anchor is not None or span != 1:
                start = "auto" if anchor is None else fmt(anchor + 1)
                line.phrases.append(
                    f"grid-{word} {start}" + (f" / span {fmt(span)}" if span != 1 else "")
                )
        for key, word in (
            ("gridChildHorizontalAlign", "justify-self"),
            ("gridChildVerticalAlign", "align-self"),
        ):
            if source.get(key) not in (None, "AUTO"):
                line.phrases.append(f"{word} {_ALIGN.get(source[key], raw_json(source[key]))}")

    # ---- boxes --------------------------------------------------------------

    def _box(self, node: Node, line: Line, bound: Bindings) -> None:
        if line.kind == "line":
            widths = _stroke_widths(node.source)
            weight = fmt(max(widths.values())) if widths else ""
            texts = self._paint_texts(node, line, bound, "strokes")
            if texts:
                line.phrases.append(f"{weight} {_dashes(node.source)} {_stacked(texts)}")
            if weight:
                self._stroke_ends(node.source, line)
        else:
            self._fills(node, line, bound, "background")
            self._border(node, line, bound)
            self._outline(node, line)
            if not node.drawn_children and _has_image(node):
                self._picture_area(node, line)
            self._radius(node, line, bound)
        if node.source.get("clipsContent") is True and _clip_shows(node):
            line.phrases.append("clips content")

    def _fills(self, node: Node, line: Line, bound: Bindings, word: str) -> None:
        texts = self._paint_texts(node, line, bound, "fills")
        if len(texts) == 1:
            single = texts[0]
            prefix = "" if single.startswith("image fill") or not word else f"{word} "
            line.phrases.append(prefix + single)
        elif texts:
            line.phrases.append(f"{word or 'color'} {_stacked(texts)}")

    def _paint_texts(
        self, node: Node, line: Line, bound: Bindings, key: str,
        paints: Any = None, path: str | None = None,
    ) -> list[str]:
        """Every visible paint, the one on top first."""

        holder = {key: paints} if path else node.source
        texts = []
        for index, paint in reversed(_paints(holder, key)):
            where = f"{path or key}[{index}]"
            text = self._paint(node, line, bound, paint, where)
            if text:
                texts.append(text)
            mode = paint.get("blendMode")
            if mode not in (None, *NEUTRAL_BLEND_MODES):
                self._warn(line, f"{'fill' if key == 'fills' else 'border'} blend mode {mode}")
        return texts

    def _paint(
        self, node: Node, line: Line, bound: Bindings, paint: dict[str, Any], path: str
    ) -> str | None:
        kind = str(paint.get("type"))
        if kind == "SOLID":
            color = css_color(paint.get("color"), paint_opacity(paint))
            if color:
                return _named(color, bound.name(path))
        elif kind == "IMAGE":
            return self._image(node, line, paint)
        elif kind.startswith("GRADIENT_"):
            size = node.size
            css = css_gradient(paint, *size) if size else None
            if css:
                names = _distinct(
                    name
                    for index in range(len(paint.get("gradientStops") or []))
                    for name in [bound.name(f"{path}.gradientStops[{index}]")]
                    if name
                )
                return _named(css, ", ".join(names) or None)
            self._warn(
                line,
                gradient_in_words(paint)
                + ("" if size else ", on a rotated box whose own size is unknown"),
            )
            return None
        self._warn(line, f"paint {raw_json(_short_paint(paint))}")
        return None

    def _image(self, node: Node, line: Line, paint: dict[str, Any]) -> str:
        line.shown_id = node.id
        self.images.append((node.id, str(paint.get("imageRef"))))
        mode = paint.get("scaleMode", "FILL")
        fit = {"FILL": "cover", "FIT": "contain"}.get(mode)
        if mode == "TILE":
            fit = f"tile {fmt((number(paint.get('scalingFactor')) or 1.0) * 100)}%"
        elif mode == "STRETCH":
            fit = _crop(paint.get("imageTransform"))
            if fit is None:
                fit = "crop"
                self._warn(line, f"image transform {raw_json(paint.get('imageTransform'))}")
        elif fit is None:
            fit = str(mode).lower()
            self._warn(line, f"image scale mode {raw_json(mode)}")
        parts = [f"imageRef {paint.get('imageRef')}"]
        turn = number(paint.get("rotation"))
        if turn:
            parts.append(f"image rotated {fmt(turn)}deg")
        if paint_opacity(paint) != 1:
            parts.append(f"opacity {fine(paint_opacity(paint))}{_IN_EXPORT}")
        filters = paint.get("filters")
        filters = filters if isinstance(filters, dict) else {}
        changed = {key: value for key, value in filters.items() if value}
        if changed:
            self._warn(
                line,
                "image filters "
                + ", ".join(f"{key} {fine(value)}" for key, value in sorted(changed.items())),
            )
        for key, word in (("gifRef", "animated GIF"), ("videoRef", "video")):
            if paint.get(key):
                self._warn(line, f"{word}, {key} {paint[key]}")
        return f"image fill {fit} ({', '.join(parts)})"

    def _border(self, node: Node, line: Line, bound: Bindings) -> None:
        source = node.source
        widths = _stroke_widths(source)
        if not widths:
            if _paints(source, "strokes") and "strokeWeight" not in source and not isinstance(
                source.get("individualStrokeWeights"), dict
            ):
                self._warn(line, "a border color without a width")
            return
        texts = self._paint_texts(node, line, bound, "strokes")
        if not texts:
            return
        sides = ("top", "right", "bottom", "left")
        named = {
            side: _named(
                fmt(widths[side]),
                bound.name(f"individualStrokeWeights.BORDER_{side.upper()}_WEIGHT", "strokeWeight")
                if widths[side]
                else None,
            )
            for side in sides
        }
        painted = [side for side in sides if widths[side]]
        if len(set(named.values())) == 1:
            width = f"border {named['top']}"
        elif len(painted) == 1:
            width = f"border-{painted[0]} {named[painted[0]]}"
        else:
            width = f"border {' '.join(named[side] for side in sides)}"
        align = str(source.get("strokeAlign") or "INSIDE").lower()
        if node.drawn_children and source.get("strokesIncludedInLayout") is not True:
            # Said here and not only at the top: a CSS border moves what is inside.
            self.words.add("border-room")
            align += ", takes no room"
        line.phrases.append(f"{width} {_dashes(source)} {_stacked(texts)} {align}")
        self._stroke_ends(source, line)

    def _outline(self, node: Node, line: Line) -> None:
        """The form of a layer that is not its box and not among the graphics."""

        if node.type == "ELLIPSE" and _is_arc(node):
            start, end, hole = _arc(node)
            text = (
                f"only the slice from {fmt(math.degrees(start))}deg to "
                f"{fmt(math.degrees(end))}deg, clockwise from 3 o'clock"
            )
            if abs(abs(end - start) - 2 * math.pi) <= 1e-4:
                text = "a ring"
            if hole:
                text += f", with a hole of {fine(hole * 100)}% of the radius"
            line.phrases.append(text)
        if node.type not in OUTLINED or not _has_image(node):
            return
        paths = [
            (" ".join(str(item.get("path") or "").split()), item.get("windingRule"))
            for item in node.source.get("outline") or []
            if item.get("path")
        ]
        if not paths:
            self._warn(line, "its outline, which the evidence does not have")
        elif len(paths) > 1 or not _is_box(paths[0][0], node.size):
            text = _one_path(paths)
            if text is None:
                self._warn(line, f"its outline, {len(paths)} paths that may overlap")
            elif len(text) > MAX_OUTLINE:
                self._warn(line, f"its outline, a path of {len(text)} characters")
            else:
                self.words.add("outline")
                line.phrases.append(f"outline {text}")
        if _stroke_widths(node.source):
            self._warn(line, "the lines its stroke follows, which can be more than its edge")

    def _stroke_ends(self, source: dict[str, Any], line: Line) -> None:
        """Caps and joins, where they are not the default and can be seen."""

        cap = source.get("strokeCap")
        if cap not in (None, "NONE") and (line.kind == "line" or source.get("strokeDashes")):
            line.phrases.append(f"{str(cap).lower().replace('_', ' ')} caps")
        join = source.get("strokeJoin")
        if line.kind != "line":
            if join not in (None, "MITER"):
                line.phrases.append(f"{str(join).lower()} border joins")
        kind = (source.get("complexStrokeProperties") or {}).get("strokeType", "BASIC")
        if kind != "BASIC":
            self._warn(line, f"stroke drawn as {kind}")

    def _radius(self, node: Node, line: Line, bound: Bindings) -> None:
        source = node.source
        radii = corner_radii(source)
        if not any(radii) or node.type == "ELLIPSE":
            return
        clips = source.get("clipsContent") is True
        if not (self._own_paint(node) or _drawn_effects(node) or clips):
            return
        named = [
            _named(
                fmt(value),
                bound.name(
                    f"rectangleCornerRadii.RECTANGLE_{corner}_CORNER_RADIUS",
                    _camel(corner) + "Radius",
                    "cornerRadius",
                )
                if value
                else None,
            )
            for corner, value in zip(CORNERS, radii)
        ]
        line.phrases.append(f"radius {named[0] if len(set(named)) == 1 else ' '.join(named)}")
        smoothing = number(source.get("cornerSmoothing"))
        if smoothing:
            line.phrases.append(f"corner smoothing {fmt(smoothing * 100)}%")

    # ---- effects, opacity, rotation, masks ------------------------------------

    def _effects(self, node: Node, line: Line, bound: Bindings) -> None:
        shadows: dict[str, list[str]] = {}
        seen_through = False
        # With nothing painted behind it, a frame's shadow follows its contents.
        loose = bool(node.children) and line.kind != _GRAPHIC and not self._own_paint(node)
        for index, effect in _drawn_effects(node):
            kind = effect.get("type")
            text = css_shadow(effect)
            mode = effect.get("blendMode")
            if mode not in (None, *NEUTRAL_BLEND_MODES):
                self._warn(line, f"effect blend mode {mode}")
            if kind in ("DROP_SHADOW", "INNER_SHADOW") and text:
                word = "shadow" if kind == "DROP_SHADOW" else "inner shadow"
                if loose:
                    word = f"{word} around its contents"
                shadows.setdefault(word, []).append(
                    _named(text, bound.name(f"effects[{index}]", f"effects[{index}].color"))
                )
                if effect.get("showShadowBehindNode") is True and not loose and _see_through(node):
                    seen_through = True
            elif (
                kind in ("LAYER_BLUR", "BACKGROUND_BLUR")
                and number(effect.get("radius")) is not None
                and effect.get("blurType") in (None, "NORMAL")
            ):
                radius = number(effect["radius"]) or 0.0
                word = "filter" if kind == "LAYER_BLUR" else "backdrop-filter"
                line.phrases.append(f"{word} blur({fmt(radius / 2)}px) (Figma blur {fmt(radius)})")
            else:
                shown = _without(effect, "boundVariables", "visible")
                self._warn(line, f"effect {raw_json(shown)}")
        for word, texts in shadows.items():
            line.phrases.append(f"{word} {', '.join(texts)}")
        if seen_through:
            line.phrases.append("the shadow also shows through this layer")

    def _compositing(self, node: Node, line: Line, bound: Bindings) -> None:
        source = node.source
        opacity = number(source.get("opacity"))
        if opacity is not None and opacity != 1:
            text = f"opacity {_named(fine(opacity), bound.name('opacity'))}"
            # A line that names a layer to export so far does so for its picture.
            exported = line.kind == _GRAPHIC or line.shown_id
            line.phrases.append(text + _IN_EXPORT if exported else text)
        mode = source.get("blendMode")
        if mode in _MIX_BLEND_MODES:
            line.phrases.append(f"mix-blend-mode {str(mode).lower().replace('_', '-')}")
        elif mode not in (None, *NEUTRAL_BLEND_MODES):
            self._warn(line, f"blend mode {mode}")
        if source.get("isMask") is True and node.state == "drawn":
            self._mask(node, line, "what is drawn in it")
        if source.get("sectionContentsHidden") is True:
            self._warn(line, "the section hides its contents on the canvas")

    def _mask(self, node: Node, line: Line, by: str) -> None:
        kind = node.source.get("maskType") or (
            "VECTOR" if node.source.get("isMaskOutline") else "ALPHA"
        )
        self._warn(
            line,
            f"mask ({kind}): paints nothing itself, and cuts the layers after it in "
            f"the same parent to {by}",
        )

    def _rotation(self, node: Node, line: Line) -> None:
        if line.kind == "line" and _looks_unturned(node):
            return
        if not node.own_turn and not node.matrix:
            raw = number(node.source.get("rotation")) or 0.0
            if abs(raw) > 2 * math.pi + 1e-6:
                self._warn(line, f"rotation {fine(raw)}, in a unit Figma does not name")
            elif node.turned and line.kind != _GRAPHIC and None not in node.rect:
                own, outer = node.size, node.rect[2:]
                if own is None:
                    self.words.add("rotation")
                    line.phrases.append(
                        "a box turned with its parent, whose own size is unknown"
                    )
                elif max(abs(own[0] - outer[0]), abs(own[1] - outer[1])) > 0.01:
                    self.words.add("rotation")
                    line.phrases.append(
                        f"a {fmt(own[0])}×{fmt(own[1])} box turned with its parent"
                    )
            return
        own = node.size
        text = f"rotation {fmt(_half_turn(node.own_turn))}deg"
        if node.matrix:
            text = f"transform {node.matrix}"
        if line.kind != _GRAPHIC:
            self.words.add("rotation")
            outer = node.rect[2] or 0, node.rect[3] or 0
            if own and max(abs(own[0] - outer[0]), abs(own[1] - outer[1])) > 0.01:
                text += f" of a {fmt(own[0])}×{fmt(own[1])} box"
            elif own is None:
                text += " of a box whose own size is unknown"
        line.phrases.append(text)

    def _extras(self, node: Node, line: Line) -> None:
        for item in node.source.get("annotations") or []:
            note = item.get("label") or item.get("labelMarkdown") if isinstance(item, dict) else ""
            if note:
                line.phrases.append(f"designer note {quote(note)}")
        for key, value in node.copy.items():
            if key != "textContent":
                line.phrases.append(f"{key} {quote(value)}")
            elif line.kind != "text":
                line.phrases.append(f"text {quote(value)}")
        for reason in self._gaps.pop(node.id, []):
            self._warn(line, reason)
        if node.unreadable:
            self.unreadable.append(node.id)
            line.warnings.append("⚠ text not readable: Figma returned no characters")
        if node.type not in _KINDS and node.type:
            self._warn(line, f"layer type {node.type}")

    # ---- text -----------------------------------------------------------------

    def _text(self, node: Node, line: Line, bound: Bindings) -> None:
        source = node.source
        style = source.get("style")
        style = style if isinstance(style, dict) else {}
        if not style and not node.unreadable:
            self._warn(line, "the text has no type style")
        base = self._text_values(node, line, bound, source, "", None)
        runs = self._text_runs(node, line, bound, base)
        if runs:
            # A value every character shares belongs to the text, not to a range.
            for key in {key for _, values in runs for key in values}:
                found = [values.get(key, base.get(key)) for _, values in runs]
                if all(_same_value(found[0], other) for other in found):
                    if _plain_value(found[0]) is None:
                        base.pop(key, None)
                    else:
                        base[key] = found[0]
        self._note_font(base)
        drawn = _drawn_line_height(node, base, runs)
        if drawn:
            self.words.add("line-height")

        def as_drawn(values: dict[str, Any]) -> dict[str, Any]:
            height = values.get("lineHeight")
            if not drawn or not _same_value(height, base["lineHeight"]):
                return values
            return {
                **values, "lineHeight": (drawn[0], height[1]), "lineHeightSet": (drawn[1], None),
            }

        line.phrases.extend(_text_phrases(as_drawn(base)))
        self._text_alignment(node, line, style)
        self._lists(node, line)
        widths = _stroke_widths(source)
        if widths:
            for text in self._paint_texts(node, line, bound, "strokes"):
                line.phrases.append(
                    f"glyph outline {fmt(max(widths.values()))} {text} "
                    f"{str(source.get('strokeAlign') or 'INSIDE').lower()}"
                )
        shown: list[tuple[str, int, str]] = []
        characters = source.get("characters")
        for (start, end), values in runs:
            changed = {
                key: value
                for key, value in values.items()
                if not _same_value(value, base.get(key))
            }
            if not changed or not isinstance(characters, str):
                continue
            if "textDecoration" in changed and _plain_value(changed["textDecoration"]) is None:
                was = str(_plain_value(base["textDecoration"])).partition(" (")[0]
                changed["textDecoration"] = (f"no {was}", changed["textDecoration"][1])
            self._note_font({**base, **changed})
            phrase = "; ".join(_text_phrases(changed, whole=as_drawn({**base, **changed})))
            if shown and shown[-1][1] == start and shown[-1][2] == phrase:
                shown[-1] = (shown[-1][0] + _units(characters, start, end), end, phrase)
            else:
                shown.append((_units(characters, start, end), end, phrase))
        for text, end, phrase in shown:
            where = ""
            if isinstance(characters, str) and characters.find(text, characters.find(text) + 1) >= 0:
                last = len(_units(characters, 0, end))
                which = f"characters {last - len(text) + 1}–{last}"
                where = f" ({which if len(text) > 1 else f'character {last}'} of the string)"
            line.notes.append(f"{quote(text)}{where} → {phrase}")

    def _text_values(
        self, node: Node, line: Line, bound: Bindings, holder: dict[str, Any],
        path: str, base: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """What sets a piece of text apart, as printable values.

        `holder` is the node, or one entry of its override table. For an entry
        only the keys it has come back, resets included.
        """

        style = holder if path else (holder.get("style") or {})
        style = style if isinstance(style, dict) else {}
        values: dict[str, Any] = {}

        def put(key: str, name: str, text: Any) -> None:
            values[key] = (text, bound.name(f"{path}{name}"))

        for key in ("fontFamily", "fontWeight", "fontSize"):
            value = style.get(key)
            if value is not None:
                put(key, key, fmt(value) if number(value) is not None else scalar(value))
        height = number(style.get("lineHeightPx"))
        if height is not None:
            unit = style.get("lineHeightUnit")
            natural = unit == "INTRINSIC_%"
            put("lineHeight", "lineHeight", f"normal ({fmt(height)})" if natural else fmt(height))
        if style.get("italic") is not None:
            put("italic", "fontStyle", bool(style["italic"]))
        name = style.get("fontStyle")
        if isinstance(name, str) and any(
            word.lower() not in FONT_STYLE_WORDS for word in name.replace("-", " ").split()
        ):
            # "Condensed Bold": weight and italic alone would lose the width.
            put("fontStyle", "fontStyle", name)
        elif path and name is not None:
            put("fontStyle", "fontStyle", None)
        for key, default in _TEXT_NUMBERS.items():
            value = number(style.get(key, None if path else node.source.get(key)))
            if value is not None and (path or value != default):
                put(key, key, value)
        for key, words, default in (
            ("textCase", _CASE, "ORIGINAL"), ("textDecoration", _DECORATION, "NONE"),
        ):
            value = style.get(key)
            if value is None or (value == default and not path):
                continue
            if value == default or value in words:
                put(key, key, words.get(value))
            else:
                self._warn(line, f"{key} {raw_json(value)}")
        for key in ("hyperlink", "opentypeFlags", "fontVariations", "fontVariant", "leadingTrim",
                    "hangingPunctuation", "hangingList"):
            value = style.get(key, None if path else node.source.get(key))
            if value is None:
                continue
            neutral = value in ({}, [], "", False, "NONE", "NORMAL")
            if not neutral:
                put(key, key, raw_json(value))
            elif path:
                put(key, key, None)
        if isinstance(holder.get("fills"), list):
            texts = self._paint_texts(
                node, line, bound, "fills",
                *((holder["fills"], f"{path}fills") if path else ()),
            )
            color = texts[0] if len(texts) == 1 else ", ".join(
                f"{'top' if index == 0 else 'below'} {text}" for index, text in enumerate(texts)
            )
            if texts and not texts[0].startswith(("#", "rgba(")):
                color = f"text filled with {color}"
            if not _paints({"fills": holder["fills"]}, "fills"):
                color = "transparent"
            if color:
                values["color"] = (color, None)
        return values

    def _text_runs(
        self, node: Node, line: Line, bound: Bindings, base: dict[str, Any]
    ) -> list[tuple[tuple[int, int], dict[str, Any]]]:
        """((start, end), values) per run of characters, in UTF-16 units."""

        source = node.source
        overrides = source.get("characterStyleOverrides")
        characters = source.get("characters")
        if not isinstance(overrides, list) or not any(overrides) or not isinstance(characters, str):
            return []
        table = source.get("styleOverrideTable")
        table = table if isinstance(table, dict) else {}
        length = len(characters.encode("utf-16-le", "surrogatepass")) // 2
        overrides = [*overrides, *([0] * (length - len(overrides)))]
        cache: dict[Any, dict[str, Any]] = {0: {}}
        runs: list[tuple[tuple[int, int], dict[str, Any]]] = []
        start = 0
        while start < len(overrides):
            style_id = overrides[start]
            end = start
            while end < len(overrides) and overrides[end] == style_id:
                end += 1
            if style_id not in cache:
                entry = table.get(str(style_id))
                if isinstance(entry, dict):
                    values = self._text_values(
                        node, line, bound, entry, f"styleOverrideTable.{style_id}.", base
                    )
                    if "fontSize" in values and "lineHeight" not in values:
                        follows = _line_height_at(source.get("style") or {}, values, base)
                        if follows:
                            values["lineHeight"] = (follows, None)
                    cache[style_id] = values
                    for key in sorted(set(entry) - _RANGE_KEYS):
                        line.notes.append(self._unknown_line(f"text range {key}", entry[key]))
                else:
                    cache[style_id] = {}
                    self._warn(
                        line,
                        f"text style {style_id} of {quote(_units(characters, start, end))} "
                        "is not defined",
                    )
            runs.append(((start, end), cache[style_id]))
            start = end
        return runs

    def _note_font(self, values: dict[str, Any]) -> None:
        family = values.get("fontFamily", (None,))[0]
        if family:
            weight = values.get("fontWeight", (None,))[0] or "weight not given"
            italic = " italic" if values.get("italic", (False,))[0] else ""
            self.fonts.setdefault(family, set()).add(f"{weight}{italic}")

    def _text_alignment(self, node: Node, line: Line, style: dict[str, Any]) -> None:
        """Alignment, only where the box is larger than the text in it."""

        resize = style.get("textAutoResize")
        text = str(node.source.get("characters", ""))
        hugs = resize == "WIDTH_AND_HEIGHT" or _sizing(node)[0] == "HUG"
        align = style.get("textAlignHorizontal")
        if align not in (None, "LEFT") and (not hugs or re.search(r"[\n\u2028]", text)):
            words = {"CENTER": "center", "RIGHT": "right", "JUSTIFIED": "justify"}
            line.phrases.append(f"text-align {words.get(align, raw_json(align))}")
        vertical = style.get("textAlignVertical")
        height = node.rect[3]
        needed = number(style.get("lineHeightPx")) or 0.0
        if (
            vertical not in (None, "TOP")
            and resize not in ("WIDTH_AND_HEIGHT", "HEIGHT")
            and height is not None
            and height > needed + 0.5
        ):
            words = {"CENTER": "middle", "BOTTOM": "bottom"}
            line.phrases.append(f"vertical-align {words.get(vertical, raw_json(vertical))}")
        truncation = style.get("textTruncation", node.source.get("textTruncation"))
        rows = number(style.get("maxLines", node.source.get("maxLines")))
        if truncation not in (None, "DISABLED", "NONE") or resize == "TRUNCATE":
            after = f" after {fmt(rows)} line{'' if rows == 1 else 's'}" if rows else ""
            line.phrases.append(f"cut off with an ellipsis{after}")
        elif rows:
            line.phrases.append(f"at most {fmt(rows)} line{'' if rows == 1 else 's'}")

    def _lists(self, node: Node, line: Line) -> None:
        kinds = node.source.get("lineTypes")
        kinds = kinds if isinstance(kinds, list) else []
        levels = node.source.get("lineIndentations")
        levels = levels if isinstance(levels, list) else []
        words = {"UNORDERED": "bullet list", "ORDERED": "numbered list"}
        for kind, word in words.items():
            rows = [index + 1 for index, value in enumerate(kinds) if value == kind]
            if rows:
                self.words.add("list")
                line.phrases.append(
                    word if len(rows) == len(kinds) else f"{word} on lines {_ranges(rows)}"
                )
        for kind in _distinct(str(value) for value in kinds if value not in (*words, "NONE")):
            self._warn(line, f"line type {kind}")
        plain = [
            1 if index < len(kinds) and kinds[index] in words else 0
            for index in range(len(levels))
        ]
        if levels != plain:
            listed = ", ".join(fmt(level) for level in levels)
            line.phrases.append(f"indent level per line {listed}")

    # ---- unknown properties, hidden layers, variables ---------------------------

    def _unknown_line(self, key: str, value: Any) -> str:
        shown = raw_json(value)
        self.unknown_keys[key] = self.unknown_keys.get(key, 0) + 1
        if (key, shown) in self._seen_unknown:
            shown = "the same as above"
        self._seen_unknown.add((key, shown))
        return f"⚠ Unknown to this version: {key} = {shown}"

    def _unknown_lines(self, node: Node, whole: bool = False) -> list[str]:
        """A node's own unknown properties; for a picture, those inside it too."""

        return [
            f"{self._unknown_line(key, value)}; `{item.id}`"
            for item in (node.walk() if whole else (node,))
            for key, value in self._unknown.pop(item.id, [])
        ]

    def _hidden_lines(self, node: Node) -> list[str]:
        hidden = [child for child in node.children if child.state == "hidden"]
        if not hidden:
            return []
        names: dict[str, int] = {}
        for child in hidden:
            name = " ".join(str(child.name or child.type.lower()).split())
            name = name if len(name) <= 40 else name[:39] + "…"
            names[name] = names.get(name, 0) + 1
        listed = ", ".join(
            quote(name) + (f" ×{count}" if count > 1 else "") for name, count in names.items()
        )
        total = f" ({len(hidden)})" if len(hidden) > 1 else ""
        return [f"hidden, not drawn: {listed}{total}"]

    def _count_variables(self, node: Node) -> None:
        if node.state == "hidden":
            return
        for path, variable_id in Bindings(node.source, self.names).ids.items():
            if variable_id in self.names:
                continue
            row = self.variables.setdefault(
                variable_id, {"values": set(), "kinds": set(), "nodes": set()}
            )
            side = {"width": 0, "height": 1}.get(variable_kind(path))
            if side is not None and path.startswith("size"):
                own = node.size or node.rect[2:]
                value = None if own[side] is None else fmt(own[side])
            else:
                value = bound_value(node.source, path)
            if value is not None:
                row["values"].add(value)
            row["kinds"].add(variable_kind(path))
            row["nodes"].add(node.id)

    # ---- wrappers -------------------------------------------------------------

    def _merge_wrapper(self, node: Node, line: Line) -> Line | None:
        """The child's line in place of a wrapper that adds nothing to it."""

        if (
            node.parent is None
            or self.options.node_ids
            or len(line.children) != 1
            or line.closing
            or line.notes
            or line.warnings
            or line.shown_id
        ):
            return None
        child = line.children[0]
        inner = child.node
        if inner is None or inner.state != "drawn" or not _same_box(node, inner):
            return None
        if child.kind == "text" and node.recorded and not inner.recorded:
            return None
        # With one child of the same size there is no free space to share out.
        own = [
            phrase for phrase in line.phrases
            if not re.match(r"(row|column|wrap|align|justify|width|height|pin)\b", phrase)
        ]
        if own or inner.source.get("layoutPositioning") == "ABSOLUTE":
            return None
        sizes = [
            # A picture that hugs its parts is as fixed as its file.
            "FIXED" if child.kind == _GRAPHIC and size == "HUG" else size
            for size in child.sizing or _sizing(inner)
        ]
        merged = [
            outer if outer == "FIXED" and child.kind == _GRAPHIC else _joint_sizing(outer, size)
            for outer, size in zip(_sizing(node), sizes)
        ]
        if None in merged:
            return None
        kept = [
            phrase for phrase in child.phrases
            if not re.match(r"(width|height) (fill|hug|fixed)$", phrase)
        ]
        extra = [
            f"{axis} {value.lower()}"
            for axis, value in zip(("width", "height"), merged)
            if value and value != _usual_sizing(child)
            and (inner.recorded or child.kind != "text")
        ]
        child.sizing = (str(merged[0]), str(merged[1]))
        # Placement is the wrapper's: it is the one its parent lays out.
        child.phrases = [
            *(phrase for phrase in kept if not phrase.startswith("pin ")),
            *extra,
            *(phrase for phrase in line.phrases if phrase.startswith("pin ")),
        ]
        if child.label is None and child.kind != "text":
            child.label = line.label
        return child


# ---- repeated layers ---------------------------------------------------------


@dataclass
class Repeat:
    """Siblings equal to the last one written in full, apart from the position."""

    places: list[tuple[Any, Any]]
    # Every text inside, in order, when one of them differs.
    texts: list[str] | None = None
    # Every node id shown inside, in order, when one of them differs.
    ids: list[str] | None = None

    def text(self) -> str:
        text = f"same as above {place(self.places[0])}"
        text += "".join(f", ({fmt(x)}, {fmt(y)})" for x, y in self.places[1:])
        if self.texts is not None:
            text += f"; texts: {', '.join(self.texts)}"
        if self.ids is not None:
            text += f"; ids: {', '.join(f'`{item}`' for item in self.ids)}"
        return text


def _walk_lines(line: Line) -> Iterable[Line]:
    yield line
    for child in line.children:
        yield from _walk_lines(child)


def repeat_of(first: Line, other: Line) -> Repeat | None:
    """`other` as a repeat of `first`, or None if any value would be lost."""

    if not first.children and first.kind == "text" and first.label != other.label:
        # For a lone text the content is the line.
        return None
    ones, others = list(_walk_lines(first)), list(_walk_lines(other))
    if len(ones) != len(others) or None in (*first.at, *other.at):
        return None
    shift = [_printed(other.at[axis]) - _printed(first.at[axis]) for axis in (0, 1)]
    for one, two in zip(ones, others):
        if (
            one.kind != two.kind
            or one.size != two.size
            or len(one.children) != len(two.children)
            or one.phrases != two.phrases
            or one.warnings != two.warnings
            or one.notes != two.notes
            or one.closing != two.closing
            or (one.kind != "text" and one.label != two.label)
            or (one.export is None) != (two.export is None)
            or (one.shown_id is None) != (two.shown_id is None)
            or None in (*one.at, *two.at)
            or any(
                abs(_printed(one.at[axis]) + shift[axis] - _printed(two.at[axis])) > 0.011
                for axis in (0, 1)
            )
        ):
            return None

    def listed(lines: list[Line]) -> tuple[list[str], list[str]]:
        return (
            [line.label or "" for line in lines if line.kind == "text"],
            [item for line in lines for item in (line.export, line.shown_id) if item],
        )

    texts, ids = zip(listed(ones), listed(others))
    return Repeat(
        places=[other.at],
        texts=texts[1] if texts[0] != texts[1] else None,
        ids=ids[1] if ids[0] != ids[1] else None,
    )


def _printed(value: Any) -> float:
    return float(fmt(value))


def render(lines: list[Line], *, shorten: bool, depth: int = 0) -> list[str]:
    """Markdown list items for these lines and everything under them."""

    pad = "  " * depth
    printed: list[str] = []
    written: Line | None = None
    pending: Repeat | None = None

    def flush() -> None:
        nonlocal pending
        if pending is not None:
            printed.append(f"{pad}- {pending.text()}")
            pending = None

    for line in lines:
        repeat = repeat_of(written, line) if shorten and written else None
        if repeat is not None:
            if pending and pending.texts is pending.ids is repeat.texts is repeat.ids is None:
                pending.places.extend(repeat.places)
            else:
                flush()
                pending = repeat
            continue
        flush()
        written = line
        printed.append(f"{pad}- {line.text()}")
        printed.extend(f"{pad}  - {note}" for note in line.notes)
        printed.extend(f"{pad}  - {detail}" for detail in line.details)
        printed.extend(render(line.children, shorten=shorten, depth=depth + 1))
        printed.extend(f"{pad}  - {note}" for note in line.closing)
    flush()
    return printed


# ---- helpers ----------------------------------------------------------------

_TEXT_NUMBERS = {
    "letterSpacing": 0.0, "paragraphSpacing": 0.0, "paragraphIndent": 0.0, "listSpacing": 0.0,
}
_RANGE_KEYS = VISUAL_STYLE_KEYS | NON_VISUAL_STYLE_KEYS | frozenset(
    {
        "boundVariables", "fills", "fontFamily", "fontSize", "fontWeight",
        "inheritFillStyleId", "inheritTextStyleId", "letterSpacing", "lineHeightPx",
        "textAlignHorizontal", "textCase", "textDecoration",
    }
)


def _plain_value(entry: Any) -> Any:
    """The value of a text property, with every spelling of "none" as None."""

    return (entry or (None,))[0] or None


def _same_value(one: Any, other: Any) -> bool:
    return bool(_plain_value(one) == _plain_value(other))


def _text_phrases(values: dict[str, Any], whole: dict[str, Any] | None = None) -> list[str]:
    """The phrases of a text's style; with `whole`, of what a range changes."""

    def text(key: str, source: dict[str, Any] = values) -> Any:
        return source.get(key, (None, None))[0]

    phrases = []
    font = [text("fontFamily")] if text("fontFamily") else []
    if text("fontWeight"):
        font.append(text("fontWeight") if font or whole is None else f"weight {text('fontWeight')}")
    elif font and whole and text("fontWeight", whole):
        font.append(text("fontWeight", whole))
    if "italic" in values and (text("italic") or whole is not None):
        font.append("italic" if text("italic") else "not italic")
    size, height = text("fontSize"), text("lineHeight")
    if whole is None:
        if size:
            font.append(f"{size}/{height}" if height else size)
    elif size:
        line_height = text("lineHeight", whole)
        font.append(f"size {size}/{line_height}" if line_height else f"size {size}")
    elif height:
        font.append(f"line-height {height}")
    if font:
        names = [f"Figma {text('lineHeightSet')}"] if text("lineHeightSet") else []
        names.extend(
            f"{word} {values[key][1]}"
            for key, word in (
                ("fontFamily", "family"), ("fontWeight", "weight"),
                ("fontSize", "size"), ("lineHeight", "line height"),
            )
            if key in values and values[key][1]
        )
        phrases.append(_named(" ".join(font), ", ".join(names) or None))
    for key, words in (
        ("fontStyle", lambda value: f"font style {quote(value)}" if value else None),
        ("letterSpacing", lambda value: f"tracking {fine(value)}"),
        ("color", lambda value: value),
        ("textDecoration", lambda value: value or "no underline"),
        ("textCase", lambda value: value or "case as typed"),
        ("paragraphSpacing", lambda value: f"paragraph spacing {fmt(value)}"),
        ("paragraphIndent", lambda value: f"first-line indent {fmt(value)}"),
        ("listSpacing", lambda value: f"list spacing {fmt(value)}"),
        ("hyperlink", lambda value: f"link {value}" if value else "no link"),
        ("opentypeFlags", lambda value: f"font features {value or 'off'}"),
        ("fontVariations", lambda value: f"font variations {value or 'off'}"),
        ("fontVariant", lambda value: f"font variant {value or 'normal'}"),
        ("leadingTrim", lambda value: f"leading trim {value or 'off'}"),
        ("hangingPunctuation", lambda value: f"{'' if value else 'no '}hanging punctuation"),
        ("hangingList", lambda value: f"{'' if value else 'no '}hanging list markers"),
    ):
        if key in values:
            phrase = words(values[key][0])
            if phrase:
                phrases.append(_named(phrase, values[key][1]))
    return phrases


def _drawn_line_height(
    node: Node, base: dict[str, Any], runs: list[tuple[tuple[int, int], dict[str, Any]]]
) -> tuple[str, str] | None:
    """The line height Figma drew this text with, and its own value, if they differ.

    Figma gives every line a whole number of px: at 22.4, one line makes a box
    of 22 and four make one of 88. CSS keeps the fraction, so each line would
    push what follows 0.4 px further. The box is the proof, so nothing else may
    have a part in its height, and only one line height may fill it with a
    number of lines the text can have. Otherwise Figma's own value stays.
    """

    own = str(_plain_value(base.get("lineHeight")) or "")
    found = re.fullmatch(r"(normal )?\(?(\d+\.\d+)\)?", own)
    source = node.source
    style = source.get("style")
    style = style if isinstance(style, dict) else {}
    resize = style.get("textAutoResize")
    height = node.size[1] if node.size else 0.0
    limits = [number(source.get(key)) for key in ("minHeight", "maxHeight")]
    if (
        not found
        or not base.get("fontSize")
        or resize not in ("HEIGHT", "WIDTH_AND_HEIGHT")
        or _sizing(node)[1] != "HUG"
        or not 0 < height < math.inf
        or any(limit is not None and abs(limit - height) < 0.01 for limit in limits)
    ):
        return None
    characters = str(source.get("characters") or "")
    for values in (base, *(values for _, values in runs)):
        if not _same_value(values.get("lineHeight", base["lineHeight"]), base["lineHeight"]):
            return None
        spaced = "\n" in characters and any(
            _plain_value(values.get(key)) for key in ("paragraphSpacing", "listSpacing")
        )
        if spaced or _plain_value(values.get("leadingTrim")):
            return None
    wraps = resize == "HEIGHT" or source.get("maxWidth") is not None
    most = number(style.get("maxLines", source.get("maxLines"))) or math.inf
    least = min(len(re.split(r"[\n\u2028\u2029]", characters)), most)

    def fills(line_height: float) -> bool:
        lines = round(height / line_height)
        return abs(lines * line_height - height) < 0.01 and (
            least <= lines <= most if wraps else lines == least
        )

    each = float(found[2])
    near = [
        value for value in (each, math.floor(each), math.ceil(each))
        if value > 0 and abs(value - each) <= 0.5 and fills(value)
    ]
    if len(near) != 1 or near[0] == each:
        return None
    return str(near[0]), f"{found[1] or ''}{found[2]}"


def _line_height_at(
    style: dict[str, Any], values: dict[str, Any], base: dict[str, Any]
) -> str | None:
    """The line height a range gets when only its size is its own.

    Figma stores an inherited line height once, in px for the size of the whole
    text. One in px stays; one relative to the size has to be worked out again.
    """

    size, unit = float(values["fontSize"][0]), style.get("lineHeightUnit")
    if unit == "FONT_SIZE_%":
        share = number(style.get("lineHeightPercentFontSize"))
        return fmt(share * size / 100) if share is not None else None
    if unit == "INTRINSIC_%":
        height, whole = number(style.get("lineHeightPx")), number(style.get("fontSize"))
        family = values.get("fontFamily", base.get("fontFamily"))
        if height is None or not whole or not _same_value(family, base.get("fontFamily")):
            return "normal"
        return f"normal ({fmt(height * size / whole)})"
    return None


def _units(text: str, start: int, end: int) -> str:
    """A slice counted the way Figma counts, in UTF-16 units."""

    data = text.encode("utf-16-le", "surrogatepass")
    return data[start * 2 : end * 2].decode("utf-16-le", "replace")


def _distinct(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))


def _ranges(rows: list[int]) -> str:
    parts: list[list[int]] = []
    for row in rows:
        if parts and parts[-1][1] == row - 1:
            parts[-1][1] = row
        else:
            parts.append([row, row])
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in parts)


def _camel(words: str) -> str:
    first, *rest = words.lower().split("_")
    return first + "".join(word.title() for word in rest)


def _details(node: Node) -> list[str]:
    """Every property of a layer, at its default or not."""

    return [
        f"{key}: "
        + (quote(value) if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
        for key, value in sorted(node.held.items())
    ]


def _without(value: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key not in keys}


def _short_paint(paint: dict[str, Any]) -> dict[str, Any]:
    return _without(paint, "boundVariables", "visible", "blendMode")


def _paints(source: dict[str, Any], key: str) -> list[tuple[int, dict[str, Any]]]:
    """Paints that leave a mark, bottom first, with their index in Figma's list."""

    paints = source.get(key)
    if key == "fills" and paints is None:
        # Payloads from before `fills` carry the paint under older names.
        paints = source.get("background")
        if not paints and isinstance(source.get("backgroundColor"), dict):
            paints = [{"type": "SOLID", "color": source["backgroundColor"]}]
    return [(index, paint) for index, paint in visible_paints(paints) if _leaves_a_mark(paint)]


def _area_fills(source: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    """The fills a vector gives to single areas of its outline, with their paths."""

    table = source.get("fillOverrideTable")
    if not isinstance(table, dict):
        return []
    return [
        (f"fillOverrideTable.{index}.fills", item["fills"])
        for index, item in table.items()
        if isinstance(item, dict) and isinstance(item.get("fills"), list)
    ]


def _leaves_a_mark(paint: dict[str, Any]) -> bool:
    opacity = paint_opacity(paint)
    if opacity <= 0:
        return False
    if paint.get("type") == "SOLID":
        return color_alpha(paint.get("color"), opacity) > 0
    stops = paint.get("gradientStops")
    if isinstance(stops, list) and stops:
        return any(
            not isinstance(stop, dict) or color_alpha(stop.get("color"), opacity) > 0
            for stop in stops
        )
    return True


def _stroke_widths(source: dict[str, Any]) -> dict[str, float]:
    """Width per side of a stroke that shows, or {} when none does."""

    if not _paints(source, "strokes"):
        return {}
    uniform = number(source.get("strokeWeight")) or 0.0
    widths = {side: uniform for side in ("top", "right", "bottom", "left")}
    individual = source.get("individualStrokeWeights")
    if isinstance(individual, dict):
        for side in widths:
            value = number(individual.get(side))
            widths[side] = uniform if value is None else value
    return widths if any(widths.values()) else {}


def _drawn_effects(node: Node) -> list[tuple[int, dict[str, Any]]]:
    return [
        (index, effect)
        for index, effect in visible_paints(node.source.get("effects"))
        if effect.get("type") not in ("DROP_SHADOW", "INNER_SHADOW")
        or color_alpha(effect.get("color")) > 0
    ]


def _stacked(texts: list[str]) -> str:
    """Paints over each other, the one on top first."""

    if len(texts) == 1:
        return texts[0]
    return ", ".join(
        f"{'below' if index else 'top'} {text}" for index, text in enumerate(texts)
    )


def _dashes(source: dict[str, Any]) -> str:
    dashes = source.get("strokeDashes")
    if not isinstance(dashes, list) or not dashes:
        return "solid"
    return f"dashed ({' '.join(fmt(number(value) or 0.0) for value in dashes)})"


def _is_straight_line(node: Node) -> bool:
    if node.type not in ("LINE", "VECTOR") or not _stroke_widths(node.source):
        return False
    width, height = node.size or (node.rect[2], node.rect[3])
    if width is None or height is None or (node.type == "VECTOR" and min(width, height) > 0.01):
        return False
    # An arrowhead is an outline, which only the exported file has.
    return node.source.get("strokeCap") in (None, "NONE", "ROUND", "SQUARE")


def _looks_unturned(node: Node) -> bool:
    """An unbroken line of one color that stands or lies: its upright box says all of it."""

    return (
        not node.matrix
        and not node.source.get("strokeDashes")
        and None not in node.rect
        and min(node.rect[2:]) <= 0.01  # type: ignore[type-var]
        and all(paint.get("type") == "SOLID" for _, paint in _paints(node.source, "strokes"))
    )


def _arc(node: Node) -> tuple[float, float, float]:
    """Start and end in radians, and the hole as a share of the radius."""

    arc = node.source.get("arcData")
    arc = arc if isinstance(arc, dict) else {}
    end = number(arc.get("endingAngle"))
    return (
        number(arc.get("startingAngle")) or 0.0,
        2 * math.pi if end is None else end,
        number(arc.get("innerRadius")) or 0.0,
    )


def _stretches_alone(node: Node, child: Node) -> bool:
    """A frame that fills its parent around a drawing of its size that does not follow."""

    constraints = child.source.get("constraints")
    constraints = constraints if isinstance(constraints, dict) else {}
    return _same_box(node, child) and any(
        outer == "FILL" != inner
        and constraints.get(axis) not in ("SCALE", "LEFT_RIGHT", "TOP_BOTTOM")
        for outer, inner, axis in zip(_sizing(node), _sizing(child), ("horizontal", "vertical"))
    )


def _is_cut(node: Node) -> bool:
    """Whether a parent that clips ends before the layer's box does."""

    x, y, width, height = node.rect
    holder = node.parent
    while holder is not None:
        if holder.source.get("clipsContent") is True and None not in holder.rect:
            left, top, wide, high = holder.rect
            if (
                x < left - 0.5 or y < top - 0.5
                or x + width > left + wide + 0.5 or y + height > top + high + 0.5
            ):
                return True
            # Or the corner of the box lies outside the round corner of the parent.
            for index, radius in enumerate(corner_radii(holder.source)):
                radius = min(radius, wide / 2, high / 2)
                right, bottom = index in (1, 2), index in (2, 3)
                across = left + wide - x - width if right else x - left
                down = top + high - y - height if bottom else y - top
                if max(across, down) < radius and (
                    math.hypot(radius - across, radius - down) > radius + 0.5
                ):
                    return True
        holder = holder.parent
    return False


def _is_arc(node: Node) -> bool:
    start, end, hole = _arc(node)
    return abs(abs(end - start) - 2 * math.pi) > 1e-4 or bool(hole)


def _has_image(node: Node) -> bool:
    return any(
        is_picture(paint)
        for key in ("fills", "strokes")
        for _, paint in _paints(node.source, key)
    )


def _corners(path: str) -> list[tuple[float, float]] | None:
    """The points of an outline of absolute commands, control points included."""

    if re.search(r"[^MLHVCQZ\d\s,.eE+-]", path):
        return None
    x = y = 0.0
    found = []
    for command, rest in re.findall(r"([MLHVCQZ])([^MLHVCQZ]*)", path):
        values = [float(item) for item in re.findall(r"[-+]?(?:\d*\.)?\d+(?:[eE][-+]?\d+)?", rest)]
        step = 1 if command in "HV" else 2
        for index in range(0, len(values) - step + 1, step):
            if command == "H":
                x = values[index]
            elif command == "V":
                y = values[index]
            else:
                x, y = values[index : index + 2]
            found.append((x, y))
    return found


def _is_box(path: str, size: tuple[float, float] | None) -> bool:
    """Whether an outline is nothing but the four edges of the layer's box."""

    points = None if re.search(r"[CQ]|M.*M|Z.*[^Z\s]", path) else _corners(path)
    if not points or size is None:
        return False
    corners: list[tuple[int, ...]] = []
    for point in points:
        near = [
            [side for side, at in enumerate((0.0, length)) if abs(value - at) <= 0.01]
            for value, length in zip(point, size)
        ]
        if not all(near):
            return False
        corner = tuple(sides[0] for sides in near)
        if not corners or corner != corners[-1]:
            corners.append(corner)
    if len(corners) > 1 and corners[0] == corners[-1]:
        corners.pop()
    # Once around: every step, the closing one too, runs along an edge.
    return len(corners) == len(set(corners)) == 4 and all(
        one[0] == other[0] or one[1] == other[1]
        for one, other in zip(corners, corners[1:] + corners[:1])
    )


def _one_path(paths: list[tuple[str, Any]]) -> str | None:
    """Several outlines as one CSS `path()`, or None if that could fill other areas."""

    boxes = []
    for path, _ in paths:
        points = _corners(path)
        if not points:
            if len(paths) == 1:
                break
            return None
        across, down = zip(*points)
        boxes.append((min(across), min(down), max(across), max(down)))
    apart = all(
        one[2] <= other[0] or other[2] <= one[0] or one[3] <= other[1] or other[3] <= one[1]
        for index, one in enumerate(boxes)
        for other in boxes[index + 1 :]
    )
    rules = {rule for _, rule in paths}
    if not apart or len(rules) != 1:
        return None
    rule = "evenodd, " if rules == {"EVENODD"} else ""
    return f"path({rule}{quote(''.join(path for path, _ in paths))})"

def _painted(node: Node) -> list[Node]:
    """The layers whose own paint ends up in a drawing."""

    found = [node]
    if node.type != "BOOLEAN_OPERATION":
        clipped = node.source.get("renderBox", "") is None
        for child in node.drawn_children:
            # Figma says a part paints nothing also when a parent scrolled the
            # whole drawing out of view; then every part still counts.
            if clipped or child.source.get("renderBox", "") is not None:
                found.extend(_painted(child))
    return found


def _is_screen(node: Node) -> bool:
    """Whether a layer is a frame of the canvas, and not just an icon on it."""

    if node.type in ("SECTION", "CANVAS"):
        return True
    on_canvas = node.parent is None or node.parent.type in ("SECTION", "CANVAS")
    size = node.rect[2:]
    # A group or a component on the canvas is a thing for a screen, not a screen.
    return on_canvas and node.type == "FRAME" and (None in size or max(size) > ICON_SIDE)


def _touches(node: Node, drawing: list[Node]) -> bool:
    """Whether a layer overlaps the area the parts of a drawing cover."""

    rects = [item.rect for item in drawing if None not in item.rect]
    if None in node.rect or not rects:
        return True
    x, y, width, height = node.rect
    return (
        x < max(left + wide for left, _, wide, _ in rects)
        and y < max(top + high for _, top, _, high in rects)
        and x + width > min(left for left, *_ in rects)
        and y + height > min(top for _, top, *_ in rects)
    )


def _leaves(node: Node) -> list[Node]:
    if node.type in OUTLINED or not node.drawn_children:
        return [node]
    own = [node] if _paints(node.source, "fills") or _stroke_widths(node.source) else []
    return own + [leaf for child in node.drawn_children for leaf in _leaves(child)]


_DRAWING_KEYS = (
    "arcData", "blendMode", "booleanOperation", "cornerRadius", "effects", "fillAreas",
    "fillOverrideTable", "fills", "individualStrokeWeights", "opacity", "rectangleCornerRadii", "rotation",
    "strokeAlign", "strokeCap", "strokeDashes", "strokeJoin", "strokeWeight", "strokes",
)


def _drawing(node: Node) -> Any:
    """What makes two exported files the same file.

    Inside an instance the last part of an id is the layer's id in its own
    component, and an instance cannot change an outline. Anywhere else two
    vectors of equal size and color may still be different shapes, so only
    their whole id identifies them.
    """

    if node.type == "INSTANCE" and node.source.get("componentId"):
        identity = f"component {node.source['componentId']}"
    else:
        identity = node.id.rsplit(";", 1)[-1]
    x, y = node.rect[0] or 0, node.rect[1] or 0
    return (
        identity,
        node.type,
        fmt(node.rect[2] or 0),
        fmt(node.rect[3] or 0),
        json.dumps(
            {
                key: node.source.get(key)
                for key in _DRAWING_KEYS
            },
            sort_keys=True,
        ),
        tuple(
            (_drawing(child), fmt((child.rect[0] or 0) - x, 1), fmt((child.rect[1] or 0) - y, 1))
            for child in node.drawn_children
        ),
    )


def _sizing(node: Node) -> tuple[str, str]:
    """FIXED, HUG or FILL for width and height."""

    return _side_sizing(node, horizontal=True), _side_sizing(node, horizontal=False)


def _side_sizing(node: Node, *, horizontal: bool) -> str:
    source, parent = node.source, node.parent
    said = source.get("layoutSizingHorizontal" if horizontal else "layoutSizingVertical")
    if said in ("FIXED", "HUG", "FILL"):
        return str(said)
    # Older payloads say it in the terms of the main and the cross axis.
    if node.in_flow and parent is not None:
        along = (parent.source.get("layoutMode") == "HORIZONTAL") == horizontal
        grows = number(source.get("layoutGrow")) == 1
        if grows if along else source.get("layoutAlign") == "STRETCH":
            return "FILL"
    mode = source.get("layoutMode")
    if mode in ("HORIZONTAL", "VERTICAL") and "layoutSizingHorizontal" not in source:
        primary = (mode == "HORIZONTAL") == horizontal
        key = "primaryAxisSizingMode" if primary else "counterAxisSizingMode"
        return "HUG" if source.get(key, "AUTO") == "AUTO" and node.drawn_children else "FIXED"
    if node.type == "TEXT":
        resize = (source.get("style") or {}).get("textAutoResize")
        if resize == "WIDTH_AND_HEIGHT" or (resize == "HEIGHT" and not horizontal):
            return "HUG"
    return "FIXED"


def _usual_sizing(line: Line) -> str:
    """The sizing that goes without saying: a box is fixed, a text hugs."""

    return "HUG" if line.kind == "text" else "FIXED"


def _ratio(source: dict[str, Any]) -> tuple[float, float] | bool:
    """The proportions the layer keeps when it is resized; True if they are its own."""

    ratio = source.get("targetAspectRatio")
    if isinstance(ratio, dict):
        width, height = number(ratio.get("x")), number(ratio.get("y"))
        if width and height:
            return width, height
    return source.get("preserveRatio") is True


def _locked(ratio: tuple[float, float] | bool, size: tuple[float, float] | None) -> str:
    text = "aspect ratio locked"
    if isinstance(ratio, tuple) and not (
        size and math.isclose(ratio[0] * size[1], ratio[1] * size[0], rel_tol=0.005)
    ):
        text += f" to {fmt(ratio[0])}:{fmt(ratio[1])}"
    return text


def _joint_sizing(outer: str, inner: str) -> str | None:
    """The sizing of a wrapper and its only child read as one box."""

    if outer == inner or inner == "FILL":
        return outer
    return inner if outer == "HUG" else None


def _pins(node: Node) -> str:
    """What the layer keeps its distance from when the parent is resized."""

    holder = node.parent
    while holder is not None and holder.type == "GROUP":
        if holder.in_flow:
            return ""
        holder = holder.parent
    absolute = node.source.get("layoutPositioning") == "ABSOLUTE"
    if holder is None or (holder.auto_layout and not absolute):
        return ""
    constraints = node.source.get("constraints")
    if not isinstance(constraints, dict):
        return ""
    found = [_PIN[axis].get(constraints.get(axis)) for axis in ("horizontal", "vertical")]
    if found == ["scale x", "scale y"]:
        return "scale"
    return ", ".join(item for item in found if item)


def _scroll_behavior(node: Node) -> str | None:
    """Only where something scrolls: in the screen itself or a scrolling frame."""

    parent = node.parent
    if parent is None or (
        parent.parent is not None
        and parent.source.get("overflowDirection") in (None, "NONE")
    ):
        return None
    behavior = node.source.get("scrollBehavior")
    if behavior == "FIXED" or node.source.get("isFixed") is True:
        return "stays in place while the screen scrolls"
    if behavior not in (None, "SCROLLS"):
        return f"scroll behavior {str(behavior).lower().replace('_', ' ')}"
    return None


def _same_box(one: Node, other: Node) -> bool:
    return None not in (*one.rect, *other.rect) and all(
        abs(a - b) <= 0.01 for a, b in zip(one.rect, other.rect)
    )


def _has_spacing(node: Node) -> bool:
    keys = (
        "itemSpacing", "counterAxisSpacing",
        "paddingTop", "paddingRight", "paddingBottom", "paddingLeft",
    )
    return any(
        number(item.source.get(key)) for item in node.walk() if item.auto_layout for key in keys
    )


def _see_through(node: Node) -> bool:
    return not any(
        paint.get("type") == "SOLID" and color_alpha(paint.get("color"), paint_opacity(paint)) >= 1
        for _, paint in _paints(node.source, "fills")
    )


def _half_turn(degrees: float) -> float:
    """The same angle between -180 and 180."""

    turned = (degrees + 180) % 360 - 180
    return 180.0 if math.isclose(turned, -180) else turned


def _crop(matrix: Any) -> str | None:
    """Which part of the image fills the box, or None if it is also turned."""

    try:
        (a, b, x), (c, d, y) = ([float(value) for value in row] for row in matrix)
    except (TypeError, ValueError):
        return "stretched to the box" if matrix is None else None
    if abs(b) > 1e-5 or abs(c) > 1e-5 or a <= 0 or d <= 0:
        return None
    if max(abs(a - 1), abs(d - 1), abs(x), abs(y)) < 1e-5:
        return "stretched to the box"
    return (
        f"crop (x {fmt(x * 100)}%–{fmt((x + a) * 100)}%, "
        f"y {fmt(y * 100)}%–{fmt((y + d) * 100)}% of the image fill the box)"
    )


def _clip_shows(node: Node) -> bool:
    """Whether clipping this layer cuts anything, as designed."""

    if None in node.rect or not node.drawn_children:
        return False
    if any(corner_radii(node.source)) or node.type == "ELLIPSE":
        return True
    x, y, width, height = node.rect

    def sticks_out(item: Node) -> bool:
        if None in item.rect:
            return False
        left, top, right, bottom = _reach(item)
        own = item.rect
        if (
            own[0] - left < x - 0.01
            or own[1] - top < y - 0.01
            or own[0] + own[2] + right > x + width + 0.01
            or own[1] + own[3] + bottom > y + height + 0.01
        ):
            return True
        return item.source.get("clipsContent") is not True and any(
            sticks_out(child) for child in item.drawn_children
        )

    return any(sticks_out(child) for child in node.drawn_children)


def _reach(node: Node) -> tuple[float, float, float, float]:
    """How far strokes and shadows go past the box: left, top, right, bottom."""

    widths = _stroke_widths(node.source)
    share = {"OUTSIDE": 1.0, "CENTER": 0.5}.get(str(node.source.get("strokeAlign")), 0.0)
    reach = [max(widths.values(), default=0.0) * share] * 4
    for _, effect in _drawn_effects(node):
        if effect.get("type") == "LAYER_BLUR":
            reach = [side + (number(effect.get("radius")) or 0.0) for side in reach]
        if effect.get("type") != "DROP_SHADOW":
            continue
        blur = (number(effect.get("radius")) or 0.0) + (number(effect.get("spread")) or 0.0)
        offset = effect.get("offset") if isinstance(effect.get("offset"), dict) else {}
        x, y = number(offset.get("x")) or 0.0, number(offset.get("y")) or 0.0
        reach = [
            max(reach[0], blur - x), max(reach[1], blur - y),
            max(reach[2], blur + x), max(reach[3], blur + y),
        ]
    return tuple(reach)  # type: ignore[return-value]
