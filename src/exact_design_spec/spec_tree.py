"""The layers of a compiled screen, as the spec reads them.

The gated contract flattens a screen into compiled CSS. A spec needs what Figma
said instead: the bundle keeps that on each element (`figma`, written by
`spec_source`), and `build_tree` puts the elements back into their tree, with
the rotation and the variables of each one worked out. `spec_lines` turns the
tree into text. No gate reads any of this.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterable

from .css_values import css_color, fine, fmt, paint_opacity, unrotated_size
from .figma_values import number
from .spec_properties import NON_VISUAL_KEYS, OUTLINE_KEYS, variable_aliases, visible_paints


CORNERS = ("TOP_LEFT", "TOP_RIGHT", "BOTTOM_RIGHT", "BOTTOM_LEFT")
# Layers whose form is a path and not their box.
OUTLINED = frozenset({"VECTOR", "BOOLEAN_OPERATION", "STAR", "REGULAR_POLYGON"})


# ---- what each node keeps for the spec ---------------------------------------

# Metadata the lines need although it paints nothing by itself.
_KEPT_METADATA = frozenset({"componentId", "uniformScaleFactor"})
_DROPPED_KEYS = (
    (NON_VISUAL_KEYS - _KEPT_METADATA)
    | OUTLINE_KEYS
    | {"id", "name", "children", "absoluteBoundingBox"}
)


def spec_source(node: dict[str, Any], root_box: Any) -> dict[str, Any]:
    """A node's own Figma properties, verbatim, for the bundle.

    Left out: its children, metadata, and vector outlines, which are most of a
    file. The exported picture has those. `outline` keeps the one of a layer
    filled with an image, which is not among the graphics to export; null means
    the evidence has none. `renderBox` is what Figma paints for the node, moved
    to screen coordinates; null means it paints nothing. `fillAreas` says which
    entry of `fillOverrideTable` paints each area.
    """

    source = {key: value for key, value in node.items() if key not in _DROPPED_KEYS}
    if "fills" in source:
        # Figma repeats a frame's fills under these two older names.
        source.pop("background", None)
        source.pop("backgroundColor", None)
    if "fillOverrideTable" in source:
        areas = node.get("fillGeometry")
        source["fillAreas"] = [
            area.get("overrideID") for area in areas if isinstance(area, dict)
        ] if isinstance(areas, list) else None
    if node.get("type") in OUTLINED and any(
        is_picture(paint)
        for key in ("fills", "strokes")
        for _, paint in visible_paints(node.get(key))
    ):
        paths = node.get("fillGeometry")
        source["outline"] = [
            {"path": item.get("path"), "windingRule": item.get("windingRule")}
            for item in paths
            if isinstance(item, dict)
        ] if isinstance(paths, list) else None
    painted = node.get("absoluteRenderBounds", "")
    if painted is None or isinstance(painted, dict):
        source["renderBox"] = _relative_box(painted, root_box)
    return source


def is_picture(paint: dict[str, Any]) -> bool:
    """A paint that is neither a color nor a gradient: an image, a video, a pattern."""

    return paint.get("type") != "SOLID" and not paint.get("gradientStops")


def _relative_box(box: Any, root_box: Any) -> dict[str, float] | None:
    if not isinstance(box, dict) or not isinstance(root_box, dict):
        return None
    values = {key: number(box.get(key)) for key in ("x", "y", "width", "height")}
    if any(value is None for value in values.values()):
        return None
    for key in ("x", "y"):
        values[key] -= number(root_box.get(key)) or 0.0  # type: ignore[operator]
    return {key: round(value, 4) for key, value in values.items()}  # type: ignore[arg-type]


# ---- the tree ---------------------------------------------------------------


@dataclass
class Node:
    """One layer with its place in the tree."""

    id: str
    name: Any
    type: str
    source: dict[str, Any]
    rect: tuple[Any, Any, Any, Any]
    # What the bundle holds for the layer: its Figma properties, or the
    # compiled style where an older bundle has no more than that.
    held: dict[str, Any]
    # "drawn", "hidden" (switched off), "mask" (a leaf that only clips) or
    # "operand" (an input of a boolean shape).
    state: str
    parent: "Node | None" = None
    children: list["Node"] = field(default_factory=list)
    # Clockwise degrees against the screen, ancestors included.
    turned: float = 0.0
    own_turn: float = 0.0
    matrix: str | None = None
    copy: dict[str, Any] = field(default_factory=dict)
    unreadable: bool = False

    @property
    def drawn_children(self) -> list["Node"]:
        return [child for child in self.children if child.state == "drawn"]

    @property
    def recorded(self) -> bool:
        """Whether `source` is what Figma said, and not read back from CSS."""

        return self.held is self.source

    @property
    def auto_layout(self) -> bool:
        return self.source.get("layoutMode") not in (None, "NONE")

    @property
    def in_flow(self) -> bool:
        """Takes part in its parent's auto layout."""

        return bool(
            self.parent
            and self.parent.auto_layout
            and self.source.get("layoutPositioning") != "ABSOLUTE"
        )

    @property
    def size(self) -> tuple[float, float] | None:
        """The node's own size, before rotation."""

        own = self.source.get("size")
        if isinstance(own, dict):
            width, height = number(own.get("x")), number(own.get("y"))
            if width is not None and height is not None:
                return width, height
        width, height = self.rect[2], self.rect[3]
        if width is None or height is None:
            return None
        return unrotated_size(width, height, self.turned)

    def walk(self) -> Iterable["Node"]:
        yield self
        for child in self.children:
            yield from child.walk()


def build_tree(
    screen: dict[str, Any], copy: list[dict[str, Any]], unreadable: Iterable[str]
) -> list[Node]:
    """The screen's elements as a tree, roots first.

    An element whose parent the screen does not contain is a root rather than
    being dropped: a subtree collected without its container is still design.
    """

    texts: dict[str, dict[str, Any]] = {}
    for entry in copy:
        texts.setdefault(entry["nodeId"], {}).setdefault(
            entry.get("property", "textContent"), entry.get("value")
        )
    unread = set(unreadable)
    nodes: dict[str, Node] = {}
    elements = [
        element
        for element in screen.get("elements", [])
        if isinstance(element, dict) and element.get("nodeId")
    ]
    for element in elements:
        node_id = element["nodeId"]
        source = element.get("figma")
        kind = str(element.get("figmaType") or element.get("type") or "").upper()
        rect = element.get("rect")
        rect = rect if isinstance(rect, dict) else {}
        hidden = bool(element.get("effectiveHidden", element.get("hidden")))
        reason = element.get("hiddenReason")
        nodes[node_id] = Node(
            id=node_id,
            name=element.get("name"),
            type=kind.replace("-", "_"),
            source=source if isinstance(source, dict) else source_from_style(element),
            held=source if isinstance(source, dict) else {
                **(element.get("style") or {}), **(element.get("hiddenStyle") or {})
            },
            rect=(rect.get("x"), rect.get("y"), rect.get("width"), rect.get("height")),
            state={"mask": "mask", "boolean-operand": "operand"}.get(
                str(reason), "hidden" if hidden else "drawn"
            ),
            copy=texts.get(node_id, {}),
            unreadable=node_id in unread,
        )
    roots = []
    for element in elements:
        node = nodes[element["nodeId"]]
        parent = nodes.get(str(element.get("parentNodeId")))
        if parent is None or parent is node:
            roots.append(node)
        else:
            node.parent = parent
            parent.children.append(node)
    for root in roots:
        for node in root.walk():
            _read_rotation(node)
    return roots


_STYLE_PATHS = {
    "backgroundColor": "fills", "color": "fills", "borderColor": "strokes",
    "borderRadius": "cornerRadius", "borderWidth": "strokeWeight",
    "rowGap": "itemSpacing", "columnGap": "itemSpacing",
    **{
        key: key
        for key in (
            "fontFamily", "fontSize", "fontWeight", "letterSpacing", "lineHeight", "opacity",
            "paddingTop", "paddingRight", "paddingBottom", "paddingLeft",
        )
    },
}


# What `source_from_style` reads back. Any other compiled value is shown raw.
READ_STYLE_KEYS = frozenset(_STYLE_PATHS) | frozenset(
    {
        "boxShadow", "textAlign", "textDecorationLine", "textShadow", "textTransform",
        *(f"border{side}Width" for side in ("Top", "Right", "Bottom", "Left")),
        *(
            f"border{corner}Radius"
            for corner in ("TopLeft", "TopRight", "BottomRight", "BottomLeft")
        ),
    }
)


def style_variables(element: dict[str, Any]) -> dict[str, str]:
    """Variable id per compiled CSS property; a made-up one when only the name is known."""

    names = element.get("resolvedTokens") or {}
    ids = element.get("tokenBindings") or {}
    return {key: str(ids.get(key) or f"name:{names[key]}") for key in {**ids, **names}}


def source_from_style(element: dict[str, Any]) -> dict[str, Any]:
    """Figma-shaped properties for an element that has only compiled CSS.

    MCP captures and bundles from before 1.0 carry no Figma properties. Their
    `style` says the same things in CSS names, so it is read back rather than
    given a second renderer.
    """

    style = {**(element.get("style") or {}), **(element.get("hiddenStyle") or {})}
    style = {key: value for key, value in style.items() if value is not None}
    is_text = str(element.get("figmaType") or element.get("type")).upper() == "TEXT"
    source: dict[str, Any] = {}

    def solid(value: Any) -> dict[str, Any] | None:
        digits = str(value).lstrip("#")
        if len(digits) in (3, 4):
            digits = "".join(digit * 2 for digit in digits)
        try:
            channels = [
                int(digits[index : index + 2], 16) / 255 for index in range(0, len(digits), 2)
            ]
        except ValueError:
            return None
        if len(channels) not in (3, 4):
            return None
        return {"type": "SOLID", "color": dict(zip("rgba", [*channels, 1.0][:4]))}

    fill = solid(style.get("color" if is_text else "backgroundColor"))
    if fill:
        source["fills"] = [fill]
    if is_text:
        size = number(style.get("fontSize"))
        ratio = number(style.get("lineHeight"))
        text = {
            key: style[key]
            for key in ("fontFamily", "fontWeight", "fontSize", "letterSpacing")
            if key in style
        }
        if size and ratio:
            text["lineHeightPx"] = size * ratio
        for key, name, words in (
            (
                "textTransform", "textCase",
                {"uppercase": "UPPER", "lowercase": "LOWER", "capitalize": "TITLE"},
            ),
            (
                "textDecorationLine", "textDecoration",
                {"underline": "UNDERLINE", "line-through": "STRIKETHROUGH"},
            ),
            (
                "textAlign", "textAlignHorizontal",
                {"center": "CENTER", "right": "RIGHT", "justify": "JUSTIFIED"},
            ),
        ):
            if style.get(key) in words:
                text[name] = words[style[key]]
        source["style"] = text
    corners = [
        style.get(f"border{corner}Radius", style.get("borderRadius"))
        for corner in ("TopLeft", "TopRight", "BottomRight", "BottomLeft")
    ]
    if any(corners):
        source["rectangleCornerRadii"] = [corner or 0 for corner in corners]
    stroke = solid(style.get("borderColor"))
    widths = {
        side: style.get(f"border{side.title()}Width", style.get("borderWidth")) or 0
        for side in ("top", "right", "bottom", "left")
    }
    if stroke:
        source["strokes"] = [stroke]
        source["individualStrokeWeights"] = widths
        source["strokeAlign"] = "INSIDE"
    for side in ("Top", "Right", "Bottom", "Left"):
        if style.get(f"padding{side}"):
            source[f"padding{side}"] = style[f"padding{side}"]
            source.setdefault("layoutMode", "HORIZONTAL")
    for key, mode in (("rowGap", "VERTICAL"), ("columnGap", "HORIZONTAL")):
        if style.get(key):
            source.update(layoutMode=mode, itemSpacing=style[key])
    if "opacity" in style:
        source["opacity"] = style["opacity"]
    bound = {
        _STYLE_PATHS[key]: {"type": "VARIABLE_ALIAS", "id": variable_id}
        for key, variable_id in style_variables(element).items()
        if key in _STYLE_PATHS
    }
    for key in ("fills", "strokes"):
        if key in bound:
            bound[key] = [bound[key]]  # type: ignore[assignment]
    if bound:
        source["boundVariables"] = bound
    effects = []
    for shadow in style.get("boxShadow") or style.get("textShadow") or []:
        color = solid(shadow.get("color")) if isinstance(shadow, dict) else None
        if color:
            effects.append(
                {
                    "type": "INNER_SHADOW" if shadow.get("inset") else "DROP_SHADOW",
                    "color": color["color"],
                    "offset": {"x": shadow.get("offsetX"), "y": shadow.get("offsetY")},
                    "radius": shadow.get("blurRadius"),
                    "spread": shadow.get("spreadRadius"),
                }
            )
    if effects:
        source["effects"] = effects
    return source


def _read_rotation(node: Node) -> None:
    """Clockwise degrees, from the matrix when there is one.

    Without one there is only `rotation`: radians against the parent, in the
    direction of CSS. (Figma's plugin API counts the other way round.)
    """

    inherited = node.parent.turned if node.parent else 0.0
    matrix = node.source.get("relativeTransform")
    linear = None
    if isinstance(matrix, list) and len(matrix) == 2:
        try:
            linear = [float(matrix[row][column]) for row in (0, 1) for column in (0, 1)]
        except (IndexError, TypeError, ValueError):
            linear = None
    if linear is not None:
        a, c, b, d = linear
        node.own_turn = math.degrees(math.atan2(b, a))
        if abs(a - d) > 1e-5 or abs(b + c) > 1e-5 or abs(a * d - b * c - 1) > 1e-4:
            node.matrix = f"matrix({fine(a)}, {fine(b)}, {fine(c)}, {fine(d)}, 0, 0)"
    else:
        radians = number(node.source.get("rotation")) or 0.0
        if abs(radians) <= 2 * math.pi + 1e-6:
            node.own_turn = math.degrees(radians)
    if abs(node.own_turn) < 1e-4:
        node.own_turn = 0.0
    node.turned = inherited + node.own_turn


# ---- variables --------------------------------------------------------------

_VARIABLE_KINDS = (
    (r"^(fills|textRangeFills|styleOverrideTable\.\w+\.fills)\b", "fill color"),
    (r"^strokes\b", "border color"),
    (r"^effects\[\d+\](\.color)?$", "shadow color"),
    (r"^effects\[\d+\]\.", "shadow size"),
    (r"^padding", "padding"),
    (r"Spacing$|^grid\w+Gap$", "gap"),
    (r"Radi(us|i)\b", "radius"),
    (r"^(individualStrokeWeights\b|strokeWeight|stroke\w+Weight)", "border width"),
    (r"^size\.x$|^width$", "width"),
    (r"^size\.y$|^height$", "height"),
)


def variable_kind(path: str) -> str:
    bare = re.sub(r"\[\d+\]$", "", path.split(".")[-1])
    for pattern, kind in _VARIABLE_KINDS:
        if re.search(pattern, path) or re.search(pattern, bare):
            return kind
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", bare).lower()


_LISTED_TWICE = frozenset({"fills", "strokes", "effects", "textRangeFills"})


def _holder(path: str) -> str:
    """Which of the node's lists repeats the variable at this path."""

    if path.startswith("styleOverrideTable"):
        return "textRangeFills" if ".fills" in path else path
    return path.split("[")[0]


class Bindings:
    """The variables bound on one node, by the exact value each one sets.

    Figma writes a color's variable on the paint, and lists the same ids again
    on the node without saying which paint they belong to. The paint wins; the
    node's list counts only where the paints are silent.
    """

    def __init__(self, source: dict[str, Any], names: dict[str, str]) -> None:
        self._names = names
        own = source.get("boundVariables")
        listed = variable_aliases({"boundVariables": own})
        self.ids = dict(variable_aliases({**source, "boundVariables": None}))
        painted = {_holder(path) for path in self.ids}
        for path, variable_id in listed:
            if _holder(path) in _LISTED_TWICE:
                if _holder(path) not in painted:
                    self.ids[path] = variable_id
            else:
                # Text properties come as a list with one entry.
                self.ids[re.sub(r"\[0\]$", "", path)] = variable_id

    def name(self, *paths: str) -> str | None:
        for path in paths:
            if path in self.ids:
                return self._names.get(self.ids[path])
        return None


def bound_value(source: dict[str, Any], path: str) -> str | None:
    """The value a bound path sets, formatted as the lines print it."""

    override = re.match(r"styleOverrideTable\.(\w+)\.(.+)", path)
    if override:
        entry = (source.get("styleOverrideTable") or {}).get(override[1])
        if not isinstance(entry, dict):
            return None
        return bound_value({**entry, "style": entry}, override[2])
    corner = re.fullmatch(r"rectangleCornerRadii\.RECTANGLE_(\w+)_CORNER_RADIUS", path)
    if corner:
        return fmt(dict(zip(CORNERS, corner_radii(source))).get(corner[1], 0.0))
    side = re.fullmatch(r"individualStrokeWeights\.BORDER_(\w+)_WEIGHT", path)
    if side:
        weights = source.get("individualStrokeWeights")
        value = weights.get(side[1].lower()) if isinstance(weights, dict) else None
        return scalar(source.get("strokeWeight") if value is None else value)
    if path == "lineHeight":
        return scalar((source.get("style") or {}).get("lineHeightPx"))
    paint = re.fullmatch(r"(fills|strokes)\[(\d+)\](?:\.gradientStops\[(\d+)\])?", path)
    effect = re.fullmatch(r"effects\[(\d+)\](?:\.(\w+))?", path)
    try:
        if paint:
            item = source[paint[1]][int(paint[2])]
            holder = item["gradientStops"][int(paint[3])] if paint[3] else item
            return css_color(holder.get("color"), paint_opacity(item))
        if effect:
            item = source["effects"][int(effect[1])]
            if effect[2] in ("offsetX", "offsetY"):
                return scalar(item["offset"][effect[2][-1].lower()])
            return scalar(item.get(effect[2])) if effect[2] else css_color(item.get("color"))
    except (AttributeError, IndexError, KeyError, TypeError):
        return None
    style = source.get("style")
    value = source.get(path, style.get(path) if isinstance(style, dict) else None)
    if value is None and re.search(r"padding|Spacing|Radius", path):
        # Figma leaves these out when they are zero.
        return "0"
    return scalar(value)


def scalar(value: Any) -> str | None:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return fine(value)
    return value if isinstance(value, str) else None


def corner_radii(source: dict[str, Any]) -> list[float]:
    corners = source.get("rectangleCornerRadii")
    if isinstance(corners, list) and len(corners) == 4:
        return [number(value) or 0.0 for value in corners]
    return [number(source.get("cornerRadius")) or 0.0] * 4
