"""What a Figma node sets beyond the gated style contract, for spec.md.

The gates compare a fixed set of style keys. Figma returns many more, and the
compiler used to file all of the rest under one "preserved opaque" heading,
which told a reader that a 27 degree rotation and a plugin's private data were
equally unimportant. This module draws the line:

- the ``NON_VISUAL`` tables are identifiers, authoring metadata, prototype
  wiring and values derived from others. They stay in the evidence, silently.
- the ``VISUAL`` tables change what is painted or how the layout behaves. At
  their default value they stay silent too. Otherwise the spec states the
  value, or, when a short value cannot carry it (an outline, per-range image
  fills, a mask), lists it as not compiled.

Nothing here enters the contract the gates read. Results are stored on the
element under `specProperties`, `textRanges` and `variableBindings`, and on the
screen's accounting under `specGaps`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .figma_values import (
    TEXT_ALIGN_TO_CSS,
    TEXT_CASE_TO_CSS,
    TEXT_DECORATION_TO_CSS,
    number,
    paint_hex,
    rgba_hex,
)
from .util import normalize_number


# ---- node properties --------------------------------------------------------

NON_VISUAL_KEYS = frozenset(
    {
        # derived from values that are compiled or stated
        "absoluteRenderBounds",
        "layoutVersion",
        "uniformScaleFactor",
        # prototype wiring
        "flowStartingPoints",
        "interactions",
        "prototypeBackgrounds",
        "prototypeDevice",
        "prototypeStartNodeID",
        "reactions",
        "transitionDuration",
        "transitionEasing",
        "transitionNodeID",
        # component identity; the resolved values are on the node itself
        "componentId",
        "componentPropertyDefinitions",
        "componentPropertyReferences",
        "componentProperties",
        "componentSetId",
        "description",
        "documentationLinks",
        "exposedInstances",
        "isExposedInstance",
        "key",
        "overrides",
        "publishStatus",
        "remote",
        "styles",
        "variantProperties",
        # authoring, export and plugin metadata
        "devStatus",
        "explicitVariableModes",
        "exportSettings",
        "layoutGrids",
        # keeps the layer from being moved by accident in the editor
        "locked",
        "measurements",
        "pluginData",
        "sharedPluginData",
    }
)

# Vector outlines. Visual, but a spec cannot hold them: the picture is exported.
OUTLINE_KEYS = frozenset(
    {"fillGeometry", "strokeGeometry", "vectorNetwork", "vectorPaths"}
)

VISUAL_KEYS = OUTLINE_KEYS | frozenset(
    {
        # geometry and transform
        "arcData",
        "booleanOperation",
        "constraints",
        "cornerSmoothing",
        "count",
        "fillOverrideTable",
        "preserveRatio",
        "relativeTransform",
        "rotation",
        "size",
        "starInnerScale",
        "targetAspectRatio",
        # paint and stroke
        "background",
        "backgroundColor",
        "blendMode",
        "clipsContent",
        "complexStrokeProperties",
        "isMask",
        "isMaskOutline",
        "maskType",
        "sectionContentsHidden",
        "strokeAlign",
        "strokeCap",
        "strokeDashes",
        "strokeJoin",
        "strokeMiterAngle",
        "strokesIncludedInLayout",
        # layout and scrolling
        "counterAxisAlignContent",
        "counterAxisAlignItems",
        "counterAxisSizingMode",
        "counterAxisSpacing",
        "isFixed",
        "itemReverseZIndex",
        "layoutAlign",
        "layoutGrow",
        "layoutPositioning",
        "layoutSizingHorizontal",
        "layoutSizingVertical",
        "layoutWrap",
        "maxHeight",
        "maxWidth",
        "minHeight",
        "minWidth",
        "overflowDirection",
        "primaryAxisAlignItems",
        "primaryAxisSizingMode",
        "scrollBehavior",
        # text
        "characterStyleOverrides",
        "hyperlink",
        "lineIndentations",
        "lineTypes",
        "listSpacing",
        "maxLines",
        "paragraphIndent",
        "paragraphSpacing",
        "styleOverrideTable",
        "textTruncation",
        # a designer's written instruction to whoever builds this
        "annotations",
    }
)

# ---- properties inside `style`, paints and effects --------------------------

NON_VISUAL_STYLE_KEYS = frozenset(
    {
        # the same font and line height again, in another unit or spelling
        "fontPostScriptName",
        "letterSpacingUnit",
        "lineHeightPercent",
        "lineHeightPercentFontSize",
        "lineHeightUnit",
        # says that the style differs from a named text style; the differing
        # values are there as values
        "isOverrideOverTextStyle",
    }
)
VISUAL_STYLE_KEYS = frozenset(
    {
        "fontStyle",
        "fontVariant",
        "fontVariations",
        "hangingList",
        "hangingPunctuation",
        "hyperlink",
        "italic",
        "leadingTrim",
        "listSpacing",
        "maxLines",
        "opentypeFlags",
        "paragraphIndent",
        "paragraphSpacing",
        "textAlignVertical",
        "textAutoResize",
        "textTruncation",
    }
)
# Every opaque paint and effect property can change pixels, except the variable
# aliases, which are reported as bindings rather than as values.
VISUAL_PAINT_KEYS = frozenset(
    {
        "blendMode",
        "boundVariables",
        "filters",
        "gifRef",
        "imageRef",
        "imageTransform",
        "rotation",
        "scaleMode",
        "scalingFactor",
        "videoRef",
    }
)
VISUAL_EFFECT_KEYS = frozenset(
    {
        "blendMode",
        "boundVariables",
        "showShadowBehindNode",
    }
)

NEUTRAL_BLEND_MODES = frozenset({"NORMAL", "PASS_THROUGH"})
# The outline of these node types is not implied by their box.
OUTLINE_IS_THE_BOX = frozenset(
    {
        "CANVAS",
        "COMPONENT",
        "COMPONENT_SET",
        "ELLIPSE",
        "FRAME",
        "GROUP",
        "INSTANCE",
        "LINE",
        "RECTANGLE",
        "SECTION",
        "SLICE",
        "TEXT",
    }
)
JUSTIFY_CONTENT = {
    "MIN": "flex-start",
    "CENTER": "center",
    "MAX": "flex-end",
    "SPACE_BETWEEN": "space-between",
}
ALIGN_ITEMS = {
    "MIN": "flex-start",
    "CENTER": "center",
    "MAX": "flex-end",
    "BASELINE": "baseline",
}
# Figma's default stroke miter angle, in degrees.
DEFAULT_MITER_ANGLE = 28.96
# Smallest linear-transform difference treated as a transform rather than as
# float noise: under 0.001px across a 1000px node.
TRANSFORM_EPSILON = 1e-6
FONT_STYLE_WORDS = frozenset(
    """thin hairline extralight ultralight light regular normal book roman medium
    semibold demibold bold extrabold ultrabold black heavy extra ultra semi demi
    italic oblique""".split()
)


@dataclass
class SpecDetail:
    """Everything about one node that only the spec states."""

    properties: dict[str, Any] = field(default_factory=dict)
    gaps: list[tuple[str, str]] = field(default_factory=list)
    text_ranges: list[dict[str, Any]] = field(default_factory=list)


def visible_paints(value: Any) -> list[tuple[int, dict[str, Any]]]:
    """Paints that reach the canvas, with their index in the evidence."""

    if not isinstance(value, list):
        return []
    return [
        (index, paint)
        for index, paint in enumerate(value)
        if isinstance(paint, dict) and paint.get("visible") is not False
    ]


def describe_node(
    node: dict[str, Any], hidden_reason: str | None = None
) -> SpecDetail:
    detail = SpecDetail()
    _transform(node, detail)
    _shape(node, detail, hidden_reason)
    _paints(node, detail)
    _strokes(node, detail)
    _effects(node, detail)
    _clipping(node, detail)
    _layout(node, detail)
    _text(node, detail)
    if node.get("annotations"):
        detail.properties["annotations"] = node["annotations"]
    return detail


def _plain(value: Any) -> Any:
    """Round floats the way every other exported number is rounded."""

    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return normalize_number(float(value))
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    return value


def _state(
    detail: SpecDetail,
    source: dict[str, Any],
    key: str,
    *defaults: Any,
    name: str | None = None,
    css: dict[str, str] | None = None,
) -> None:
    """State `source[key]` unless it is absent or one of its defaults."""

    value = source.get(key)
    if value is None or any(
        value == default and isinstance(value, bool) == isinstance(default, bool)
        for default in defaults
    ):
        return
    mapped = (css or {}).get(value) if isinstance(value, str) else None
    if mapped is not None:
        detail.properties[name or key] = mapped
    elif css:
        # An enum value Figma added later: keep Figma's own name and value.
        detail.properties[key] = value
    else:
        detail.properties[name or key] = _plain(value)


# ---- geometry ---------------------------------------------------------------


def _linear_part(node: dict[str, Any]) -> tuple[float, float, float, float] | None:
    matrix = node.get("relativeTransform")
    if not (
        isinstance(matrix, list)
        and len(matrix) == 2
        and all(isinstance(row, list) and len(row) == 3 for row in matrix)
    ):
        return None
    values = [number(matrix[r][c]) for r, c in ((0, 0), (0, 1), (1, 0), (1, 1))]
    if any(value is None for value in values):
        return None
    return values[0], values[1], values[2], values[3]


def _transform(node: dict[str, Any], detail: SpecDetail) -> None:
    raw = number(node.get("rotation"))
    if raw is not None and abs(raw) > TRANSFORM_EPSILON:
        # Figma's own number. The CSS angle comes from the matrix below, so
        # the unit of this one never has to be guessed.
        detail.properties["rotation"] = normalize_number(raw)
    elif node.get("rotation") is not None and raw is None:
        detail.gaps.append(("rotation", "rotation is not a number"))
    linear = _linear_part(node)
    if linear is None:
        if node.get("relativeTransform") is not None:
            detail.gaps.append(
                ("relativeTransform", "transform is not a 2x3 matrix of numbers")
            )
    else:
        m00, m01, m10, m11 = linear
        identity = (
            abs(m00 - 1) <= TRANSFORM_EPSILON
            and abs(m11 - 1) <= TRANSFORM_EPSILON
            and abs(m01) <= TRANSFORM_EPSILON
            and abs(m10) <= TRANSFORM_EPSILON
        )
        if not identity:
            rotation_only = (
                abs(m00 - m11) <= TRANSFORM_EPSILON
                and abs(m01 + m10) <= TRANSFORM_EPSILON
                and abs(m00 * m11 - m01 * m10 - 1) <= TRANSFORM_EPSILON * 10
            )
            if rotation_only:
                degrees = normalize_number(round(math.degrees(math.atan2(m10, m00)), 4))
                detail.properties["transform"] = f"rotate({degrees}deg)"
            else:
                # Mirrored or skewed: an angle alone would lose it.
                a, b, c, d = (
                    normalize_number(round(value, 6)) for value in (m00, m10, m01, m11)
                )
                detail.properties["transform"] = f"matrix({a}, {b}, {c}, {d}, 0, 0)"
    size = node.get("size")
    if isinstance(size, dict):
        box = node.get("absoluteBoundingBox")
        box = box if isinstance(box, dict) else {}
        own = [number(size.get("x")), number(size.get("y"))]
        bounds = [number(box.get("width")), number(box.get("height"))]
        # The printed position is the axis-aligned bounding box. When the node
        # is rotated (or has no box) its own size is a different number.
        if None not in own and (
            None in bounds
            or any(abs(one - other) > 0.01 for one, other in zip(own, bounds))
        ):
            detail.properties["sizeBeforeTransform"] = (
                f"{normalize_number(own[0])}×{normalize_number(own[1])}"
            )


def _shape(
    node: dict[str, Any], detail: SpecDetail, hidden_reason: str | None
) -> None:
    kind = str(node.get("type", ""))
    _state(detail, node, "booleanOperation")
    _state(detail, node, "count")
    _state(detail, node, "starInnerScale")
    _state(detail, node, "cornerSmoothing", 0)
    _state(detail, node, "preserveRatio", False)
    ratio = node.get("targetAspectRatio")
    if isinstance(ratio, dict) and ratio:
        width, height = number(ratio.get("x")), number(ratio.get("y"))
        detail.properties["aspectRatio"] = (
            f"{normalize_number(width)} / {normalize_number(height)}"
            if width is not None and height is not None
            else ratio
        )
    constraints = node.get("constraints")
    if isinstance(constraints, dict):
        changed = {
            axis: value
            for axis, value in constraints.items()
            if value not in ("TOP", "LEFT")
        }
        if changed:
            detail.properties["constraints"] = changed
    arc = node.get("arcData")
    if isinstance(arc, dict):
        start = number(arc.get("startingAngle")) or 0.0
        end = number(arc.get("endingAngle"))
        end = 2 * math.pi if end is None else end
        inner = number(arc.get("innerRadius")) or 0.0
        if abs(abs(end - start) - 2 * math.pi) > 1e-4 or inner:
            detail.properties["arc"] = {
                "startDeg": normalize_number(round(math.degrees(start), 4)),
                "endDeg": normalize_number(round(math.degrees(end), 4)),
                "innerRadiusRatio": normalize_number(inner),
            }
    outlines = [
        f"{key} ({len(node[key])} path{'s' if len(node[key]) != 1 else ''})"
        if isinstance(node[key], list)
        else key
        for key in sorted(OUTLINE_KEYS)
        if node.get(key)
    ]
    paints_something = visible_paints(node.get("fills")) or visible_paints(
        node.get("strokes")
    )
    # A boolean operand's outline is an input; the outline that paints is the
    # one on the boolean node above it.
    if (
        outlines
        and paints_something
        and kind not in OUTLINE_IS_THE_BOX
        and hidden_reason != "boolean-operand"
    ):
        detail.gaps.append(
            (
                outlines[0].split(" ", 1)[0],
                f"{kind} outline is only in the evidence: {', '.join(outlines)}",
            )
        )
    table = node.get("fillOverrideTable")
    if isinstance(table, dict) and any(table.values()):
        detail.gaps.append(
            (
                "fillOverrideTable",
                f"{sum(1 for item in table.values() if item)} region(s) of this "
                "vector have their own fills",
            )
        )


# ---- paint ------------------------------------------------------------------


def _is_identity_image_transform(value: Any) -> bool:
    try:
        flat = [float(item) for row in value for item in row]
    except (TypeError, ValueError):
        return False
    return len(flat) == 6 and all(
        abs(one - other) <= TRANSFORM_EPSILON
        for one, other in zip(flat, (1, 0, 0, 0, 1, 0))
    )


def _paint_extras(
    paint: dict[str, Any], path: str, *, states_opacity: bool
) -> dict[str, Any]:
    """Non-default paint settings that the hex or gradient does not carry."""

    detail = SpecDetail()
    _state(detail, paint, "blendMode", *NEUTRAL_BLEND_MODES)
    _state(detail, paint, "scaleMode", "FILL")
    _state(detail, paint, "scalingFactor", 1)
    _state(detail, paint, "rotation", 0)
    _state(detail, paint, "gifRef", "")
    _state(detail, paint, "videoRef", "")
    if paint.get("imageTransform") is not None and not _is_identity_image_transform(
        paint["imageTransform"]
    ):
        detail.properties["imageTransform"] = _plain(paint["imageTransform"])
    filters = paint.get("filters")
    if isinstance(filters, dict):
        changed = {key: _plain(value) for key, value in filters.items() if value}
        if changed:
            detail.properties["filters"] = changed
    if not states_opacity:
        _state(detail, paint, "opacity", 1)
    return {f"{path}.{key}": value for key, value in detail.properties.items()}


def _paint_summary(paint: dict[str, Any]) -> str:
    if paint.get("type") == "SOLID":
        return f"SOLID {paint_hex(paint)}"
    if paint.get("imageRef"):
        return f"{paint.get('type')} {paint['imageRef']}"
    return str(paint.get("type"))


def _paints(node: dict[str, Any], detail: SpecDetail) -> None:
    for key in ("fills", "strokes"):
        paints = visible_paints(node.get(key))
        for index, paint in paints:
            detail.properties.update(
                _paint_extras(
                    paint,
                    f"{key}[{index}]",
                    states_opacity=paint.get("type") in ("SOLID", "GRADIENT_LINEAR"),
                )
            )
        if len(paints) > 1 or (
            paints and key == "fills" and node.get("type") not in OUTLINE_IS_THE_BOX
        ):
            # One color key cannot say which paint sits on top of which, and a
            # vector's fill has no color key at all.
            detail.properties[f"{key}BottomToTop"] = [
                _paint_summary(paint) for _, paint in paints
            ]
    if node.get("fills") is None:
        # Older payloads, and pages, carry the paint only under these names.
        # Wherever `fills` exists they repeat it.
        legacy = visible_paints(node.get("background"))
        if (
            len(legacy) == 1
            and legacy[0][1].get("type") == "SOLID"
            and paint_hex(legacy[0][1]) is not None
        ):
            detail.properties["background"] = paint_hex(legacy[0][1])
        elif legacy:
            detail.gaps.append(
                (
                    "background",
                    "legacy background paints: "
                    + ", ".join(_paint_summary(paint) for _, paint in legacy),
                )
            )
        else:
            color = node.get("backgroundColor")
            if isinstance(color, dict) and number(color.get("a")) != 0:
                value = rgba_hex(color)
                if value is None:
                    detail.gaps.append(("backgroundColor", "color is not readable"))
                else:
                    detail.properties["background"] = value


def _strokes(node: dict[str, Any], detail: SpecDetail) -> None:
    if not visible_paints(node.get("strokes")):
        # Stroke settings on a node with no visible stroke paint nothing.
        return
    # INSIDE is what a CSS border does with border-box sizing.
    _state(detail, node, "strokeAlign", "INSIDE")
    _state(detail, node, "strokeCap", "NONE")
    _state(detail, node, "strokeJoin", "MITER")
    _state(detail, node, "strokeDashes", [])
    _state(detail, node, "strokesIncludedInLayout", False)
    angle = number(node.get("strokeMiterAngle"))
    if angle is not None and abs(angle - DEFAULT_MITER_ANGLE) > 0.1:
        detail.properties["strokeMiterAngle"] = normalize_number(angle)
    complex_stroke = node.get("complexStrokeProperties")
    if isinstance(complex_stroke, dict):
        kind = complex_stroke.get("strokeType", "BASIC")
        if kind != "BASIC":
            detail.gaps.append(
                ("complexStrokeProperties", f"stroke is drawn as {kind}, not a plain line")
            )
    if node.get("type") == "TEXT":
        detail.gaps.append(
            (
                "strokes",
                "the stroke outlines the glyphs; the border values are its "
                "color and width, not a box border",
            )
        )


def _effects(node: dict[str, Any], detail: SpecDetail) -> None:
    for index, effect in visible_paints(node.get("effects")):
        extra = SpecDetail()
        _state(extra, effect, "blendMode", *NEUTRAL_BLEND_MODES)
        _state(extra, effect, "showShadowBehindNode", False)
        for key, value in extra.properties.items():
            detail.properties[f"effects[{index}].{key}"] = value


def _clipping(node: dict[str, Any], detail: SpecDetail) -> None:
    if node.get("clipsContent") is True and node.get("children"):
        detail.properties["overflow"] = "hidden"
    if node.get("isMask") is True and node.get("visible") is not False:
        kind = node.get("maskType") or (
            "VECTOR" if node.get("isMaskOutline") else "ALPHA"
        )
        detail.gaps.append(
            (
                "isMask",
                f"this node is a mask ({kind}): it clips the siblings that "
                "follow it in the same parent",
            )
        )
    if node.get("sectionContentsHidden") is True:
        detail.gaps.append(
            (
                "sectionContentsHidden",
                "the section hides its contents on the canvas; the children "
                "below are listed as if they were shown",
            )
        )


# ---- layout -----------------------------------------------------------------


def _layout(node: dict[str, Any], detail: SpecDetail) -> None:
    mode = node.get("layoutMode")
    auto = mode not in (None, "NONE")
    if mode in ("HORIZONTAL", "VERTICAL"):
        detail.properties["flexDirection"] = (
            "row" if mode == "HORIZONTAL" else "column"
        )
    elif auto:
        detail.gaps.append(("layoutMode", f"{mode} auto layout is not compiled"))
        for side in ("paddingTop", "paddingRight", "paddingBottom", "paddingLeft"):
            _state(detail, node, side, 0)
    sized = "layoutSizingHorizontal" in node or "layoutSizingVertical" in node
    if auto:
        _state(
            detail, node, "primaryAxisAlignItems", "MIN",
            name="justifyContent", css=JUSTIFY_CONTENT,
        )
        _state(
            detail, node, "counterAxisAlignItems", "MIN",
            name="alignItems", css=ALIGN_ITEMS,
        )
        _state(detail, node, "layoutWrap", "NO_WRAP", name="flexWrap", css={"WRAP": "wrap"})
        if node.get("layoutWrap") == "WRAP":
            _state(
                detail, node, "counterAxisAlignContent", "AUTO",
                name="alignContent", css={"SPACE_BETWEEN": "space-between"},
            )
            _state(
                detail, node, "counterAxisSpacing", 0,
                name="rowGap" if mode == "HORIZONTAL" else "columnGap",
            )
        _state(detail, node, "itemReverseZIndex", False)
        if not sized:
            # `layoutSizing*` says the same thing per axis when it is present.
            _state(detail, node, "primaryAxisSizingMode", "AUTO")
            _state(detail, node, "counterAxisSizingMode", "AUTO")
    _state(detail, node, "layoutSizingHorizontal", "FIXED")
    _state(detail, node, "layoutSizingVertical", "FIXED")
    if not (sized and node.get("layoutAlign") == "STRETCH"):
        _state(detail, node, "layoutAlign", "INHERIT")
    if not sized:
        _state(detail, node, "layoutGrow", 0, name="flexGrow")
    _state(detail, node, "layoutPositioning", "AUTO")
    for key in ("minWidth", "minHeight"):
        _state(detail, node, key, 0)
    for key in ("maxWidth", "maxHeight"):
        _state(detail, node, key)
    _state(detail, node, "overflowDirection", "NONE")
    _state(detail, node, "scrollBehavior", "SCROLLS")
    _state(detail, node, "isFixed", False)


# ---- text -------------------------------------------------------------------


def _type_style(
    style: dict[str, Any], detail: SpecDetail, *, sized: bool
) -> None:
    """Typography settings outside the gated contract."""

    if style.get("italic") is True:
        detail.properties["fontStyle"] = "italic"
    name = style.get("fontStyle")
    if isinstance(name, str):
        words = {word.lower() for word in name.replace("-", " ").split()}
        slanted = words & {"italic", "oblique"} and style.get("italic") is not True
        if slanted or any(word not in FONT_STYLE_WORDS for word in words):
            # "Condensed Bold": weight and italic alone would lose the width.
            detail.properties["fontStyleName"] = name
    _state(detail, style, "fontVariant", "", "NORMAL")
    _state(detail, style, "fontVariations", {}, [])
    _state(detail, style, "opentypeFlags", {}, [])
    _state(detail, style, "hangingList", False)
    _state(detail, style, "hangingPunctuation", False)
    _state(detail, style, "leadingTrim", "NONE")
    _state(
        detail, style, "textAlignVertical", "TOP",
        css={"CENTER": "center", "BOTTOM": "bottom"},
    )
    if not sized or style.get("textAutoResize") == "TRUNCATE":
        _state(detail, style, "textAutoResize", "NONE")
    _text_block(style, detail)


def _text_block(source: dict[str, Any], detail: SpecDetail) -> None:
    """Settings Figma reports on the node or inside `style`, same meaning."""

    _state(detail, source, "hyperlink", {}, "")
    _state(detail, source, "listSpacing", 0)
    _state(detail, source, "paragraphIndent", 0)
    _state(detail, source, "paragraphSpacing", 0)
    _state(detail, source, "maxLines")
    _state(detail, source, "textTruncation", "DISABLED", "NONE")


def _text(node: dict[str, Any], detail: SpecDetail) -> None:
    sized = "layoutSizingHorizontal" in node or "layoutSizingVertical" in node
    style = node.get("style")
    if isinstance(style, dict):
        _type_style(style, detail, sized=sized)
    _text_block(node, detail)
    if any(item != "NONE" for item in _as_list(node.get("lineTypes"))):
        detail.properties["lineTypes"] = node["lineTypes"]
    if any(_as_list(node.get("lineIndentations"))):
        detail.properties["lineIndentations"] = node["lineIndentations"]
    if isinstance(node.get("characters"), str) and node.get("type") != "TEXT":
        detail.gaps.append(
            ("characters", f"text on a {node.get('type')} node has no compiled type style")
        )
    _text_ranges(node, detail)


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _text_ranges(node: dict[str, Any], detail: SpecDetail) -> None:
    """Turn per-character style overrides into ranges with exact values."""

    overrides = _as_list(node.get("characterStyleOverrides"))
    if not any(overrides):
        return
    table = node.get("styleOverrideTable")
    table = table if isinstance(table, dict) else {}
    characters = node.get("characters")
    if not isinstance(characters, str):
        detail.gaps.append(
            ("characterStyleOverrides", "mixed text styles on text that cannot be read")
        )
        return
    # Figma indexes characters the way JavaScript does.
    units = characters.encode("utf-16-le", "surrogatepass")
    if len(units) // 2 != len(characters):
        detail.gaps.append(
            (
                "characterStyleOverrides",
                "the text has characters outside the basic plane; range "
                "positions count UTF-16 units, confirm them against the evidence",
            )
        )
    base = node.get("style")
    # Figma reports some text settings on the node, some inside `style`.
    base = {**node, **(base if isinstance(base, dict) else {})}
    start = 0
    while start < len(overrides):
        style_id = overrides[start]
        end = start
        while end < len(overrides) and overrides[end] == style_id:
            end += 1
        if style_id:
            text = units[start * 2 : end * 2].decode("utf-16-le", "replace")
            override = table.get(str(style_id))
            where = f"characters {start}-{end}"
            if not isinstance(override, dict):
                detail.gaps.append(
                    (
                        "styleOverrideTable",
                        f"{where} use style {style_id}, which the evidence does not define",
                    )
                )
            else:
                style, gaps = _range_style(override, base)
                detail.text_ranges.append(
                    {"start": start, "end": end, "text": text, "style": style}
                )
                detail.gaps.extend(
                    (f"styleOverrideTable.{key}", f"{where}: {reason}")
                    for key, reason in gaps
                )
        start = end


# Override keys that name the font again or describe units; the visible result
# is in the keys handled below.
_RANGE_HANDLED_KEYS = VISUAL_STYLE_KEYS | NON_VISUAL_STYLE_KEYS | frozenset(
    {
        "boundVariables",
        "fills",
        "fontFamily",
        "fontSize",
        "fontWeight",
        "inheritFillStyleId",
        "inheritTextStyleId",
        "letterSpacing",
        "lineHeightPx",
        "textAlignHorizontal",
        "textCase",
        "textDecoration",
    }
)


def _range_style(
    override: dict[str, Any], base: dict[str, Any]
) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """Only what the override sets; everything else is the node's own style."""

    detail = SpecDetail()
    style = detail.properties
    for key in ("fontFamily", "fontWeight", "fontSize", "letterSpacing"):
        if override.get(key) is not None:
            style[key] = _plain(override[key])
    line_height = number(override.get("lineHeightPx"))
    if line_height is not None:
        size = number(override.get("fontSize")) or number(base.get("fontSize"))
        if size:
            style["lineHeight"] = round(line_height / size, 4)
        else:
            style["lineHeightPx"] = normalize_number(line_height)
    for key, name, css in (
        ("textCase", "textTransform", TEXT_CASE_TO_CSS),
        ("textDecoration", "textDecorationLine", TEXT_DECORATION_TO_CSS),
        ("textAlignHorizontal", "textAlign", TEXT_ALIGN_TO_CSS),
    ):
        value = override.get(key)
        if value is not None:
            mapped = css.get(value) if isinstance(value, str) else None
            style[name if mapped else key] = mapped or value
    _type_style(override, detail, sized=True)
    if override.get("italic") is False and base.get("italic") is True:
        style["fontStyle"] = "normal"
    for key in sorted(VISUAL_STYLE_KEYS - {"fontStyle", "italic"}):
        # Back to the default inside a text that has another value.
        value = override.get(key)
        if value is not None and key not in style and base.get(key) not in (None, value):
            style[key] = _plain(value)
    paints = visible_paints(override.get("fills"))
    for index, paint in paints:
        if paint.get("type") == "SOLID" and paint_hex(paint) is not None:
            # Later paints cover earlier ones.
            style["color"] = paint_hex(paint)
        elif paint.get("type") == "IMAGE":
            detail.gaps.append(
                ("fills", f"IMAGE fill (imageRef {paint.get('imageRef')}) was not fetched")
            )
        else:
            detail.gaps.append(("fills", f"paint type is not compiled: {paint.get('type')}"))
        style.update(
            _paint_extras(paint, f"fills[{index}]", states_opacity=paint.get("type") == "SOLID")
        )
    if isinstance(override.get("fills"), list) and not paints:
        style["color"] = "transparent"
    if len(paints) > 1:
        style["fillsBottomToTop"] = [_paint_summary(paint) for _, paint in paints]
    for key in sorted(set(override) - _RANGE_HANDLED_KEYS):
        detail.gaps.append((key, "override property is not compiled"))
    return style, detail.gaps


# ---- variables --------------------------------------------------------------


def variable_aliases(node: dict[str, Any]) -> list[tuple[str, str]]:
    """Every variable bound anywhere on this node, as (path, variable id).

    Figma repeats a paint's color binding on the node (`fills[0]`) and on the
    paint (`fills[0].color`). Both come back as `fills[0]`, once.
    """

    found: list[tuple[str, str]] = []

    def add(path: str, value: Any) -> None:
        if isinstance(value, dict):
            if value.get("type") == "VARIABLE_ALIAS" and value.get("id"):
                item = (path[:-6] if path.endswith("].color") else path, str(value["id"]))
                if item not in found:
                    found.append(item)
                return
            for key, child in value.items():
                add(f"{path}.{key}" if path else str(key), child)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                add(f"{path}[{index}]", child)

    def bound(path: str, holder: Any) -> None:
        if isinstance(holder, dict):
            add(path, holder.get("boundVariables"))

    def painted(path: str, paints: Any) -> None:
        for index, item in enumerate(_as_list(paints)):
            bound(f"{path}[{index}]", item)
            if isinstance(item, dict):
                for stop, value in enumerate(_as_list(item.get("gradientStops"))):
                    bound(f"{path}[{index}].gradientStops[{stop}]", value)

    bound("", node)
    for key in ("fills", "strokes", "effects"):
        painted(key, node.get(key))
    table = node.get("styleOverrideTable")
    if isinstance(table, dict):
        for style_id, override in table.items():
            bound(f"styleOverrideTable.{style_id}", override)
            if isinstance(override, dict):
                painted(f"styleOverrideTable.{style_id}.fills", override.get("fills"))
    return found
