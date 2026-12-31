#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Turn site content read through a connection into an export-format (WXR) file.

  python3 -I connection_to_export.py content.json --out site.xml

For small sites a connection (WordPress.com, WPVibe...) can read everything an export holds, so
the audit can skip asking for one. Save what the connection returned in this layout, then run
analyze_export.py on the file this script writes, the same way as on a real export.

content.json:
{
  "site": {"url": "https://example.wordpress.com", "title": "Example"},
  "items": [                      # posts, pages, events, products... of EVERY status
    {"id": 2, "type": "page", "title": "About", "slug": "about", "link": "https://.../about/",
     "status": "publish", "content": "<p>...</p>", "date": "2020-01-31 10:00:00",
     "modified": "2021-02-01 09:00:00", "parent": 0, "featured_media": 12}
  ],
  "media": [
    {"id": 12, "url": "https://.../wp-content/uploads/2020/01/a.jpg", "title": "a", "alt": "",
     "date": "2020-01-31 10:00:00", "parent": 2}
  ],
  "menus": [                      # classic menus; block themes keep navigation in their content
    {"name": "Primary", "items": [{"title": "About", "object_id": 2},
                                  {"title": "Shop", "url": "https://shop.example.org/"}]}
  ]
}
Items may also come straight from WordPress's public lists (/wp-json/wp/v2/pages and /posts): their
{"rendered": ...} titles and content and their date fields are read as they are.
Form responses (Jetpack's "feedback" type, or a form plugin's) go in "items" too, so they are
counted: give only id, type, status (publish, spam or trash), date and parent (the page it was
sent from). Never save names, emails or message text; anything else given is left out.
Only "site.url" and "items" are required. An item with "object_id" links to that item; one with
"url" only is a custom link. Settings such as the site logo and icon aren't content: pass their
media IDs to analyze_export.py with --used-media.
"""
import argparse
import json
import os
import sys
from email.utils import formatdate
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_export import RESPONSE_TYPES  # noqa: E402

NS = ('xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
      'xmlns:content="http://purl.org/rss/1.0/modules/content/" '
      'xmlns:wp="http://wordpress.org/export/1.2/"')


def cdata(v):
    return "<![CDATA[" + str(v if v is not None else "").replace("]]>", "]]]]><![CDATA[>") + "]]>"


def meta(k, v):
    return f"<wp:postmeta><wp:meta_key>{escape(k)}</wp:meta_key><wp:meta_value>{cdata(v)}</wp:meta_value></wp:postmeta>"


def item(i, ptype, title="", slug="", link="", status="publish", content="", date="", modified="",
         parent=0, extra=""):
    return ("<item>"
            f"<title>{escape(str(title or ''))}</title><link>{escape(str(link or ''))}</link>"
            f"<content:encoded>{cdata(content)}</content:encoded><excerpt:encoded>{cdata('')}</excerpt:encoded>"
            f"<wp:post_id>{int(i)}</wp:post_id><wp:post_date>{escape(str(date or ''))}</wp:post_date>"
            f"<wp:post_modified>{escape(str(modified or date or ''))}</wp:post_modified>"
            f"<wp:post_name>{escape(str(slug or ''))}</wp:post_name><wp:status>{escape(str(status or ''))}</wp:status>"
            f"<wp:post_parent>{int(parent or 0)}</wp:post_parent><wp:post_type>{escape(ptype)}</wp:post_type>"
            f"{extra}</item>")


def rendered(v):
    """WordPress's public lists give {"rendered": "..."} for title, content and excerpt."""
    return v.get("rendered", "") if isinstance(v, dict) else v


def rest_item(it):
    """Accept items straight from /wp-json/wp/v2/pages or /posts as well as this script's own layout."""
    it = dict(it)
    for k in ("title", "content"):
        if k in it:
            it[k] = rendered(it[k])
    if "modified" not in it and "modified_gmt" in it:
        it["modified"] = it["modified_gmt"]
    for k in ("date", "modified"):
        if isinstance(it.get(k), str):
            it[k] = it[k].replace("T", " ")[:19]
    if not it.get("type") and it.get("link"):
        it["type"] = "page"
    if it.get("type") in ("pages",):
        it["type"] = "page"
    return it


def convert(data):
    site = (data.get("site") or {}).get("url", "").rstrip("/")
    if not site.startswith("http"):
        raise ValueError('site.url is missing or not an address, e.g. "https://example.wordpress.com"')
    items = data.get("items") or []
    if not items:
        raise ValueError("no items: read posts and pages of every status through the connection first")
    out, ids = [], set()
    items = [rest_item(it) for it in items]
    for it in items:
        if "id" not in it or not it.get("type"):
            raise ValueError(f"every item needs an id and a type: {json.dumps(it)[:80]}")
        ids.add(int(it["id"]))
        if RESPONSE_TYPES.match(it["type"]):
            out.append(item(it["id"], it["type"], status=it.get("status", "publish"), date=it.get("date"),
                            parent=it.get("parent")))
            continue
        extra = meta("_thumbnail_id", it["featured_media"]) if it.get("featured_media") else ""
        out.append(item(it["id"], it["type"], it.get("title"), it.get("slug"), it.get("link"),
                        it.get("status", "publish"), it.get("content"), it.get("date"),
                        it.get("modified"), it.get("parent"), extra))
    for m in data.get("media") or []:
        ids.add(int(m["id"]))
        extra = f"<wp:attachment_url>{escape(m.get('url', ''))}</wp:attachment_url>"
        if m.get("alt") is not None:
            extra += meta("_wp_attachment_image_alt", m.get("alt") or "")
        out.append(item(m["id"], "attachment", m.get("title"), m.get("slug") or m.get("title"),
                        m.get("link") or m.get("url"), "inherit", "", m.get("date"), m.get("date"),
                        m.get("parent"), extra))
    next_id = max(ids or {0}) + 100000  # menu items get IDs clear of real content
    for menu in data.get("menus") or []:
        for n, mi in enumerate(menu.get("items") or [], 1):
            next_id += 1
            if mi.get("object_id"):
                extra = (meta("_menu_item_type", "post_type") + meta("_menu_item_object_id", mi["object_id"])
                         + meta("_menu_item_object", mi.get("object", "page")))
            else:
                extra = meta("_menu_item_type", "custom") + meta("_menu_item_url", mi.get("url", ""))
            extra += meta("_menu_item_menu_item_parent", mi.get("parent", 0))
            out.append(item(next_id, "nav_menu_item", mi.get("title"), f"menu-{next_id}", "", "publish",
                            "", "", "", 0, extra))
    title = escape((data.get("site") or {}).get("title", ""))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<rss version="2.0" {NS}><channel><title>{title}</title>'
            f"<pubDate>{formatdate(usegmt=True)}</pubDate><description>Made from a connection</description>"
            f"<wp:base_site_url>{escape(site)}</wp:base_site_url><wp:base_blog_url>{escape(site)}</wp:base_blog_url>"
            + "".join(out) + "</channel></rss>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("content")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.content, encoding="utf-8") as f:
        data = json.load(f)
    try:
        xml = convert(data)
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(f"Can't convert: {e}")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(xml)
    menus = sum(len(m.get("items") or []) for m in data.get("menus") or [])
    print(f"Wrote {a.out}: {len(data['items'])} item(s), {len(data.get('media') or [])} media file(s), "
          f"{menus} menu item(s). Run analyze_export.py on it, with --used-media for the logo and icon.")


if __name__ == "__main__":
    main()
