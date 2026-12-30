"""Trim a real WordPress export and replace everything personal, for the test fixtures (#81).

Usage: python3 -I tools/make_real_fixture.py IN.xml OUT.xml [--keep-all]

Used to make tests/fixtures/real/ from the owner's own sites. Check the output for anything personal before committing it.

Keeps the export's own XML for every item it keeps, so the parser sees real markup.
Personal data removed or replaced:
- authors: login, email, display, first and last names
- dc:creator on every item
- comments: author, email, URL, IP address and text (comment type and status kept)
- form responses (feedback) and Site Kit emails: dropped entirely
- unpublished items (drafts, private, pending, future): title and text replaced, status kept
- settings with a location (geo_*) or social accounts (Facebook, Jetpack Social): dropped
- any other email address or IPv4 address anywhere: replaced
"""
import re
import sys

src, out = sys.argv[1], sys.argv[2]
keep_all = "--keep-all" in sys.argv
text = open(src, encoding="utf-8").read()
head, rest = text.split("<item>", 1)
items = ["<item>" + chunk for chunk in rest.split("<item>")]
items[-1], tail = items[-1].split("</channel>", 1)
tail = "</channel>" + tail


def field(item, tag):
    m = re.search(rf"<{tag}><!\[CDATA\[(.*?)\]\]></{tag}>", item, re.S) or re.search(rf"<{tag}>(.*?)</{tag}>", item, re.S)
    return m.group(1) if m else ""


ORDER = {field(it, "wp:post_id"): i for i, it in enumerate(items)}
DROP = {"feedback", "googlesitekit_email", "jetpack_form"}
items = [it for it in items if field(it, "wp:post_type") not in DROP]

if not keep_all:
    by_type = {}
    for it in items:
        by_type.setdefault(field(it, "wp:post_type"), []).append(it)
    keep = []
    keep += by_type.get("page", []) + by_type.get("nav_menu_item", [])
    for t in ("series_grouping", "pps_post_list_box", "pps_post_details", "pps_post_navigation"):
        keep += by_type.get(t, [])[:2]
    keep += by_type.get("event", [])[:3] + by_type.get("location", [])[:3]
    posts = by_type.get("post", [])
    published = [p for p in posts if field(p, "wp:status") == "publish"]
    others = [p for p in posts if field(p, "wp:status") != "publish"]
    special = [p for p in posts if "files.wordpress.com" in p]
    special += [p for p in published if re.search(r"\[(contact-form|sourcecode|code)\b", p)][:6]
    keep += special + published[-12:] + others[:6]
    kept_ids = {field(it, "wp:post_id") for it in keep}
    body = "".join(keep)
    atts = by_type.get("attachment", [])
    used = [a for a in atts if field(a, "wp:post_parent") in kept_ids
            or (field(a, "wp:attachment_url").rsplit("/", 1)[-1] and field(a, "wp:attachment_url").rsplit("/", 1)[-1] in body)
            or re.search(r"site_icon|cropped-", field(a, "wp:attachment_url"))]
    unused = [a for a in atts if a not in used][:10]
    first = [a for a in atts if "files.wordpress.com" in a or re.search(r"site_icon|cropped-", field(a, "wp:attachment_url"))]
    keep += first + used[:30] + unused
    seen, items = set(), []
    for it in keep:  # keep export order, once each
        pid = field(it, "wp:post_id")
        if pid not in seen:
            seen.add(pid)
            items.append(it)
    items.sort(key=lambda it: ORDER[field(it, "wp:post_id")])

def few_comments(item, keep=2):
    found = list(re.finditer(r"\s*<wp:comment>.*?</wp:comment>", item, re.S))
    for m in reversed(found[keep:]):
        item = item[:m.start()] + item[m.end():]
    return item


if not keep_all:
    items = [few_comments(it) for it in items]
doc = head + "".join(items) + tail

# Settings that identify where someone was or their social accounts
PERSONAL_META = r"geo_\w*|fb_\w*|facebook_\w*|post_to_facebook\w*|_wpas_\w*|_publicize_\w*"
doc_items = []
for it in items:
    it = re.sub(rf"\s*<wp:postmeta>\s*<wp:meta_key><!\[CDATA\[(?:{PERSONAL_META})\]\]></wp:meta_key>.*?</wp:postmeta>", "", it, flags=re.S)
    doc_items.append(it)
items = doc_items


# Unpublished items: keep the status (the checks need it), never the words
def unpublished(item):
    if field(item, "wp:status") in ("publish", "inherit") or field(item, "wp:post_type") in ("attachment", "nav_menu_item"):
        return item
    pid = field(item, "wp:post_id")
    item = re.sub(r"<title>.*?</title>", f"<title><![CDATA[Unpublished item {pid}]]></title>", item, count=1, flags=re.S)
    item = re.sub(r"<content:encoded>.*?</content:encoded>", "<content:encoded><![CDATA[Text removed.]]></content:encoded>", item, count=1, flags=re.S)
    item = re.sub(r"<excerpt:encoded>.*?</excerpt:encoded>", "<excerpt:encoded><![CDATA[]]></excerpt:encoded>", item, count=1, flags=re.S)
    return item


doc = head + "".join(unpublished(it) for it in items) + tail

# Authors
doc = re.sub(r"<wp:author_login><!\[CDATA\[.*?\]\]></wp:author_login>", "<wp:author_login><![CDATA[owner]]></wp:author_login>", doc)
doc = re.sub(r"<wp:author_email><!\[CDATA\[.*?\]\]></wp:author_email>", "<wp:author_email><![CDATA[owner@example.com]]></wp:author_email>", doc)
doc = re.sub(r"<wp:author_display_name><!\[CDATA\[.*?\]\]></wp:author_display_name>", "<wp:author_display_name><![CDATA[Site Owner]]></wp:author_display_name>", doc)
doc = re.sub(r"<wp:author_first_name><!\[CDATA\[.*?\]\]></wp:author_first_name>", "<wp:author_first_name><![CDATA[Site]]></wp:author_first_name>", doc)
doc = re.sub(r"<wp:author_last_name><!\[CDATA\[.*?\]\]></wp:author_last_name>", "<wp:author_last_name><![CDATA[Owner]]></wp:author_last_name>", doc)
doc = re.sub(r"<dc:creator><!\[CDATA\[.*?\]\]></dc:creator>", "<dc:creator><![CDATA[owner]]></dc:creator>", doc)

# Comments
n = [0]


def comment(m):
    n[0] += 1
    c = m.group(0)
    k = n[0]
    for tag, value in (("wp:comment_author", f"Commenter {k}"), ("wp:comment_author_email", f"commenter{k}@example.com"),
                       ("wp:comment_author_url", ""), ("wp:comment_content", "Comment text removed.")):
        c = re.sub(rf"<{tag}>(<!\[CDATA\[)?.*?(\]\]>)?</{tag}>", f"<{tag}><![CDATA[{value}]]></{tag}>", c, flags=re.S)
    c = re.sub(r"<wp:comment_author_IP>.*?</wp:comment_author_IP>", f"<wp:comment_author_IP><![CDATA[192.0.2.{k % 250 + 1}]]></wp:comment_author_IP>", c, flags=re.S)
    c = re.sub(r"<wp:commentmeta>.*?</wp:commentmeta>", "", c, flags=re.S)  # Akismet history, IPs, user agents
    return c


doc = re.sub(r"<wp:comment>.*?</wp:comment>", comment, doc, flags=re.S)

# Anything else that looks personal
doc = re.sub(r"(?<![\w.+-])[\w.+-]+@(?!example\.com)[\w-]+(\.[\w-]+)+", "someone@example.com", doc)
doc = re.sub(r"(?<![\d.])(?!192\.0\.2\.)(\d{1,3}\.){3}\d{1,3}(?![\d.])", "192.0.2.250", doc)
open(out, "w", encoding="utf-8").write(doc)
print(f"{out}: {len(items)} items, {n[0]} comments anonymized, {len(doc) // 1024} KB")
