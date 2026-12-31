"""Conservative contrast check for trusted, simple HTML/CSS previews."""
import re

_MAX_TEXT = 300

# Read computed styles, not CSS declarations: inheritance matters.
_SAMPLE = r"""() => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const rows = [];
    let scanned = 0, node;
    while ((node = walker.nextNode())) {
        if (++scanned > 10000) return {rows, truncated: true};
        if (!node.nodeValue.trim()) continue;
        const el = node.parentElement;
        if (!el || el.closest('script,style,noscript,template,textarea')) continue;
        if (el.checkVisibility && !el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) continue;
        const range = document.createRange();
        range.selectNodeContents(node);
        if (!Array.from(range.getClientRects()).some(r=>r.width>0 && r.height>0)) continue;
        const style = getComputedStyle(el);
        if (style.visibility !== 'visible') continue;
        const layers = [];
        let unsupported = false;
        for (let p = el; p; p = p.parentElement) {
            const s = getComputedStyle(p);
            if (s.backgroundImage !== 'none' || s.opacity !== '1' ||
                s.filter !== 'none' || s.mixBlendMode !== 'normal' ||
                s.backgroundClip === 'text' || s.textShadow !== 'none') unsupported = true;
            layers.push(s.backgroundColor);
        }
        rows.push({tag: el.tagName.toLowerCase(), color: style.webkitTextFillColor || style.color,
            fontSize: parseFloat(style.fontSize), fontWeight: parseFloat(style.fontWeight),
            layers, unsupported});
        if (rows.length > 300) return {rows:rows.slice(0,300), truncated:true};
    }
    return {rows, truncated:false};
}"""

def parse_color(value):
    match = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)", value)
    if not match:
        raise ValueError("unsupported computed color")
    rgb = tuple(float(v) / 255 for v in match.groups()[:3])
    alpha = float(match[4]) if match[4] is not None else 1.0
    if not all(0 <= v <= 1 for v in (*rgb, alpha)):
        raise ValueError("computed color out of range")
    return (*rgb, alpha)


def composite(foreground, background):
    r, g, b, alpha = foreground
    return tuple(value * alpha + base * (1 - alpha)
                 for value, base in zip((r, g, b), background))


def luminance(rgb):
    def linear(channel):
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
    return sum(w * linear(c) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))


def contrast_ratio(first, second):
    a, b = sorted((luminance(first), luminance(second)))
    return (b + 0.05) / (a + 0.05)


def assess(sample):
    """Report unknown cases instead of silently passing them."""
    records = []
    failures = []
    if sample["truncated"]:
        failures.append("contrast_scan_budget")
    if not sample["rows"]:
        failures.append("no_visible_text")
    for index, row in enumerate(sample["rows"][:_MAX_TEXT]):
        result = {"index": index, "tag": row["tag"]}
        try:
            if row["unsupported"]:
                raise ValueError("complex paint")
            background = (1.0, 1.0, 1.0)
            for layer in reversed(row["layers"]):
                background = composite(parse_color(layer), background)
            foreground = composite(parse_color(row["color"]), background)
            ratio = contrast_ratio(foreground, background)
            large = row["fontSize"] >= 24 or (row["fontWeight"] >= 700 and row["fontSize"] >= 18.6667)
            threshold = 3.0 if large else 4.5
            passed = ratio >= threshold
            result.update(ratio=round(ratio, 3), threshold=threshold, passed=passed)
            if not passed:
                failures.append(f"contrast:{row['tag']}:{index}")
        except (ValueError, TypeError):
            result.update(passed=False, reason="unsupported_paint")
            failures.append(f"contrast_unverified:{row['tag']}:{index}")
        records.append(result)
    return records, failures


def inspect_contrast(page):
    return assess(page.evaluate(_SAMPLE))
