# Part of the WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License.
"""WCAG success criteria, and which ones each kind of accessibility finding fails.

The default standard is WCAG 2.1 Level AA, the one the US ADA Title II web rule names. The checks
WCAG 2.2 added are listed as BEYOND: they are reported, but don't count against a 2.1 target.
Nothing here says a site conforms: a criterion is "Fails", "Partly checked", "No failures found"
(only when a person or tool checked it fully) or "Not checked".
"""
import re

STANDARD = "WCAG 2.1 AA"

# (id, name, level)
CRITERIA = [
    ("1.1.1", "Non-text content", "A"),
    ("1.2.1", "Audio-only and video-only (prerecorded)", "A"),
    ("1.2.2", "Captions (prerecorded)", "A"),
    ("1.2.3", "Audio description or media alternative (prerecorded)", "A"),
    ("1.2.4", "Captions (live)", "AA"),
    ("1.2.5", "Audio description (prerecorded)", "AA"),
    ("1.3.1", "Info and relationships", "A"),
    ("1.3.2", "Meaningful sequence", "A"),
    ("1.3.3", "Sensory characteristics", "A"),
    ("1.3.4", "Orientation", "AA"),
    ("1.3.5", "Identify input purpose", "AA"),
    ("1.4.1", "Use of color", "A"),
    ("1.4.2", "Audio control", "A"),
    ("1.4.3", "Contrast (minimum)", "AA"),
    ("1.4.4", "Resize text", "AA"),
    ("1.4.5", "Images of text", "AA"),
    ("1.4.10", "Reflow", "AA"),
    ("1.4.11", "Non-text contrast", "AA"),
    ("1.4.12", "Text spacing", "AA"),
    ("1.4.13", "Content on hover or focus", "AA"),
    ("2.1.1", "Keyboard", "A"),
    ("2.1.2", "No keyboard trap", "A"),
    ("2.1.4", "Character key shortcuts", "A"),
    ("2.2.1", "Timing adjustable", "A"),
    ("2.2.2", "Pause, stop, hide", "A"),
    ("2.3.1", "Three flashes or below threshold", "A"),
    ("2.4.1", "Bypass blocks", "A"),
    ("2.4.2", "Page titled", "A"),
    ("2.4.3", "Focus order", "A"),
    ("2.4.4", "Link purpose (in context)", "A"),
    ("2.4.5", "Multiple ways", "AA"),
    ("2.4.6", "Headings and labels", "AA"),
    ("2.4.7", "Focus visible", "AA"),
    ("2.5.1", "Pointer gestures", "A"),
    ("2.5.2", "Pointer cancellation", "A"),
    ("2.5.3", "Label in name", "A"),
    ("2.5.4", "Motion actuation", "A"),
    ("3.1.1", "Language of page", "A"),
    ("3.1.2", "Language of parts", "AA"),
    ("3.2.1", "On focus", "A"),
    ("3.2.2", "On input", "A"),
    ("3.2.3", "Consistent navigation", "AA"),
    ("3.2.4", "Consistent identification", "AA"),
    ("3.3.1", "Error identification", "A"),
    ("3.3.2", "Labels or instructions", "A"),
    ("3.3.3", "Error suggestion", "AA"),
    ("3.3.4", "Error prevention (legal, financial, data)", "AA"),
    ("4.1.1", "Parsing", "A"),
    ("4.1.2", "Name, role, value", "A"),
    ("4.1.3", "Status messages", "AA"),
]
# Added in WCAG 2.2 at A or AA: reported as "beyond 2.1", never counted against the 2.1 target.
BEYOND = [
    ("2.4.11", "Focus not obscured (minimum)", "AA"),
    ("2.5.7", "Dragging movements", "AA"),
    ("2.5.8", "Target size (minimum)", "AA"),
    ("3.2.6", "Consistent help", "A"),
    ("3.3.7", "Redundant entry", "A"),
    ("3.3.8", "Accessible authentication (minimum)", "AA"),
]
NAMES = {c: (n, lv) for c, n, lv in CRITERIA + BEYOND}

# Kind of finding (or words in it) -> criteria. First match wins; more specific patterns come first.
KIND_RULES = [
    (r"non-text contrast", ["1.4.11"]),
    (r"linked images? (with|have|has) no description", ["1.1.1", "2.4.4"]),
    (r"\b\d+(\.\d+)? ?(to|:) ?1\b|too pale|below 4\.5|contrast", ["1.4.3"]),
    (r"alt text|image description|images? missing|decorative|(with|have|has) no description", ["1.1.1"]),
    (r"label (that )?differs|label-content-name|label in name", ["2.5.3"]),
    (r"skip to content", ["2.4.1"]),
    (r"(button|link|control|field)s?\b.*\b(has|have) no name|no accessible name", ["4.1.2"]),
    (r"links? with no text|unnamed link|empty link", ["2.4.4", "4.1.2"]),
    (r"hidden but (still )?(focusable|reachable)|aria-hidden", ["4.1.2"]),
    (r"vague link|raw web address|link text", ["2.4.4"]),
    (r"empty heading", ["1.3.1", "2.4.6"]),
    (r"heading", ["1.3.1"]),
    (r"tables? without header|layout table", ["1.3.1"]),
    (r"fake list|typed bullets|lists typed", ["1.3.1"]),
    (r"frames?(\(s\))? without a title|iframe", ["4.1.2"]),
    (r"colou?r alone|use of colou?r", ["1.4.1"]),
    (r"unlabell?ed (form )?fields?|form labels?|labels? or instructions|no label", ["1.3.1", "3.3.2", "4.1.2"]),
    (r"error message|error identification", ["3.3.1"]),
    (r"unnamed buttons?|buttons? with no name|name, role", ["4.1.2"]),
    (r"keyboard trap", ["2.1.2"]),
    (r"keyboard|tab order|focus order", ["2.1.1", "2.4.3"]),
    (r"focus not (hidden|obscured)|sticky header covers|obscured", ["2.4.11"]),
    (r"focus (outline|visible|indicator)", ["2.4.7"]),
    (r"skip link|bypass", ["2.4.1"]),
    (r"reflow|phone width|overlap|horizontal scroll", ["1.4.10"]),
    (r"zoom|resize text|text size", ["1.4.4"]),
    (r"target size|tap target|touch target", ["2.5.8"]),
    (r"language of (the )?page|lang attribute|page language", ["3.1.1"]),
    (r"page titles?|missing title", ["2.4.2"]),
    (r"autoplay|carousel|motion|moving|animation|pause", ["2.2.2"]),
    (r"captions?|videos? and audio|video", ["1.2.2"]),
    (r"images of text", ["1.4.5"]),
]
DOCUMENT_KINDS = re.compile(r"documents? (to check|that could be pages)|pdfs?\b", re.I)

# Hand checks on a live page (#154): column name -> criteria.
HAND_CHECKS = [
    ("Keyboard", "Every link, button and field can be reached and used with Tab, Enter and the arrow keys, "
                 "in a sensible order, with no trap", ["2.1.1", "2.1.2", "2.4.3"]),
    ("Focus visible", "Each place Tab stops shows a visible outline", ["2.4.7"]),
    ("Skip link", "A skip link or landmarks let keyboard users jump past the menu", ["2.4.1"]),
    ("Zoom 200%", "At 200% zoom nothing is cut off or overlaps", ["1.4.4"]),
    ("Reflow 320 px", "At 320 pixels wide everything fits without sideways scrolling", ["1.4.10"]),
    ("Forms", "Every field has a label, and errors say what is wrong", ["1.3.1", "3.3.1", "3.3.2"]),
    ("Motion", "Anything that moves, plays or scrolls by itself can be paused, stopped or hidden", ["2.2.2"]),
    ("Focus not hidden", "Beyond 2.1: sticky headers or chat buttons don't cover what has focus", ["2.4.11"]),
    ("Target size", "Beyond 2.1: buttons and links are at least 24 by 24 pixels, or spaced apart", ["2.5.8"]),
]
HAND_RESULTS = ["Pass", "Fail", "Not checked", "Not applicable"]

# What the export can see: content only, so these are at best partly checked from it.
EXPORT_PARTLY = ["1.1.1", "1.3.1", "2.4.4", "2.4.6", "4.1.2", "1.4.3", "1.2.2"]
# What a Lighthouse run covers in part (automated rules only).
LIGHTHOUSE_PARTLY = ["1.1.1", "1.3.1", "1.4.3", "2.4.2", "2.4.4", "3.1.1", "4.1.2"]


def criteria_for(kind="", problem="", explicit=None):
    """The criteria a finding fails: its own "wcag" list if it has one, else by its kind and problem words."""
    if explicit:
        ids = [explicit] if isinstance(explicit, str) else list(explicit)
        return [i for i in (str(x).strip() for x in ids) if i in NAMES]
    text = f"{kind} {problem}".lower()
    if DOCUMENT_KINDS.search(text):
        return []  # a document or video to check by hand: not judged from the export
    for pattern, ids in KIND_RULES:
        if re.search(pattern, text):
            return ids
    return []


def label(ids):
    """'WCAG 2.1: 1.1.1 Non-text content (A); 2.4.4 Link purpose (in context) (A).'"""
    if not ids:
        return ""
    parts = []
    for i in ids:
        name, level = NAMES[i]
        beyond = " beyond 2.1" if i in dict((c, 1) for c, _, _ in BEYOND) else ""
        parts.append(f"{i} {name} ({level}{beyond})")
    return "WCAG: " + "; ".join(parts) + "."


def contrast(fg, bg):
    """WCAG contrast ratio of two #rgb or #rrggbb colors, or None if either isn't one."""
    def rgb(h):
        h = (h or "").strip().lstrip("#")
        if not re.fullmatch(r"[0-9a-fA-F]{3}|[0-9a-fA-F]{6}", h):
            return None
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]

    def lum(c):
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    a, b = rgb(fg), rgb(bg)
    if a is None or b is None:
        return None
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)
