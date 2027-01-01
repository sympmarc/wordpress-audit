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


# axe-core rules from a live page (collect_public_lists.js, #179): plain-words kind, problem and fix.
# The criteria come from axe's own wcag tags; rules not listed here use axe's help text.
AXE_RULES = {
    "color-contrast": ("Medium", "Low-contrast text", "Some text is too faint against its background to read easily.",
                       "Darken the text or lighten the background, usually in the theme's or page builder's colour settings."),
    "meta-viewport": ("Medium", "Zoom turned off on phones", "The site stops phone users pinching to zoom.",
                      "Remove maximum-scale=1 or user-scalable=no from the viewport setting (often a theme option)."),
    "image-alt": ("Medium", "Images with no description", "Images that screen readers can't describe.",
                  "Add alt text; for the logo, use the organization's name."),
    "link-name": ("Medium", "Links with no name", "Links screen readers announce only as \"link\", often an image or icon link.",
                  "Give the image alt text, or the link a label."),
    "button-name": ("Medium", "Buttons with no name", "Buttons screen readers announce only as \"button\".", "Give each button a label."),
    "frame-title": ("Medium", "Frames without a title", "Maps, forms or videos embedded with no title.",
                    "Add a title to each embed, such as \"Map\" or \"Contact form\"."),
    "aria-hidden-focus": ("Medium", "Hidden links that keyboard users can still reach",
                          "Keyboard users land on things screen readers are told to ignore.",
                          "Add tabindex=\"-1\" to them, or stop hiding them."),
    "aria-required-attr": ("Medium", "Controls missing required settings", "A menu or control lacks something screen readers need.",
                           "Fix it in the theme or plugin that makes it."),
    "label": ("High", "Unlabeled form fields", "Form fields with no label, so screen readers can't say what to type.",
              "Give every field a visible label."),
    "list": ("Low", "Lists built wrongly", "A list holds things other than list items.", "Fix the markup in the theme or block."),
    "link-in-text-block": ("Low", "Links shown by colour alone", "Links in text can only be told apart by colour.",
                           "Underline links in body text."),
    "html-has-lang": ("Medium", "No page language", "Screen readers don't know which language to read in.",
                      "Set the site language in Settings > General."),
    "document-title": ("Medium", "Page titles missing", "Pages with no title in the browser tab.", "Give every page a title."),
    "heading-order": ("Low", "Skipped heading levels", "Headings jump levels, which confuses screen-reader navigation.",
                      "Use heading levels in order."),
}


def axe_tag(tag):
    """'wcag1410' -> '1.4.10'."""
    d = tag[4:]
    return f"{d[0]}.{d[1]}.{d[2:]}" if len(d) >= 3 else ""


def live_rows(pages, when):
    """Accessibility rows and hand-check results from the collector's live pages (#179)."""
    pages = [p for p in pages or [] if not p.get("error")]
    rows, by = [], {}
    for p in pages:
        for v in p.get("axe") or []:
            by.setdefault(v["id"], []).append((p, v))
    name = lambda p: p.get("title") or p["url"]
    for rid, hits in by.items():
        pri, kind, prob, fix = AXE_RULES.get(rid, ("Medium", hits[0][1].get("help") or f"axe-core rule {rid}",
                                                    hits[0][1].get("help") or f"axe-core rule {rid}.", "See axe-core's help for this rule."))
        every = len(hits) == len(pages) > 1
        ids = [i for i in (axe_tag(t) for t in hits[0][1].get("tags") or []) if i in NAMES]
        total = sum(v["n"] for _, v in hits)
        rows.append({"priority": pri, "item": kind + (" (every page checked)" if every else ""), "link": hits[0][0]["url"],
                     "problem": prob, "fix": fix + (" Fixing it in the theme fixes it everywhere." if every else ""),
                     "evidence": f"axe-core, {when}: {total} on {len(hits)} of {len(pages)} pages checked ("
                                 + "; ".join(f"{name(p)}: {v['n']}" for p, v in hits) + ")."
                                 + (" Examples: " + ", ".join(s for _, v in hits for s in v.get("sample", [])[:1])[:300] if hits else ""),
                     "kind": kind, **({"wcag": ids} if ids else {})})
    wide = [p for p in pages if (p.get("width_at_320") or 0) > 330]
    if wide:
        rows.append({"priority": "Medium", "item": "Pages wider than a phone", "link": wide[0]["url"],
                     "problem": "At 320 pixels wide the page scrolls sideways.",
                     "fix": "Find the wide element (often a table, image or embed) and let it shrink.",
                     "evidence": f"Measured {when}: " + "; ".join(f"{name(p)}: {p['width_at_320']} px" for p in wide) + ".",
                     "kind": "Reflow at 320 px", "wcag": ["1.4.10"]})
    if pages and not any(p.get("skip_link") for p in pages):
        rows.append({"priority": "Low", "item": "No skip link", "link": pages[0]["url"],
                     "problem": "Keyboard users tab through the whole menu on every page.",
                     "fix": "Add a \"Skip to content\" link (many themes have a setting).",
                     "evidence": f"None found on the {len(pages)} pages checked, {when}. Landmarks may still let some users jump past the menu.",
                     "kind": "No skip link", "wcag": ["2.4.1"]})
    checks = []
    for p in pages:
        w = p.get("width_at_320")
        c = {"Reflow 320 px": "Not checked" if w is None else ("Fail" if w > 330 else "Pass"),
             "Skip link": "Pass" if p.get("skip_link") else "Fail"}
        if p.get("zoom_off"):
            c["Zoom 200%"] = "Fail"
        checks.append({"page": name(p), "link": p["url"], "date": when, "checks": c})
    return rows, checks
