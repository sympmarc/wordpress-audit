#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Analyze WordPress export (WXR) files and write audit findings as JSON.

Usage:
  python3 -I analyze_export.py EXPORT.xml [MORE.xml ...] --out findings.json
      [--site https://example.org]     override the site address in the export
      [--alias old.example.org]        another hostname for the same site
      [--live-links links.txt]         addresses found in the live header, footer,
                                       menus, widgets and home page, one per line
      [--include-store]                add totals for orders and list coupons

Standard library only. Makes no network requests. Comments, form entries and
customer fields are never written out; those records are only counted. Email
addresses in file names, titles and links are replaced (see wp_audit_common.py).
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_audit_common import has_email, redact  # noqa: E402
from wp_audit_common import EXPORT_PARTLY, contrast  # noqa: E402

PRIVATE_TYPES = re.compile(
    r"^(shop_order.*|shop_subscription|feedback|flamingo_.*|.*_entry|.*_entries|"
    r"nf_sub|wpcf7s|customer.*|user_request|donation.*|give_payment)$")
# Records of what visitors sent through a form. Only their status, date and source page are kept.
RESPONSE_TYPES = re.compile(r"^(feedback|flamingo_inbound|nf_sub|wpcf7s|.*_entry|.*_entries)$")
RESPONSE_STATUS = {"publish": "inbox", "spam": "spam", "flamingo-spam": "spam", "trash": "trash"}
# Parts of the site's design: they appear without anyone linking to them.
STRUCTURE_TYPES = {"wp_template", "wp_template_part", "wp_navigation", "wp_block",
                   "elementor_library", "et_pb_layout", "et_header_layout",
                   "et_body_layout", "et_footer_layout", "fl-builder-template",
                   "bricks_template", "ct_template", "oxy_user_library"}
NOT_CONTENT = STRUCTURE_TYPES | {
    "attachment", "nav_menu_item", "revision", "custom_css", "customize_changeset",
    "oembed_cache", "wp_global_styles", "wp_font_family", "wp_font_face",
    "shop_coupon", "product_variation", "acf-field", "acf-field-group",
    "wpcf7_contact_form", "wpforms", "jetpack_form", "jp_pay_order", "scheduled-action"}
# Themes and frameworks that keep their settings as posts (logo, favicon, layout snippets).
SETTINGS_TYPE = re.compile(r"(framework_post|_theme_options?$|_options?$|^ot_|redux|kirki|theme_settings|"
                           r"^avia_|^et_theme_builder|^generate_|^astra-)", re.I)


def old_post(it, today):
    """A post (not a page) first published over a year ago: text-pattern leads there are often about the topic."""
    published = (it.get("date") or "")[:10]
    return it.get("type") == "post" and bool(published) and not published.startswith("0000") \
        and published < f"{today.year - 1}{today.isoformat()[4:]}"


def not_content(t):
    return t in NOT_CONTENT or bool(SETTINGS_TYPE.search(t or ""))


SYSTEM_SLUG = re.compile(
    r"^(cart|basket|checkout|my-account|account|shop|store|log-?in|log-?out|register|"
    r"lost-password|reset-password|members?|profile|search|404|"
    r"(order-)?(thank-you|thanks|confirmation|received).*|.*-confirmation|"
    r"unsubscribe|refund_returns)(-\d+)?$")
SYSTEM_SHORTCODE = re.compile(
    r"\[(woocommerce_(cart|checkout|my_account)|.*login.*|.*register.*)\b|"
    r"wp:woocommerce/(cart|checkout)\b", re.I)
TEST_PAGE = re.compile(
    r"(^|[\s_\-(])(test|testing|draft|template|sample|placeholder|lorem|dummy|copy|"
    r"backup|temp|tmp|untitled|do not use|delete)([\s_\-)\d]|$)"
    r"|\(old\)|[-_ ]old$|\bold[\s_-](version|copy|page|site|home)\b|\bmock-?ups?\b|\bstaging\b|[\s_-]beta(\s*\d*)$", re.I)  # "old" only as a version marker (#174)
# Spam vocabulary on published pages (#173): pharmacy, gambling, loans, essay mills and the like.
SPAM_WORDS = re.compile(  # enough on its own, even in a title
    r"\b(viagra|cialis|levitra|sildenafil|tadalafil|kamagra|erectile|ED (?:medicines?|meds|pills|drugs)|"
    r"online pharmacy|pharmacy online|(?:buy|order)\b.{0,25}\b(?:medicines?|pills|meds|tablets)|without (?:a )?prescription|"
    r"slot online|judi|togel|poker online|payday loans?|essay writing|write my essay|replica watches|"
    r"crypto casino|betting tips|weight loss pills)\b", re.I)
SPAM_HINTS = re.compile(r"\b(casino|escort|pharmacy|betting|slots?|loans?)\b", re.I)  # only with others: real places use them
VAGUE = {"click here", "here", "read more", "more", "learn more", "link", "this link",
         "this", "click", "see more", "more info", "info", "details", "continue",
         "continue reading", "download", "go", "view", "view more"}
CORE_SHORTCODES = {"caption", "wp_caption", "gallery", "audio", "video", "playlist", "embed"}
RISKY_FILE = re.compile(
    r"\.(csv|tsv|xlsx?|xlsm|ods|zip|tar|gz|tgz|rar|7z|sql|bak|json|xml|mdb|accdb)$", re.I)
MEDIA_KEY = re.compile(
    r"thumb|image|img|logo|icon|gallery|attach|photo|banner|background|file|media|picture|video|audio|pdf",
    re.I)
# Alt text that is a file name or a camera or upload name says nothing to a screen reader user.
CAMERA_NAME = re.compile(
    r"^(img|dsc|dscn|dscf|dcim|pxl|pict|mvimg|gopr|sam|wp|photo|image|screenshot|screen shot|scan)"
    r"[ _-]?\d[\w -]*$|^\d{4,}([ _-]\d+)*$|^[a-f0-9-]{20,}$", re.I)
IMAGE_EXT = re.compile(r"\.(jpe?g|png|gif|webp|avif|heic|tiff?|bmp|svg)$", re.I)
# Settings whose numbers are not image IDs (counts, sizes and lengths in serialized data).
NOT_MEDIA_META = {"_wp_attachment_metadata", "tagazine-media"}
SERIAL_ID = re.compile(
    r's:\d+:"(?:id|ID|attachment_id|image_id|media_id|imageID|mediaId|thumbnail_id)";(?:i:(\d+)|s:\d+:"(\d+)")')


def file_name_alt(alt, src):
    """Whether alt text is just the image's file name, or a camera or upload name like IMG_1276."""
    a = " ".join(alt.split()).strip()
    if not a:
        return False
    norm = lambda x: re.sub(r"[\s_.-]+", " ", IMAGE_EXT.sub("", x)).strip().lower()
    stem = norm(media_key(src).rsplit("/", 1)[-1]) if src else ""
    # A matching file name counts only when it looks like one: "Lighthouse" for lighthouse.jpg is fine.
    named = stem and norm(a) == stem and re.search(r"[-_\d]", a) and " " not in a
    return bool(IMAGE_EXT.search(a) or CAMERA_NAME.match(a) or named)


# Hosts no visitor can reach: left over from an old server or platform.
PRIVATE_HOST = re.compile(r"^(localhost|[^.]+|.+\.(local|internal|lan|intranet|corp|home)|10\.\d+\.\d+\.\d+|"
                          r"192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|127\.\d+\.\d+\.\d+)(:\d+)?$", re.I)
OLD_PICTURE_PATH = re.compile(r"/_layouts/|/Lists/|/SiteAssets/|/PublishingImages/|/Style%20Library/|/Style Library/", re.I)
OLD_PLATFORM_PATH = re.compile(r"\.aspx\b|/_layouts/|/Lists/|/cgi-bin/|\.cfm\b|\.asp\b|\.jsp\b|\.nsf\b", re.I)
# Windows Live Writer / SkyDrive file names carry an account code such as "0003bffd870ea14f@live.com".
LIVE_ID = re.compile(r"(?<![0-9a-z])[0-9a-f]{12,}@(live|hotmail|msn|outlook)\.com", re.I)
# Example hosts in tutorials and documentation: visitors can't open them, but they illustrate steps.
EXAMPLE_HOSTS = re.compile(r"^(localhost|server|servername|yourserver(name)?|yoursite|your-?server|myserver|intranet|"
                           r"example|contoso|fabrikam|litwaredemo|spvm|sharepoint|portal|mysite|machinename|host|"
                           r"yourdomain|domain|site|tenant|mytenant)(:\d+)?$", re.I)
# A well-known public site's name with no dot: almost always a mistyped link ("http://twitter/name").
MISTYPED_SITES = {"twitter", "facebook", "youtube", "linkedin", "github", "instagram", "google", "bing", "wikipedia",
                  "flickr", "slideshare", "vimeo", "pinterest", "reddit", "medium", "microsoft", "amazon"}
CLOSED_SERVICES = ("plus.google.com", "picasaweb.google.com", "delicious.com", "del.icio.us", "stumbleupon.com",
                   "vine.co", "friendfeed.com", "posterous.com", "technorati.com", "orkut.com", "upcoming.yahoo.com",
                   "photobucket.com/albums", "geocities.com")
BLOCK_RE = re.compile(r"<!--\s+wp:([a-z0-9][a-z0-9-]*)/([a-z0-9][a-z0-9-]*)")
SITE_IMAGE = re.compile(r"(^|/)cropped-|_site_icon\.(png|jpe?g|webp|gif)$|(^|/)site[-_]?icon[-_.]", re.I)
PLACEHOLDER = re.compile(r"\{\s*[\w .-]{0,30}(placeholder|insert|your[ _]|first[ _]name|company|title|name)[\w .-]{0,30}\}"
                         r"|\[\s*insert [^\]]{1,40}\]|\blorem ipsum\b|\byour (text|title|content|headline) here\b", re.I)
SALE = re.compile(r"\b(black friday|cyber monday|holiday sale|christmas sale|summer sale|spring sale|prime day|"
                  r"end of year sale|new year sale|giveaway)\b", re.I)
MENTIONS_FORM = re.compile(r"\b(form below|fill (out|in) (the|this) form|complete (the|this) form|request form|"
                           r"application form|registration form|sign[- ]?up form)\b", re.I)
HAS_FORM = re.compile(r"<form|\[(contact-form|gravityform|wpforms|formidable|ninja_form|contact-form-7|cf7|caldera|"
                      r"fluentform|forminator|mc4wp)|wp:(jetpack/contact-form|gravityforms|wpforms|formidable|"
                      r"ninja-forms|fluentfom|forminator)|docs\.google\.com/forms|forms\.office\.com|<iframe|typeform", re.I)
# Forms in content, to list where they are. HAS_FORM is broader: it also counts embedded frames.
FORM_SHORTCODE = re.compile(r"""(?<!\[)\[(contact-form|contact-form-7|cf7|gravityform|wpforms|formidable|ninja_forms?|"""
                            r"""caldera_form|fluentform|forminator_form|mc4wp_form)(?=[\s\]/])((?:"[^"]*"|'[^']*'|[^\]"'])*)\]""",
                            re.I)
FORM_BLOCK = re.compile(r"<!--\s*wp:(jetpack/contact-form|(?:contact-form-7|gravityforms|wpforms|formidable|ninja-forms|"
                        r"fluentfom|forminator)/[\w-]+)(?![\w/-])(.*?)-->", re.S)
SYNCED_BLOCK = re.compile(r'<!--\s*wp:block\s+\{[^}]*?"ref":\s*(\d+)')
FORM_PLUGINS = {"contact-form-7": "Contact Form 7", "cf7": "Contact Form 7", "gravityform": "Gravity Forms",
                "gravityforms": "Gravity Forms", "wpforms": "WPForms", "formidable": "Formidable",
                "ninja_form": "Ninja Forms", "ninja_forms": "Ninja Forms", "ninja-forms": "Ninja Forms",
                "caldera_form": "Caldera Forms", "fluentform": "Fluent Forms", "fluentfom": "Fluent Forms",
                "forminator_form": "Forminator", "forminator": "Forminator", "mc4wp_form": "Mailchimp sign-up"}
SHORTCODE_FORM = "Jetpack [contact-form] shortcode"
SEO_TITLE_KEYS = ("_yoast_wpseo_title", "rank_math_title", "_aioseo_title", "_seopress_titles_title")


# Taxonomies whose usual address differs from their name.
TERM_BASES = {"post_tag": "tag", "product_cat": "product-category", "product_tag": "product-tag"}
HTTP_KIND = "http:// links to this site"
POSSIBLE_ARCHIVE = "Possibly a listing page for a category, tag or similar term"
ARCHIVE_PATH = re.compile(
    r"/(category|tag|author|feed|page|product-category|product-tag|wp-admin|wp-json|"
    r"wp-includes|wp-login\.php|wp-content|comments|search|xmlrpc\.php|sitemap[^/]*)(/|$)|"
    r"^(/blog)?/\d{4}(/\d{1,2}){0,2}$", re.I)
URL_RE = re.compile(r"https?://[^\s\"'<>\\\])}|]+")
# Block settings live in HTML comments (<!-- wp:name {...} -->). Addresses there aren't links
# visitors see, but media named there (backgrounds, galleries) is still in use.
HTML_COMMENT = re.compile(r"(?s)<!--.*?-->")
# Curly and straight quotes as HTML entities: the public lists return page-builder shortcodes with them (#219).
ENTITY_QUOTE = re.compile(r"&(#8220|#8221|#8243|#8242|#8216|#8217|#039|#34|#x201[cdCD]|quot);")
# A shortcode's link setting holding a bare domain, with no https://: it becomes a relative link to nowhere (#219).
BARE_URL_ATTR = re.compile(r"""\b\w*(?:url|link)=["\u201c\u201d]\s*((?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|edu|gov|us|info|biz|co|io)(?:/[^"\s\u201d\]]*)?)\s*["\u201c\u201d]""", re.I)
CODE_BLOCK = re.compile(r"(?is)<(pre|code|script|style)\b.*?</\1>")
CODE_SHORTCODE = re.compile(r"(?is)\[(sourcecode|code|source|sh|php|js|javascript|html|css|xml|sql|csharp|"
                            r"powershell|bash|text)\b[^\]]*\].*?\[/\1\]")
SHORTCODE_RE = re.compile(r"(?<!\[)\[([a-zA-Z][\w\-]{2,})(?:\s[^\]\[]*)?/?\](?!\()")



PLUGIN_ROUTES = {  # content type in the export: the plugin's own addresses, which aren't items (#197)
    "tribe_events": r"^/(events|event|venue|organizer|series)(/|$)|[?&](ical|outlook-ical)=1|[?&]tribe[-_]",
    "product": r"^/(shop|cart|checkout|my-account|product-category|product-tag)(/|$)|[?&]add-to-cart=",
    "forum": r"^/(forums?|topics?|replies)(/|$)",
    "topic": r"^/(forums?|topics?|replies)(/|$)",
}


def plugin_routes(types):
    pats = [p for t, p in PLUGIN_ROUTES.items() if types.get(t)]
    return re.compile("|".join(f"(?:{p})" for p in pats), re.I) if pats else None

class CleanXML:
    """File wrapper that drops control characters XML forbids."""
    BAD = bytes(list(range(0, 9)) + [11, 12] + list(range(14, 32)))

    def __init__(self, path):
        self.f = open(path, "rb")
        self.head = True

    def read(self, n=65536):
        data = self.f.read(n if n and n > 0 else -1)
        if self.head:
            prolog = data.split(b"<rss", 1)[0]
            if b"<!DOCTYPE" in prolog or b"<!ENTITY" in prolog:
                raise ValueError("unexpected DOCTYPE; this is not a normal WordPress export")
            data = data.lstrip()
            self.head = False
        return data.translate(None, self.BAD)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def text(el):
    return (el.text or "").strip()


def load(paths):
    site, items, private, orders, problems = {}, {}, Counter(), [], []
    dates, terms, responses = [], defaultdict(set), []
    for path in paths:
        seen, dated = 0, False
        src = CleanXML(path)
        try:
            for _, el in ET.iterparse(src, events=("end",)):
                name = local(el.tag)
                if name in ("base_site_url", "base_blog_url"):
                    url = text(el)
                    if site.get(name, url) != url:
                        problems.append(f"{path} is from {url}, not {site[name]}")
                    site.setdefault(name, url)
                elif name == "pubDate" and not seen and not dated and text(el):
                    dated = True  # the first one is the export's own date
                    dates.append(text(el))
                elif name in ("category", "tag", "term"):
                    read_term(el, terms)
                if name != "item":
                    continue
                seen += 1
                it = read_item(el)
                el.clear()
                if PRIVATE_TYPES.match(it["type"]):
                    private[(it["type"], it["status"])] += 1
                    if RESPONSE_TYPES.match(it["type"]):
                        responses.append((it["type"], it["status"], it["date"][:10], it["parent"]))
                    if it["type"] == "shop_order":
                        m = dict(it["meta"])
                        orders.append((it["date"][:7], it["status"],
                                       m.get("_payment_method_title") or m.get("_payment_method") or "unknown",
                                       m.get("_order_total", ""), m.get("_customer_ip_address", "")))
                    continue
                items[it["id"]] = it
        except ET.ParseError as e:
            problems.append(f"{path}: reading stopped after {seen} items ({e}). "
                            "The export is probably cut short; results are incomplete.")
        except ValueError as e:
            problems.append(f"{path}: {e}")
        if not seen:
            problems.append(f"{path}: no content items found")
    return site, items, private, orders, problems, dates, terms, responses


def read_term(el, terms):
    """Note a category, tag, series or other term: {slug: {taxonomy, ...}}."""
    if el.get("domain"):  # on an item
        slug, tax = el.get("nicename") or "", el.get("domain")
    else:  # in the export's own list
        f = {local(c.tag): text(c) for c in el}
        slug = f.get("category_nicename") or f.get("tag_slug") or f.get("term_slug") or ""
        tax = f.get("term_taxonomy") or ("category" if "category_nicename" in f else "post_tag")
    if slug and tax != "nav_menu":
        terms[unquote(slug).lower()].add(tax.lower())


def read_item(el):
    it = {"id": "", "title": "", "link": "", "slug": "", "status": "", "type": "",
          "date": "", "modified": "", "content": "", "excerpt": "", "file": "",
          "parent": "0", "meta": [], "comment_status": "", "comments": []}
    simple = {"title": "title", "link": "link", "post_id": "id", "post_name": "slug",
              "status": "status", "post_type": "type", "post_date": "date",
              "post_modified": "modified", "attachment_url": "file", "post_parent": "parent"}
    for ch in el:
        name = local(ch.tag)
        if name == "encoded":
            it["excerpt" if "excerpt" in ch.tag else "content"] = ch.text or ""
        elif name in simple:
            it[simple[name]] = text(ch)
        elif name == "comment_status":
            it["comment_status"] = text(ch)
        elif name == "comment":
            c = {local(x.tag): text(x) for x in ch if local(x.tag) in ("comment_approved", "comment_type", "comment_date")}
            it["comments"].append((c.get("comment_approved", ""), c.get("comment_type", ""), c.get("comment_date", "")))
        elif name == "postmeta":
            k = v = ""
            for m in ch:
                if local(m.tag) == "meta_key":
                    k = text(m)
                elif local(m.tag) == "meta_value":
                    v = m.text or ""
            it["meta"].append((k, v))
    it["title"] = re.sub(r"<[^>]+>", "", it["title"])
    return it


POOR_ALT = re.compile(r"\s*(an? )?(image|picture|photo|photograph|graphic|screenshot|pic) of\b", re.I)
BLOCK_ATTRS = re.compile(r"<!--\s*wp:([\w/-]+)\s+(\{.*?\})\s*/?-->", re.S)
DOCUMENT = re.compile(r"\.(pdf|docx?|pptx?|xlsx?|odt|ods|odp|rtf)$", re.I)
NOTICE = re.compile(r"flyer|flier|notice|newsletter|schedule|hours|agenda|event|poster|announce|closing|closed|"
                    r"calendar|program|brochure|bulletin", re.I)
DOC_ROWS = 60
ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
FAKE_BULLET = re.compile(r"\s*[\u2022\u00b7\u25aa\u25e6\u2023\u2013\u2014*-]\s+\S")


class Page(HTMLParser):
    """Collect links, images, headings, tables and iframes from page content."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs, self.srcs = [], []
        self.no_alt, self.blank_alt, self.bare_linked, self.file_alt = [], [], [], []
        self.headings, self.vague, self.url_text = [], [], []
        self.tables_no_header = self.frames_no_title = 0
        self.a = None
        self.tables = []
        self.empty_links = 0
        # 1.9.0 accessibility checks (#153, #123)
        self.no_text_links, self.empty_headings, self.fake_lists, self.new_window = [], 0, 0, 0
        self.alts = []  # (alt, src) for site-wide repeats
        self.media_embeds = 0
        self.inline_colors = []  # (text color, background color) set on one element
        self.h = None  # text of the heading being read
        self.p = None  # lines of the paragraph being read
        self.bullet_run = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("style"):
            self.handle_starttag_style(a)
        if tag == "a":
            self.close_link()
            href = (a.get("href") or "").strip()
            if "href" in a and href in ("", "#") and not a.get("role") and not a.get("aria-controls") \
                    and not a.get("data-toggle") and "toggle" not in (a.get("class") or ""):
                self.empty_links += 1  # a link or button that goes nowhere
            if a.get("href"):
                self.hrefs.append(a["href"])
                self.a = {"text": "", "label": a.get("aria-label") or a.get("title") or "",
                          "alt": "", "img": None, "href": a["href"],
                          "hidden": (a.get("aria-hidden") or "").lower() == "true",
                          "blank": (a.get("target") or "").lower() == "_blank"}
        elif tag == "img":
            src = a.get("src") or ""
            self.srcs.append(src)
            for part in (a.get("srcset") or "").split(","):
                if part.strip():
                    self.srcs.append(part.split()[0])
            alt = a.get("alt")
            if alt and alt.strip():
                self.alts.append((" ".join(alt.split()), src))
                if self.h is not None:
                    self.h += alt
            if self.a is not None:
                self.a["img"] = src
                self.a["alt"] += alt or ""
            if alt is None:
                self.no_alt.append(src)
            elif not alt.strip() and self.a is None:
                self.blank_alt.append(src)
            elif file_name_alt(alt, src):
                self.file_alt.append(alt.strip())
        elif tag in ("source", "video", "audio", "embed", "iframe"):
            if a.get("src"):
                self.srcs.append(a["src"])
            if a.get("poster"):
                self.srcs.append(a["poster"])
            if tag == "iframe" and not (a.get("title") or "").strip():
                self.frames_no_title += 1
            if tag in ("video", "audio") or re.search(r"youtube\.com|youtu\.be|vimeo\.com|wistia|soundcloud",
                                                     a.get("src") or "", re.I):
                self.media_embeds += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
            self.h = a.get("aria-label") or ""
        elif tag == "p":
            self.p = [""]
        elif tag == "br" and self.p is not None:
            self.p.append("")
        elif tag == "table":
            self.tables.append(False)
        elif tag == "th" and self.tables:
            self.tables[-1] = True

    def handle_starttag_style(self, a):
        style = (a.get("style") or "").lower()
        fg = re.search(r"(?<![-\w])color\s*:\s*(#[0-9a-f]{3,6})\b", style)
        bg = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-f]{3,6})\b", style)
        if fg and bg:
            self.inline_colors.append((fg.group(1), bg.group(1)))

    def handle_data(self, data):
        if self.h is not None:
            self.h += data
        if self.p is not None:
            self.p[-1] += data
        if self.a is not None:
            self.a["text"] += data

    def close_link(self):
        a, self.a = self.a, None
        if not a:
            return
        words = " ".join(ZERO_WIDTH.sub("", a["text"]).split())
        if a["blank"] and not re.search(r"new (window|tab)|opens? in", f"{words} {a['label']}", re.I):
            self.new_window += 1
        if a["img"] is None and not words and not a["label"].strip() and not a["hidden"] \
                and not a["href"].startswith("#"):
            self.no_text_links.append(a["href"])  # read out as an address, or nothing (#123)
        if a["img"] is not None and not (words or a["alt"].strip() or a["label"].strip()):
            self.bare_linked.append(a["img"])
            if a["img"] in self.no_alt:  # report it once, as a linked image
                self.no_alt.remove(a["img"])
        if words.lower().strip(" .>»→…:") in VAGUE and not a["label"]:
            self.vague.append(words)
        elif re.match(r"(https?://|www\.)\S+$", words):
            self.url_text.append(words)

    def handle_endtag(self, tag):
        if re.fullmatch(r"h[1-6]", tag) and self.h is not None:
            if not ZERO_WIDTH.sub("", self.h).strip():
                self.empty_headings += 1
            self.h = None
        elif tag == "p" and self.p is not None:
            bullets = sum(1 for line in self.p if FAKE_BULLET.match(line))
            if bullets >= 2:
                self.fake_lists += 1  # several typed bullets in one paragraph
                self.bullet_run = 0
            elif bullets == 1 and len([x for x in self.p if x.strip()]) == 1:
                self.bullet_run += 1  # one typed bullet per paragraph: a list made of paragraphs
                if self.bullet_run == 2:
                    self.fake_lists += 1
            else:
                self.bullet_run = 0
            self.p = None
        if tag == "a":
            self.close_link()
        elif tag == "table" and self.tables and not self.tables.pop():
            self.tables_no_header += 1

    def done(self):
        self.close()
        self.close_link()
        return self


def readable(url):
    """False for an address Python can't parse, such as one with a placeholder host in brackets."""
    try:
        urlsplit(url)
        return True
    except ValueError:
        return False


def media_key(url):
    try:
        path = unquote(urlsplit(url.replace("&amp;", "&")).path)
    except ValueError:
        path = url
    m = re.search(r"/(?:uploads|files)/(.+)$", path)
    path = m.group(1) if m else path.rsplit("/", 1)[-1]
    stem, dot, ext = path.rpartition(".")
    if not dot:
        return path
    for _ in range(3):
        stem = re.sub(r"(-\d+x\d+|-scaled|-rotated|-e\d{10,})$", "", stem)
    return stem + "." + ext.lower()


def short(url):
    return unquote(url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]) or url


def examples(values, n=3):
    uniq = list(dict.fromkeys(short(v) if "/" in v else v for v in values if v))
    more = f" and {len(uniq) - n} more" if len(uniq) > n else ""
    return ", ".join(uniq[:n]) + more


class Audit:
    def __init__(self, site, items, aliases, live_links, terms=None, classic_theme=False):
        self.items = items
        self.terms = terms or {}
        base = site.get("base_blog_url") or site.get("base_site_url") or ""
        self.base = base.rstrip("/")
        self.hosts = {self.host(self.base)} | {self.host(a) for a in aliases}
        self.hosts.discard("")
        # WordPress.com also serves uploads from <site>.files.wordpress.com/YYYY/MM/...; widgets and
        # old post settings use that form. Read it as the site's own wp-content/uploads address.
        self.wpcom_files = {h.split(".")[0] for h in self.hosts
                            if h.endswith(".wordpress.com") and h.count(".") == 2}
        self.home = self.path(self.base + "/")
        self.live_links = live_links
        self.tested, self.tested_on, self.redirects = {}, "", []  # links tested while collecting (#187)
        # A navigation block (wp_navigation post) shows only on block themes. With a classic theme,
        # or when the live header and footer were checked, it can't be counted as a way in.
        self.nav_not_shown = classic_theme or bool(live_links)
        self.tabs = defaultdict(list)
        self.by_path, self.hidden_path = {}, {}
        for it in items.values():
            if it["type"] in ("nav_menu_item", "attachment") or not it["link"]:
                continue
            if urlsplit(it["link"]).query:
                continue
            (self.by_path if it["status"] == "publish" else self.hidden_path)[
                self.path(it["link"])] = it["id"]
        # Drafts have no final address in an export, so match them by slug.
        self.hidden_slug = {it["slug"].lower(): it["id"] for it in items.values()
                            if it["slug"] and not not_content(it["type"])
                            and it["status"] not in ("publish", "inherit")}
        self.file_pages = {self.path(it["link"]): it["id"] for it in items.values()
                           if it["type"] == "attachment" and it["link"]
                           and not urlsplit(it["link"]).query}
        self.menu_parents = {v for it in items.values() if it["type"] == "nav_menu_item"
                             for k, v in it["meta"] if k == "_menu_item_menu_item_parent"}
        self.pub = {i: it for i, it in items.items() if it["status"] == "publish"}
        self.content = {i: it for i, it in self.pub.items() if not not_content(it["type"])}
        self.suspects = defaultdict(lambda: {"why": "", "from": []})
        self.insecure = Counter()
        self.edges = defaultdict(set)
        self.media_used, self.media_ids = set(), set()
        self.outside = defaultdict(set)  # address on another site -> titles of public pages linking to it
        self.private_links = defaultdict(set)  # host no visitor can reach -> pages
        self.broken_pictures = defaultdict(set)  # host of pictures that can't load -> pages (#122)
        self.old_paths = defaultdict(set)      # another platform's path pattern on the site's own address -> pages
        self.unreadable = defaultdict(set)     # addresses that can't be parsed (placeholders like [your blog URL]) -> pages
        self.empty_link_pages = []
        self.pages_parsed = {}
        self.pages = {}

    @staticmethod
    def host(url):
        # A placeholder such as "http://[your blog URL]/" reads as a broken IPv6 address: no host.
        try:
            h = urlsplit(url if "//" in url else "//" + url).hostname or ""
        except ValueError:
            return ""
        return h[4:] if h.startswith("www.") else h

    @staticmethod
    def path(url):
        try:
            return unquote(urlsplit(url).path).rstrip("/").lower() or "/"
        except ValueError:
            return "/"

    def add(self, tab, priority, item, link, problem, fix, evidence, kind=None):
        """kind groups rows that are the same problem on different pages; it is scored once."""
        row = {"priority": priority, "item": item or "(no title)", "link": link, "problem": problem,
               "fix": fix, "evidence": evidence, "kind": kind or item or "(no title)"}
        if has_email(link):
            row["link"] = ""  # a changed address would lead nowhere
            row["evidence"] = f"{evidence} The link is left out: it contains an email address.".strip()
        self.tabs[tab].append({k: redact(v) for k, v in row.items()})

    def edit(self, it):
        return f"{self.base}/wp-admin/post.php?post={it['id']}&action=edit"

    def files_address(self, url):
        """<site>.files.wordpress.com/2010/08/a.jpg -> <site>.wordpress.com/wp-content/uploads/2010/08/a.jpg"""
        m = re.match(r"(?i)(https?:)?//([a-z0-9-]+)\.files\.wordpress\.com/(\d{4}/\d{2}/.*)$", url)
        if m and m.group(2).lower() in self.wpcom_files:
            return f"{m.group(1) or 'https:'}//{m.group(2)}.wordpress.com/wp-content/uploads/{m.group(3)}"
        return url

    def resolve(self, url, source):
        """Return the ID of the item an address points to, noting suspects."""
        url = self.files_address(url.strip().replace("&amp;", "&").replace("&#038;", "&").rstrip(".,;"))
        if not url or url.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "{", "[")):
            return None
        try:
            full = urljoin(source["link"] or self.base + "/", url)
            parts = urlsplit(full)
            host = self.host(full)
        except ValueError:
            return None
        if parts.scheme not in ("http", "https") or host not in self.hosts:
            return None
        if parts.scheme == "http" and self.base.startswith("https"):
            self.insecure[source["id"]] += 1
        q = parse_qs(parts.query)
        for key in ("page_id", "p", "post"):
            if q.get(key) and q[key][0] in self.items:
                return self.target(q[key][0], full, source)
        path = self.path(full)
        if "/uploads/" in path or path.startswith("/files/"):
            self.media_used.add(media_key(full))
            return None
        if path in self.by_path:
            return self.by_path[path]
        if path in self.file_pages:
            self.media_ids.add(self.file_pages[path])
            return None
        if path in self.hidden_path:
            return self.target(self.hidden_path[path], full, source)
        if path == self.home or ARCHIVE_PATH.search(path):
            return None
        slug = path.rsplit("/", 1)[-1]
        if slug in self.hidden_slug:
            return self.target(self.hidden_slug[slug], full, source)
        archive = self.archive_page(path)
        if archive != "yes":
            self.suspect(full, POSSIBLE_ARCHIVE if archive == "maybe" else
                         "No published item in the export has this address", source)
        return None

    def archive_page(self, path):
        """Whether an address is the listing for a term in the export (a category, tag, series and so on)."""
        parts = [p for p in path.split("/") if p]
        taxes = self.terms.get(parts[-1], ()) if parts else ()
        if not taxes:
            return "no"
        bases = {b for t in taxes for b in (t, t.replace("_", "-"), TERM_BASES.get(t, t))}
        return "yes" if bases & set(parts[:-1]) else "maybe"

    def target(self, pid, url, source):
        st = self.items[pid]["status"]
        if st not in ("publish", "inherit"):
            self.suspect(url, f"Points to an item that is not public (status: {st})", source)
        return pid

    def suspect(self, url, why, source):
        s = self.suspects[url.split("#")[0]]
        s["why"] = why
        s["from"].append(source["title"] or source["type"])
        if source.get("link") and source.get("type") not in ("menu", ""):
            s.setdefault("pages", []).append(source["link"])

    def scan(self):
        for it in self.items.values():
            t = it["type"]
            if t == "nav_menu_item":
                if it["status"] == "publish":
                    self.menu_item(it)
                continue
            public = it["status"] == "publish" or t in STRUCTURE_TYPES
            body = it["content"] + "\n" + it["excerpt"]
            page = Page()
            try:
                page.feed(body)
                page.done()
            except Exception as e:  # malformed markup must not stop the audit
                print(f"note: could not fully read item {it['id']}: {e}", file=sys.stderr)
            self.pages[it["id"]] = page
            blob = [body] + [v for k, v in it["meta"] if v and not k.startswith("_wp_attachment")
                             and k not in ("_edit_lock", "_wp_attached_file")]
            urls = set(page.hrefs)
            blob[0] = CODE_BLOCK.sub(" ", CODE_SHORTCODE.sub(" ", blob[0]))
            in_settings = {u for c in HTML_COMMENT.findall(blob[0])
                           for u in URL_RE.findall(c.replace("\\/", "/"))}
            blob[0] = HTML_COMMENT.sub(" ", blob[0])
            for part in blob:
                flat = ENTITY_QUOTE.sub(" ", part.replace("\\/", "/"))  # page-builder shortcode quotes (#219)
                urls.update(u for u in URL_RE.findall(flat) if "/wp-json/" not in u)
                urls.update(re.findall(r"""href=\\?["'](/[^"'\\]*)""", flat))
            # Media used by drafts counts as used; it is wanted by someone.
            if t == "attachment":
                continue
            for u in list(urls) + page.srcs + list(in_settings):
                if re.search(r"/(uploads|files)/", u):
                    self.media_used.add(media_key(u))
            self.media_refs(it, body)
            if not public:
                continue
            where = it["title"] or it["link"]
            for u in page.srcs:  # pictures from a server no visitor can reach, or an old platform's paths (#122)
                u = u.strip().replace("&amp;", "&")
                if re.match(r"https?://", u, re.I) and readable(u):
                    h = self.host(u)
                    if (PRIVATE_HOST.match(h) and not EXAMPLE_HOSTS.match(h)) or \
                            (h == self.host(self.base) and OLD_PICTURE_PATH.search(u)):
                        self.broken_pictures[h].add(where)
            for u in page.hrefs:
                u = u.strip().replace("&amp;", "&").rstrip(".,;")
                if not re.match(r"https?://", u, re.I):
                    continue
                where = it["title"] or it["link"]
                if not readable(u):
                    self.unreadable[u[:80]].add(where)
                    continue
                h = self.host(u)
                if PRIVATE_HOST.match(h):
                    self.private_links[h].add(where)
                elif h in self.hosts:
                    m = OLD_PLATFORM_PATH.search(u)
                    if m:
                        self.old_paths[m.group(0).lower()].add(where)
                elif not h.endswith((".files.wordpress.com", "gravatar.com")):
                    self.outside[u.split("#")[0]].add(where)
            for u in urls:
                pid = self.resolve(u, it)
                if pid and pid != it["id"]:
                    self.edges[it["id"]].add(pid)
            for pid in re.findall(r'wp:navigation-link \{[^}]*?"id":(\d+)', body):
                if pid in self.items:
                    self.edges[it["id"]].add(pid)
        for u in self.live_links:
            pid = self.resolve(u, {"id": "live", "link": self.base + "/",
                                   "title": "Live header, footer or home page", "type": ""})
            if pid:
                self.edges["live"].add(pid)

    def media_refs(self, it, body):
        self.media_ids.update(re.findall(r"wp-image-(\d+)", body))
        self.media_ids.update(re.findall(r'"(?:id|mediaId|imageID|image_id)":"?(\d+)', body))
        for group in re.findall(r"""ids=["']?([\d,\s]+)""", body) + re.findall(r'"ids":\[([\d,\s]+)\]', body):
            self.media_ids.update(re.findall(r"\d+", group))
        if re.search(r"\[gallery(?![^\]]*\bids=)", body):  # old galleries show attached files
            self.media_ids.update(x["id"] for x in self.items.values()
                                  if x["type"] == "attachment" and x["parent"] == it["id"])
        for k, v in it["meta"]:
            if not v or not MEDIA_KEY.search(k) or k in NOT_MEDIA_META:
                continue
            if re.match(r"[aOs]:\d+:", v.strip()):
                # Serialized data: its counts, lengths and sizes are not IDs. Take only values
                # stored under an ID key (image addresses are picked up with the other links).
                self.media_ids.update(a or b for a, b in SERIAL_ID.findall(v[:20000]))
            else:  # a single ID, or a list of them
                self.media_ids.update(re.findall(r"\b\d{1,9}\b", v[:20000]))

    def menu_item(self, it):
        m = dict(it["meta"])
        label = it["title"]
        url = m.get("_menu_item_url", "")
        if m.get("_menu_item_type") == "post_type":
            pid = m.get("_menu_item_object_id", "")
            tgt = self.items.get(pid)
            if not tgt:
                return
            label = label or tgt["title"]
            if tgt["status"] == "publish":
                self.edges["menu"].add(pid)
            else:
                self.add("Broken links", "High", f"Menu item: {label}", self.base + "/wp-admin/nav-menus.php",
                         f"The menu points to a page that is not public (status: {tgt['status']}).",
                         "Publish the page or remove it from the menu.", f"Menu item {it['id']}, page {pid}",
                         "Menu items pointing to pages that are not public")
        elif url.strip() in ("#", ""):
            if m.get("_menu_item_type") == "custom" and it["id"] not in self.menu_parents:
                self.add("Broken links", "Low", f"Menu item: {label}", self.base + "/wp-admin/nav-menus.php",
                         "The menu item goes nowhere (#) and has no submenu.",
                         "Give it a page or remove it.",
                         f"Menu item {it['id']}", "Menu items that go nowhere")
        else:
            pid = self.resolve(url, {"id": it["id"], "link": self.base + "/",
                                     "title": f"Menu item: {label}", "type": "menu"})
            if pid:
                self.edges["menu"].add(pid)

    def unlinked(self, have_menus):
        roots = {"menu", "live"}
        # Posts, events and products are normally reached through archive listings.
        roots |= {i for i, it in self.content.items() if it["type"] != "page"}
        roots |= {i for i, it in self.items.items() if it["type"] in STRUCTURE_TYPES}
        home_id = self.by_path.get(self.home)
        if home_id:
            roots.add(home_id)
        nav = {i for i, it in self.items.items() if it["type"] == "wp_navigation"}

        def reach(start):
            seen, queue = set(start), list(start)
            while queue:
                for nxt in self.edges.get(queue.pop(), ()):
                    if nxt not in seen:
                        seen.add(nxt)
                        queue.append(nxt)
            return seen
        reached = reach(roots - nav)
        via_nav = reach(roots) - reached
        inbound = defaultdict(set)
        for src, targets in self.edges.items():
            for t in targets:
                inbound[t].add(src)
        source = "content" + (" or menus" if have_menus else "") + \
                 (" or the live header, footer and home page" if self.live_links else "")
        counts = Counter()
        for i, it in sorted(self.content.items(), key=lambda kv: kv[1]["title"].lower()):
            if it["type"] != "page":
                continue
            system = SYSTEM_SLUG.match(it["slug"]) or SYSTEM_SHORTCODE.search(it["content"])
            test = TEST_PAGE.search(it["title"]) or TEST_PAGE.search(it["slug"])
            dated = f"last edited {(it['modified'] or it['date'])[:10]}"
            if system:
                if i not in reached:
                    counts["system"] += 1
                    self.add("Unlinked pages", "Info", it["title"], it["link"],
                             "System page with no links to it (cart, checkout, account, confirmation or similar).",
                             "Usually correct. Do not delete without checking which plugin uses it.", dated,
                             "System pages with no links (usually fine)")
            elif test:
                counts["test"] += 1
                linked = "It is linked from the site." if i in reached else "Nothing links to it."
                self.add("Unlinked pages", "Medium", it["title"], it["link"],
                         f"Published, but the name suggests a test, draft, copy or template. {linked}",
                         "Confirm with the owner, then unpublish if it is not needed.", dated,
                         "Published test, draft or template pages")
            elif i in via_nav:
                counts["only_from_nav_block"] += 1
                if self.nav_not_shown:
                    self.add("Unlinked pages", "Medium", it["title"], it["link"],
                             "Linked only from a navigation block the theme doesn't show "
                             "(left over from the Site Editor or a block theme), so visitors can't reach it.",
                             "Link it from a page or menu people use, or unpublish it if it is out of date.",
                             dated, "Pages linked only from a navigation block the theme doesn't show")
                else:
                    self.add("Unlinked pages", "Low", it["title"], it["link"],
                             "Linked only from a navigation block (a Site Editor menu). Fine if the theme "
                             "shows that menu; with a classic theme, nothing links to it.",
                             "Check the live header and footer. If the page isn't there, link it from a page "
                             "or menu, or rerun with --classic-theme.", dated,
                             "Pages linked only from a navigation block")
            elif i not in reached:
                if inbound[i]:
                    counts["only_from_unlinked"] += 1
                    names = examples([self.items[s]["title"] for s in inbound[i] if s in self.items])
                    self.add("Unlinked pages", "Medium", it["title"], it["link"],
                             "Linked only from pages that visitors cannot reach.",
                             "Link it from a page people visit, or retire the group together.",
                             f"Linked from: {names}; {dated}", "Pages linked only from unlinked pages")
                else:
                    counts["none"] += 1
                    self.add("Unlinked pages", "Medium", it["title"], it["link"],
                             f"No links found in {source}.",
                             "Add it to a menu or page, or unpublish it if it is out of date.", dated,
                             "Pages with no links to them")
        self.listing_only = [{"title": it["title"], "type": it["type"], "link": it["link"]}
                             for i, it in self.content.items()
                             if it["type"] != "page" and not inbound[i]]
        return counts

    def broken(self, types):
        routes = plugin_routes(types)
        for url, s in sorted(self.suspects.items()):
            if routes and routes.search(urlsplit(url).path + ("?" + urlsplit(url).query if urlsplit(url).query else "")):
                continue  # a plugin's own page, such as the events calendar's month view (#197)
            hidden, archive = "not public" in s["why"], s["why"] == POSSIBLE_ARCHIVE
            test = self.tested.get(link_key(url))
            if test and isinstance(test.get("status"), int) and test["status"] < 400:
                if test.get("final") and link_key(test["final"]) != link_key(url):
                    self.redirects.append({"link": url, "goes_to": test["final"]})
                continue  # tested while collecting and it works (#187)
            if hidden:  # a draft with a newer published page usually redirects (#198)
                tail = self.path(url).rstrip("/").rsplit("/", 1)[-1]
                twin = next((it for it in self.content.values() if it["link"].rstrip("/").endswith("/" + tail)
                             and it["link"].rstrip("/") != url.rstrip("/")), None) if tail else None
                s = {**s, "why": s["why"] + (f". A published page ends the same way ({self.path(twin['link'])}), "
                                              "so it may redirect there" if twin else "")}
            gone = bool(test) and test.get("status") in (404, 410)
            self.add("Broken links", "High" if hidden and gone else "Low" if archive and not gone else "Medium", short(url), url,
                     s["why"] + ".",
                     ("Update or remove the link." if gone else
                      "Test it on the live site first: drafts with a newer published page often redirect. If it "
                      "fails, it's High: update or remove the link." if hidden else
                      "Test it on the live site first: old addresses often redirect. If it fails, "
                      "update or remove the link."),
                     (tested_note(test, self.tested_on) if test else "NOT YET TESTED LIVE. ")
                     + f"Linked from {len(set(s['from']))}: {examples(s['from'])}"
                     + (f". Pages: {' '.join(sorted(set(s.get('pages', [])))[:5])}" if s.get("pages") else ""),
                     "Links to items that are not public" if hidden else
                     "Possible listing pages to check" if archive else "Links to addresses not found on the site")
        # These links normally redirect and work, so they are one row, with the full list in the facts.
        self.http_links = [{"title": redact(it["title"]), "link": "" if has_email(it["link"]) else it["link"], "links": n}
                           for it, n in ((self.items.get(pid), n) for pid, n in self.insecure.most_common())
                           if it and it["type"] != "nav_menu_item"]
        if self.http_links:
            total, where = sum(p["links"] for p in self.http_links), len(self.http_links)
            self.add("Broken links", "Low", "http:// links to this site", self.base + "/",
                     f"{total} link(s) in {where} page(s) and post(s) use http:// instead of https://. "
                     "They usually redirect and work.",
                     "Replace http:// with https:// in one search-and-replace, after a backup.",
                     f"Found in the export. Most in: {examples([p['title'] for p in self.http_links])}", HTTP_KIND)
            self.tabs["Broken links"][-1]["groups_kind"] = True
        titles = defaultdict(list)
        for it in self.content.values():
            if it["title"]:
                titles[(it["type"], it["title"].strip().lower())].append(it)
        for (t, _), group in sorted(titles.items()):
            if len(group) > 1 and t in ("page", "post", "product"):
                self.add("Broken links", "Medium" if t == "page" else "Low", group[0]["title"], group[0]["link"],
                         f"{len(group)} published {t}s have this title.",
                         "Keep the current one; merge, rename or unpublish the others.",
                         "Addresses: " + ", ".join(self.path(g["link"]) for g in group[:6]),
                         f"Duplicate {t} titles")

    def drafts(self):
        order = {"future": 0, "pending": 1, "draft": 2, "private": 3}
        rows = [it for it in self.items.values() if it["status"] in order and
                (it["type"] == "shop_coupon" or not not_content(it["type"]))]
        for it in sorted(rows, key=lambda x: (order[x["status"]], x["modified"] or x["date"])):
            edited = (it["modified"] or it["date"])[:10]
            self.add("Drafts and private", "Low", it["title"], self.edit(it),
                     f"{it['type']} with status: {it['status']}",
                     "Publish, keep or delete.",
                     f"Last edited {edited}" if edited and not edited.startswith("0000") else "No date in export",
                     "Drafts, scheduled and private items")

    def outside_links(self):
        """Links to other sites: every address once, most used first. Untested, so facts, not rows."""
        rows = sorted(((u, sorted(p)) for u, p in self.outside.items()), key=lambda x: (-len(x[1]), x[0]))
        return {"total": len(rows), "links": [{"url": u, "uses": len(p), "pages": p[:5]} for u, p in rows[:300]]}

    def comments(self, today):
        """Comment counts by status, and open comments on old posts. Counts only."""
        n = Counter()
        old_open = []
        for it in self.items.values():
            for approved, ctype, _ in it.get("comments", []):
                if ctype in ("pingback", "trackback"):
                    n["pingbacks"] += 1
                else:
                    n[{"1": "approved", "0": "waiting", "spam": "spam", "trash": "trash"}.get(approved, "other")] += 1
            published = (it["date"] or "")[:10]
            if (it["type"] == "post" and it["status"] == "publish" and it.get("comment_status") == "open"
                    and published and published < f"{today.year - 2}{today.isoformat()[4:]}"):
                old_open.append(it)
        if old_open:
            self.add("Other checks", "Low", f"{len(old_open)} post(s) more than two years old", self.base + "/wp-admin/options-discussion.php",
                     "Comments are still open on old posts, where they mostly attract spam.",
                     "In Settings > Discussion, close comments on posts older than a set number of days, "
                     "unless people still discuss them.", f"For example: {examples([it['title'] for it in old_open])}",
                     "Comments open on old posts")
        if n["waiting"]:
            self.add("Other checks", "Low", f"{n['waiting']} comment(s) waiting for review", self.base + "/wp-admin/edit-comments.php?comment_status=moderated",
                     "Comments are waiting for approval, so their writers haven't seen a reply.",
                     "Approve, reply to or delete them.", "Counted from the export; names and text not copied",
                     "Comments waiting for review")
        return dict(n)

    def stale(self, today):
        """Published content that has gone out of date: placeholders, past events, old-year pages, old menu pages."""
        placeholder = re.compile(r"\b(coming soon|under construction|check back soon|working on (?:a|our) new (?:web)?site)\b", re.I)
        end_keys = ("_EventEndDate", "_event_end_date", "mec_end_date", "event_end_date", "_end_ts")
        past, dated, old_menu, held = [], [], [], []
        menu_ids = self.edges.get("menu", set())
        for it in self.items.values():
            if it["status"] != "publish" or not_content(it["type"]):
                continue
            words = it["title"] + " " + re.sub(r"<[^>]+>", " ", it["content"])[:3000]
            if placeholder.search(words):
                held.append(it)
            m = dict(it["meta"])
            end = next((m[k] for k in end_keys if m.get(k)), "")
            if end.isdigit():  # a timestamp
                end = date.fromtimestamp(int(end)).isoformat() if len(end) >= 9 else ""
            if end[:10] and end[:10] < today.isoformat():
                past.append((end[:10], it))
            elif it["type"] == "page":
                titles = it["title"] + " " + " ".join(m.get(k, "") for k in SEO_TITLE_KEYS)
                years = [int(y) for y in re.findall(r"\b(20\d\d)\b", titles)]
                if years and max(years) <= today.year - 2:
                    dated.append(it)
            edited = (it["modified"] or it["date"] or "")[:10]
            if it["id"] in menu_ids and edited and not edited.startswith("0000") and edited < f"{today.year - 3}{today.isoformat()[4:]}":
                old_menu.append((edited, it))
        for it in held:
            old = old_post(it, today)
            self.add("Broken links", "Low" if old else "Medium", it["title"], it["link"],
                     "The page says something is coming soon or under construction.",
                     "Finish it, or unpublish it until it's ready.",
                     "Found in the title or text" + (". Lead: an older post, so it may only be about something that "
                                                     "was coming at the time; open it" if old else ""),
                     "Placeholder or 'coming soon' pages")
        if past:
            past.sort(key=lambda x: x[0])
            self.add("Broken links", "Low", f"{len(past)} past event(s) still published", past[0][1]["link"],
                     "Events that have ended are still listed, so visitors may think they're coming up.",
                     "Unpublish or archive past events, or make sure the site shows them as past. "
                     "Leave them if the owner keeps them for the record.",
                     f"Oldest ended {past[0][0]}; for example: {examples([it['title'] for _, it in past])}",
                     "Past events still published")
        for it in dated:
            self.add("Broken links", "Low", it["title"], it["link"],
                     "The page's title names a year that has passed, so it may be out of date.",
                     "Update it, or unpublish it if it's no longer needed.", "Year in the title",
                     "Pages titled with a past year")
        for edited, it in sorted(old_menu, key=lambda x: x[0]):
            self.add("Broken links", "Low", it["title"], it["link"],
                     "A page in the menu hasn't been edited in over three years.",
                     "Check that it's still accurate; no change is needed if it is.", f"Last edited {edited}",
                     "Menu pages not edited in 3+ years")

    def suspicious(self):
        """Published pages that look like spam (#173), and link settings missing https:// (#219)."""
        import html as _html
        spam, bare = [], {}
        for it in self.items.values():
            if it["status"] != "publish" or not_content(it["type"]) or it["type"] == "attachment":
                continue
            text = it["title"] + " " + re.sub(r"<[^>]+>", " ", it["content"])[:20000]
            strong = {m.group(0).lower() for m in SPAM_WORDS.finditer(text)}
            words = strong | {m.group(0).lower() for m in SPAM_HINTS.finditer(text)}
            if SPAM_WORDS.search(it["title"]) or (strong and len(words) >= 3):
                spam.append((it, sorted(words)))
            for m in BARE_URL_ATTR.finditer(_html.unescape(it["content"])):
                bare.setdefault(m.group(1), []).append(it)
        for it, words in spam:
            self.add("Security and server", "High", it["title"], it["link"],
                     "A published page reads like spam (" + ", ".join(words[:5]) + "). It may have been added by "
                     "someone who got into the site, or left by a plugin.",
                     "Unpublish it, find who created it and when, and check for other added pages or accounts. "
                     "Treat it as a sign to look into, not proof of a break-in.",
                     f"Published {it.get('date', '')[:10]}. Words matched in the title or text.", "Pages that look like spam")
        for addr, items in sorted(bare.items()):
            self.add("Broken links", "Medium", addr, items[0]["link"],
                     f"A button or link setting holds {addr} with no https://, so the site treats it as a page "
                     "on this site and the link goes nowhere.",
                     f"Change it to https://{addr}.",
                     f"For example: {examples(sorted(i['link'] for i in items))}", "Links missing https://")

    def leftovers(self):
        """Links left from an old server or platform, and links to services that have closed."""
        for host, pages in sorted(self.broken_pictures.items(), key=lambda x: -len(x[1])):
            self.add("Broken links", "Medium", f"Pictures from {host}", "",
                     f"{len(pages)} page(s) show pictures from {host}, which visitors can't load.",
                     "Upload each picture to the Media Library and replace it in the page; search and replace on "
                     "the server name won't bring the picture back.",
                     f"For example: {examples(sorted(pages))}", "Pictures that don't load")
        for host, pages in sorted(self.private_links.items(), key=lambda x: -len(x[1])):
            bare = host.split(":")[0].lower()
            if bare in MISTYPED_SITES:
                self.add("Broken links", "Medium", f"Mistyped {bare} links", "",
                         f"{len(pages)} page(s) link to http://{bare}/..., missing the dot (for example "
                         f"{bare}.com), so the links go nowhere.",
                         f"Correct the addresses (for example to https://{bare}.com/...), or remove them.",
                         f"For example: {examples(sorted(pages))}", "Mistyped links to well-known sites")
            elif EXAMPLE_HOSTS.match(host):
                self.add("Broken links", "Low", f"Links to {host}", "",
                         f"{len(pages)} page(s) link to {host}, which looks like an example address in a tutorial. "
                         "Visitors can't open it, but it may only illustrate the steps.",
                         "Leave it if it's an example; otherwise point it at the public address or remove it.",
                         f"For example: {examples(sorted(pages))}", "Example server names in links")
            else:
                self.add("Broken links", "Medium", f"Links to {host}", "",
                         f"{len(pages)} page(s) link to {host}, a server name no visitor can reach.",
                         "Point them at the public address, or remove them. Swapping the host only mends addresses that "
                         "redirect: test an image or file link first.", f"For example: {examples(sorted(pages))}",
                         "Links to an internal server name")
        for addr, pages in sorted(self.unreadable.items(), key=lambda x: -len(x[1])):
            self.add("Broken links", "Low", f"Unreadable link: {addr}", "",
                     f"{len(pages)} page(s) have a link whose address can't be read, often a placeholder that was "
                     "never filled in (such as [your blog URL]).",
                     "Replace it with the real address, or remove the link.", f"For example: {examples(sorted(pages))}",
                     "Links whose address can't be read")
        for pat, pages in sorted(self.old_paths.items(), key=lambda x: -len(x[1])):
            self.add("Broken links", "Low", f"Links using '{pat}' addresses", "",
                     f"{len(pages)} page(s) link to this site with another platform's addresses ('{pat}').",
                     "Test a few: some may redirect, others give Page not found. Fix or remove the ones that fail.",
                     f"For example: {examples(sorted(pages))}", "Links using another platform's addresses")
        closed = sorted({self.host(u) for u in self.outside if any(c in u.lower() for c in CLOSED_SERVICES)})
        if closed:
            pages = sorted({p for u, ps in self.outside.items() if any(c in u.lower() for c in CLOSED_SERVICES) for p in ps})
            self.add("Broken links", "Low", f"{len(pages)} page(s) link to services that have closed", "",
                     f"Links to {', '.join(closed[:5])}, which no longer work.",
                     "Remove the links, or point them at a current profile or page.",
                     f"For example: {examples(pages)}", "Links to services that have closed")

    def page_text(self, today):
        """Placeholders, empty links, sale pages, form pages without a form, and repeated paragraphs."""
        for it in self.items.values():
            if it["status"] != "publish" or not_content(it["type"]) or it["type"] == "attachment":
                continue
            raw = CODE_BLOCK.sub(" ", HTML_COMMENT.sub(" ", it["content"]))
            text = re.sub(r"<[^>]+>", " ", raw)
            m = PLACEHOLDER.search(it["title"] + " " + text)
            if m:
                old = old_post(it, today)
                self.add("Broken links", "Low" if old else "Medium", it["title"], it["link"],
                         "The page shows template text that was never filled in.",
                         "Replace it with the real text, or remove it.", f"Found: \"{m.group(0)[:60]}\""
                         + (". Lead: an older post, so it may be about the text rather than a leftover; open it"
                            if old else ""),
                         "Template placeholder left in the text")
            page = self.pages.get(it["id"])
            if page and page.empty_links:
                self.add("Broken links", "Medium", it["title"], it["link"],
                         f"{page.empty_links} link(s) or button(s) with no address, so they go nowhere.",
                         "Add the address, or remove the button.", "Address empty or only #",
                         "Links or buttons with no address")
            if SALE.search(it["title"] + " " + it["slug"]):
                self.add("Broken links", "Low", it["title"], it["link"],
                         "A seasonal sale or giveaway page: check the offer is still current.",
                         "Update the dates or unpublish it once the offer ends.",
                         f"Last edited {(it['modified'] or it['date'])[:10]}", "Seasonal sale pages to check")
            if MENTIONS_FORM.search(it["title"] + " " + text) and not HAS_FORM.search(it["content"]):
                self.add("Broken links", "Low", it["title"], it["link"],
                         "The page refers to a form, but none is in the page.",
                         "Open it in a normal browser: if the form is missing, add it back or change the text.",
                         "A form can also be added by the theme or fail to load: check it"
                         + (". Lead: an older post, so it may be about forms rather than offering one" if old_post(it, today) else ""),
                         "Pages that mention a form but have none")
            parts = re.split(r"<h[2-4][^>]*>", raw)
            seen = {}
            for part in parts[1:]:
                heading = re.sub(r"<[^>]+>", "", part.split("</h", 1)[0]).strip()
                for para in re.findall(r"<p[^>]*>(.*?)</p>", part, re.S):
                    para = " ".join(re.sub(r"<[^>]+>", " ", para).split())
                    if len(para) >= 80:
                        seen.setdefault(para, set()).add(heading)
            twice = [p for p, hs in seen.items() if len(hs) > 1]
            if twice:
                self.add("Broken links", "Low", it["title"], it["link"],
                         "The same paragraph appears under two different headings.",
                         "Check whether one was pasted in the wrong place.", f"Starts: \"{twice[0][:60]}...\"",
                         "Same text under two headings")

    def unused_rows(self, unused):
        """One row per file, or, on a big site, one row per upload folder with the full list kept for a CSV."""
        # Exports leave out the logo, site icon and header image settings, but WordPress names those images
        # predictably (#137): say so, as Info, and keep them out of the folder groups so they stay visible.
        crops = [it for it in unused if SITE_IMAGE.search(short(it["file"]))]
        for it in crops:
            self.add("Unused media", "Info", short(it["file"]), self.edit(it),
                     "Probably the site logo, site icon or header image: WordPress names those crops this way, "
                     "and exports don't include those settings.",
                     "Check the site's logo, icon and header settings before deleting it.",
                     f"Uploaded {it['date'][:10]}; no use found in content, galleries or featured images.",
                     "Probably the logo, icon or header image")
        unused = [it for it in unused if it not in crops]
        if len(unused) <= 100:
            for it in unused:
                self.add("Unused media", "Low", short(it["file"]), self.edit(it), "Possibly unused.",
                         "Check it before deleting. Back up first.",
                         f"Uploaded {it['date'][:10]}; no use found in content, galleries or featured images. "
                         "Theme settings, widgets and sliders may not be covered.", "Possibly unused media")
            return []
        folders = defaultdict(list)
        for it in unused:
            m = re.search(r"/uploads/(?:sites/\d+/)?(\d{4}/\d{2})/", it["file"])
            folders[m.group(1) if m else "other folders"].append(it)
        for folder, items in sorted(folders.items()):
            self.add("Unused media", "Low", f"Uploads {folder}", self.base + "/wp-admin/upload.php",
                     f"{len(items)} possibly unused file(s).",
                     "Check them before deleting (the full list is in the CSV file beside the spreadsheet). Back up first.",
                     f"For example: {examples([short(i['file']) for i in items])}. No use found in content, galleries "
                     "or featured images; theme settings, widgets and sliders may not be covered.", "Possibly unused media")
            self.tabs["Unused media"][-1]["groups_kind"] = True
        return [{"file": short(i["file"]), "address": i["file"], "id": i["id"], "uploaded": i["date"][:10]} for i in unused]

    def media(self):
        rows = [it for it in self.items.values() if it["type"] == "attachment" and it["file"]]
        unused, unused_items = 0, []
        for it in sorted(rows, key=lambda x: x["file"]):
            used = media_key(it["file"]) in self.media_used or it["id"] in self.media_ids
            if has_email(short(it["file"])) and LIVE_ID.search(short(it["file"])):
                self.add("Store and media", "Info", short(it["file"]), self.edit(it),
                         "The file's name has what looks like a Windows Live Writer account code (a long code before "
                         "@live.com or similar), not an email address anyone uses.",
                         "None, if the owner confirms it isn't a real address.",
                         f"Media item {it['id']}, uploaded {it['date'][:10]}", "Live Writer codes in file names")
            elif has_email(short(it["file"])):
                self.add("Store and media", "Medium", short(it["file"]), self.edit(it),
                         "The file's name contains an email address, so its public web address shows it to anyone.",
                         "Upload the file again under another name, update pages that use it, and delete this one.",
                         f"Media item {it['id']}, uploaded {it['date'][:10]}", "Email addresses in file names")
            if PACKAGE_FILE.search(it["file"]):  # left by wp-admin's "Upload Plugin" or "Upload Theme"
                self.add("Store and media", "Medium", short(it["file"]), it["file"],
                         "A plugin or theme install file left in the media library. Anyone with the address can "
                         "download the code, including paid plugins and custom work.",
                         "Delete it from the media library. WordPress normally removes these after installing; "
                         "nothing on the site uses them.",
                         "Linked from the site" if used else "No link found",
                         "Plugin and theme install files in the media library")
            elif RISKY_FILE.search(it["file"]):
                self.add("Store and media", "High", short(it["file"]),
                         self.edit(it) if has_email(it["file"]) else it["file"],
                         "Data file or archive that anyone with the address can download.",
                         "Open it and check for personal or private data. Remove it if it should not be public.",
                         "Linked from the site" if used else "No link found",
                         "Data files or archives anyone can download")
            if not used:
                unused += 1
                unused_items.append(it)
        no_alt = sum(1 for it in rows if re.search(r"\.(jpe?g|png|gif|webp|avif|svg)$", it["file"], re.I)
                     and not dict(it["meta"]).get("_wp_attachment_image_alt", "").strip())
        self.unused_list = self.unused_rows(unused_items)
        return len(rows), unused, no_alt

    def accessibility(self):
        for i, it in self.content.items():
            p = self.pages[i]
            jumps = [f"h{a} to h{b}" for a, b in zip(p.headings, p.headings[1:]) if b > a + 1]
            checks = [
                ("High", p.bare_linked, "linked image(s) with no description", "Add alt text saying where the link goes."),
                ("High", p.no_alt, "image(s) missing alt text", "Add alt text, or mark the image decorative."),
                ("Medium", p.file_alt, "image(s) with a file name as alt text",
                 "Replace each with a short description of the picture, or mark it decorative. "
                 "Check first: some file names are real words."),
                ("Low", p.blank_alt, "image(s) with blank alt text",
                 "Correct for decorative images. Describe any that carry information."),
                ("Medium", p.vague, "vague link(s)", "Reword so the link makes sense on its own."),
                ("Low", p.url_text, "link(s) showing a raw web address", "Use descriptive link text."),
                ("Medium", jumps, "skipped heading level(s)", "Use heading levels in order."),
            ]
            for pri, found, what, fix in checks:
                if found:
                    self.add("Accessibility", pri, it["title"], it["link"], f"{len(found)} {what}.", fix,
                             f"For example: {examples(found)}", what.replace("(s)", "s").capitalize())
            if p.headings.count(1):
                self.add("Accessibility", "Low", it["title"], it["link"],
                         f"{p.headings.count(1)} level 1 heading(s) inside the content.",
                         "Most themes already show the title as level 1; change these to level 2.", "Found in the export",
                         "Level 1 headings inside content")
            if p.tables_no_header:
                self.add("Accessibility", "Medium", it["title"], it["link"],
                         f"{p.tables_no_header} table(s) without header cells.", "Turn on the header row.",
                         "Found in the export", "Tables without header cells")
            if p.frames_no_title:
                self.add("Accessibility", "Medium", it["title"], it["link"],
                         f"{p.frames_no_title} embedded frame(s) without a title.", "Add a title to each.",
                         "Found in the export", "Embedded frames without a title")
            self.accessibility_more(it, p)
        self.accessibility_site()

    def accessibility_more(self, it, p):
        """The 1.9.0 content checks (#153, #123): one row per page and kind."""
        t, link = it["title"], it["link"]
        if p.no_text_links:
            self.add("Accessibility", "Medium", t, link, f"{len(p.no_text_links)} link(s) with no text, picture or label.",
                     "Give each link words, or remove links left empty (often a thumbnail moved out of its link).",
                     f"For example: {examples(p.no_text_links)}", "Links with no text")
        if p.empty_headings:
            self.add("Accessibility", "Medium", t, link, f"{p.empty_headings} empty heading(s).",
                     "Delete empty headings, or give them text. Use spacing, not headings, for gaps.",
                     "Found in the export", "Empty headings")
        if p.fake_lists:
            self.add("Accessibility", "Low", t, link, f"{p.fake_lists} list(s) typed with dashes or bullets.",
                     "Use the List block, so screen readers announce a list and its length.",
                     "Found in the export", "Lists typed as paragraphs")
        if p.media_embeds:
            self.add("Accessibility", "Low", t, link, f"{p.media_embeds} video or audio embed(s) to check by hand.",
                     "Check each has accurate captions (not only automatic ones) and, for audio, a transcript.",
                     "Captions can't be checked from the export", "Videos and audio to check for captions")
        poor = [a for a, _ in p.alts if POOR_ALT.match(a)]
        if poor:
            self.add("Accessibility", "Low", t, link, f"{len(poor)} alt text(s) that start \"image of\" or similar.",
                     "Drop the opening words: screen readers already say it's an image.",
                     f"For example: {examples(poor)}", "Alt text that starts \"image of\"")
        long_alt = [a for a, _ in p.alts if len(a) > 250]
        if long_alt:
            self.add("Accessibility", "Low", t, link, f"{len(long_alt)} very long alt text(s), over 250 characters.",
                     "Keep alt text to a sentence; put longer descriptions in the caption or page text.",
                     f"For example: {examples([a[:60] + '...' for a in long_alt])}", "Very long alt text")
        low = []
        for m in BLOCK_ATTRS.finditer(it.get("content") or ""):
            try:
                color = (json.loads(m.group(2)).get("style") or {}).get("color") or {}
            except (ValueError, AttributeError):
                continue
            ratio = contrast(color.get("text"), color.get("background")) if isinstance(color, dict) else None
            if ratio is not None and ratio < 4.5:
                low.append((ratio, color["text"], color["background"]))
        for fg, bg in p.inline_colors:
            ratio = contrast(fg, bg)
            if ratio is not None and ratio < 4.5:
                low.append((ratio, fg, bg))
        if low:
            worst = min(low)
            self.add("Accessibility", "Medium", t, link,
                     f"{len(low)} block(s) with text and background colors below 4.5:1 (lowest {worst[0]}:1, "
                     f"{worst[1]} on {worst[2]}).",
                     "Darken the text or lighten the background until it reaches 4.5:1 (3:1 for large or bold "
                     "headings). The block's color settings show the ratio in most editors.",
                     "Colors set on blocks in the export; the theme's own colors aren't checked here",
                     "Low-contrast colors set on blocks")

    def accessibility_site(self):
        """Site-wide accessibility checks: repeated alt text, documents, and an accessibility statement."""
        blank = [(it["title"], self.pages[i].new_window) for i, it in self.content.items() if self.pages[i].new_window]
        if blank:  # advisory (WCAG 3.2.5 is AAA), so one row for the site rather than one per page
            self.add("Accessibility", "Low", f"{sum(n for _, n in blank)} links on {len(blank)} pages open a new window", "",
                     "Links open a new window or tab without saying so, which disorients screen-reader and keyboard users.",
                     "Add \"(opens in a new tab)\" to the link text, or let links open in the same window.",
                     f"For example: {examples([t for t, _ in sorted(blank, key=lambda x: -x[1])])}",
                     "Links that open a new window without saying so")
        uses = defaultdict(set)
        for i, it in self.content.items():
            for alt, src in self.pages[i].alts:
                if len(alt) > 3 and src:
                    uses[alt.lower()].add(media_key(src))
        repeated = sorted((a for a, srcs in uses.items() if len(srcs) > 1), key=lambda a: -len(uses[a]))
        if repeated:
            self.add("Accessibility", "Low", f"{len(repeated)} alt text(s) used for different pictures", "",
                     "The same alt text describes different pictures, so screen-reader users can't tell them apart.",
                     "Describe each picture, or mark purely decorative ones as decorative. A logo used in "
                     "several places is fine.", f"For example: {examples(repeated)}", "Same alt text on different pictures")
        uploaded = {media_key(m["file"]): m["date"][:10] for m in self.items.values()
                    if m["type"] == "attachment" and m.get("file")}
        docs = defaultdict(set)
        for i, it in self.content.items():
            for h in self.pages[i].hrefs:
                if DOCUMENT.search(h.split("#")[0]):
                    docs[h.split("#")[0].split("?")[0]].add(i)
        old = (date.today() - timedelta(days=730)).isoformat()
        page_like, other = [], []
        for url, where in sorted(docs.items()):
            name = unquote(url.rstrip("/").rsplit("/", 1)[-1])
            day = uploaded.get(media_key(url), "")
            pages = examples([self.content[w]["title"] for w in where])
            note = f"Linked from {pages}." + (f" Uploaded {day}." if day else "")
            if day and day < old:
                note += (" Older than two years: an archive-review candidate. Under the US ADA Title II rule, "
                         "old content is exempt only if it meets all the archived-content conditions; check with "
                         "counsel rather than assuming it is.")
            (page_like if len(where) == 1 and NOTICE.search(name) else other).append((name, url, note))
        for rows, pri, kind, problem, fix in (
                (page_like, "Medium", "Documents that could be pages",
                 "A notice-style document (flyer, newsletter, schedule or similar) posted as a file.",
                 "Turn it into a page or post: accessible from the start, easier to find and to read on a phone. "
                 "Then unpublish the file and point the old link at the page."),
                (other, "Low", "Documents to check by hand",
                 "A document linked from the site. Its accessibility can't be judged from the export.",
                 "Check it has tags, a title, a language and a sensible reading order (PDF), or headings and alt "
                 "text (Word). Forms and official records stay documents; fix or replace any that fail.")):
            for name, url, note in rows[:DOC_ROWS]:
                self.add("Accessibility", pri, name, url, problem, fix, note, kind)
            if len(rows) > DOC_ROWS:
                self.add("Accessibility", pri, f"{len(rows) - DOC_ROWS} more {kind.lower()}", "",
                         problem, fix, "Not listed one by one; the assistant can list them.", kind)
        pages = [it for it in self.content.values() if it["type"] == "page"]
        if pages and not any(re.search(r"accessib", f"{it['title']} {it.get('slug', '')}", re.I) for it in pages):
            self.add("Accessibility", "Info", "No accessibility statement", "",
                     "No page says what accessibility standard the site aims for or how to ask for help.",
                     "Add a short page: the standard you aim for (such as WCAG 2.1 AA), known problems, and how to "
                     "ask for an accessible version. Link it from the footer.",
                     "No published page with \"accessibility\" in its title or address", "Accessibility statement")

    def forms_in(self, content, seen=()):
        """{(kind of form, where it sends)} for the forms in some content, following synced and saved forms."""
        body = CODE_SHORTCODE.sub(" ", CODE_BLOCK.sub(" ", content))
        found = set()
        for name, attrs in FORM_SHORTCODE.findall(body):
            name = name.lower()
            if name == "contact-form" and not re.match(r"\s*\d", attrs):  # "[contact-form 1]" is old Contact Form 7
                to = re.search(r"""(?<![\w-])to\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s\]]+))""", attrs)
                found.add((SHORTCODE_FORM, jetpack_recipient("".join(to.groups("")) if to else "")))
            else:
                found.add((f"{FORM_PLUGINS.get(name, 'Contact Form 7')} form", "the address in the form plugin's settings"))
        for name, attrs in FORM_BLOCK.findall(body):
            if name != "jetpack/contact-form":
                found.add((f"{FORM_PLUGINS[name.split('/')[0]]} form", "the address in the form plugin's settings"))
                continue
            try:
                settings = json.loads(attrs.strip().rstrip("/") or "{}")
            except ValueError:
                settings = {}
            ref = str(settings.get("ref") or "")
            if ref:  # a form kept in Jetpack's Forms list
                saved = self.items.get(ref)
                inner = self.forms_in(saved["content"], (*seen, ref)) if saved and ref not in seen else set()
                to = {t for _, t in inner} or {"the address set on the form in Jetpack's Forms list"}
            else:
                to = {jetpack_recipient(str(settings.get("to") or ""))}
            found.update(("Jetpack form block", t) for t in to)
        for ref in SYNCED_BLOCK.findall(body):
            if ref in self.items and ref not in seen:
                found |= self.forms_in(self.items[ref]["content"], (*seen, ref))
        return found

    def forms(self):
        """Every published page, post or template part that holds a form."""
        pages = {}
        for i, it in self.pub.items():
            t = it["type"]
            if t == "wp_block" or (not_content(t) and t not in STRUCTURE_TYPES):
                continue
            found = sorted(self.forms_in(it["content"]))
            if not found:
                continue
            link = "" if t in STRUCTURE_TYPES or has_email(it["link"]) else it["link"]
            pages[i] = {"page": it["title"] or t, "link": link, "forms": [{"form": f, "sends_to": to} for f, to in found]}
            sends = "; ".join(f"{f}: sends to {to}" for f, to in found)
            if any(f == SHORTCODE_FORM for f, _ in found):
                self.add("Other checks", "Low", it["title"], link,
                         "Has a form written as a [contact-form] shortcode, which doesn't show in Jetpack's Forms list, "
                         "so it is easy to forget.",
                         "If it's still wanted, convert it to the Form block so it shows in the list; if not, remove it.",
                         f"{sends}.", "Forms missing from Jetpack's Forms list")
            else:
                self.add("Other checks", "Info", it["title"], link, "Has a form.",
                         "None, if it's still wanted and someone reads what it sends.", f"{sends}.", "Pages with a form")
        return pages

    def form_responses(self, responses, form_pages, today):
        """Counts of form responses by status, year and source page. Never names, emails or message text."""
        if not responses:
            return {}
        status, years, sources = Counter(), defaultdict(Counter), defaultdict(list)
        for ptype, state, day, parent in responses:
            state = RESPONSE_STATUS.get(state, "other")
            status[state] += 1
            years[day[:4] if day[:4].strip("0") else "unknown"][state] += 1
            if ptype == "feedback":  # Jetpack records the page each response was sent from as its parent
                sources[parent if parent in self.items else ""].append((day, state))
        by_source, admin = [], self.base + "/wp-admin/edit.php?post_type=feedback"
        for parent, got in sorted(sources.items(), key=lambda kv: -len(kv[1])):
            it = self.items.get(parent)
            days = sorted(d for d, _ in got if d[:4].strip("0")) or ["unknown"]
            spam = sum(1 for _, s in got if s == "spam")
            title = (it["title"] or it["type"]) if it else "Unknown source"
            link = "" if not it or has_email(it["link"]) else it["link"] if it["status"] == "publish" else self.edit(it)
            by_source.append({"page": title, "link": link, "responses": len(got), "spam": spam,
                              "first": days[0], "latest": days[-1], "form_on_page": parent in form_pages})
            if parent in form_pages:
                continue
            why = ("no source page in the export (a widget, theme template, deleted page or bot)" if not it else
                   "a page that isn't published" if it["status"] != "publish" else "a page with no form in its content")
            edited = (it["modified"] or it["date"])[:10] if it else ""
            self.add("Other checks", "Medium", f"Form responses: {title}", link or admin,
                     f"{len(got)} form response(s) came from {why}, so an old form may still be live.",
                     "Look for the form (widgets, template parts, the page itself) and remove it if it isn't wanted. "
                     "If none is left, bots may be posting to its old address: keep a spam filter on.",
                     f"Sent {days[0]} to {days[-1]}; {spam} in spam"
                     + (f". Latest is after the page's last edit ({edited})" if edited and days[-1] > edited else ""),
                     "Form responses with no visible form")
        by_year = {y: {k: n[k] for k in ("inbox", "spam", "trash", "other") if k != "other" or n[k]}
                   for y, n in sorted(years.items())}
        self.add("Other checks", "Info", "Form responses by year", admin,
                 "How many responses were filed in the inbox, spam and trash each year. Spam can reach the inbox, "
                 "so inbox doesn't mean real.",
                 "Count how many look real each year: the trend shows whether the form is still worth having.",
                 "; ".join(f"{y}: " + ", ".join(f"{k} {v}" for k, v in n.items()) for y, n in by_year.items()))
        jetpack = any(ptype == "feedback" for ptype, *_ in responses)
        old = sum(1 for _, _, d, _ in responses
                  if d[:4].strip("0") and d < f"{today.year - 2}{today.isoformat()[4:]}")
        if old:
            self.add("Other checks", "Low", f"{old} form response(s) more than two years old", admin,
                     "Old form responses still hold people's personal details.",
                     "Agree how long to keep them, in line with the privacy page. Export any that must be kept, "
                     "store the file safely, then delete the old ones, after a backup."
                     + (" If every response already arrives by email, export them to CSV (Jetpack → Forms → "
                        "Responses → Export), then trash the stored copies." if jetpack else ""),
                     "Counted from the export; names, emails and text not copied", "Old form responses kept")
        recent = (today - timedelta(days=90)).isoformat()
        spam = sum(1 for _, s, d, _ in responses if RESPONSE_STATUS.get(s) == "spam" and d >= recent)
        if spam:
            self.add("Other checks", "Low", f"{spam} spam form response(s) in the last 90 days",
                     admin, "Spam is still arriving through a form.",
                     "Check that Akismet or another spam filter is on for the form, especially after a sudden rise in spam.",
                     "Counted from the export, which doesn't show whether a filter is on", "Spam arriving through forms")
        return {"total": len(responses), "by_status": dict(status), "by_year": by_year,
                "by_source": by_source}

    def shortcodes(self):
        found = defaultdict(set)
        for i, it in self.content.items():
            body = re.sub(r"(?is)<(pre|code|script|style)\b.*?</\1>", "", it["content"])
            for name in SHORTCODE_RE.findall(body):
                if name.lower() not in CORE_SHORTCODES:
                    found[name].add(it["link"])
        return [{"shortcode": k, "pages": len(v), "examples": sorted(v)[:5]}
                for k, v in sorted(found.items(), key=lambda kv: -len(kv[1]))]

    def blocks(self):
        """Block namespaces other than core in published content (#111), to compare with active plugins.
        Synced patterns and reusable blocks (wp_block) count too; template parts don't come in exports."""
        found = defaultdict(set)
        names = defaultdict(set)
        for it in list(self.content.values()) + [x for x in self.pub.values() if x["type"] == "wp_block"]:
            for ns, name in BLOCK_RE.findall(it["content"]):
                if ns != "core":
                    found[ns].add(it["link"] or it["title"])
                    names[ns].add(name)
        return [{"namespace": k, "pages": len(v), "blocks": sorted(names[k])[:8], "examples": sorted(v)[:5]}
                for k, v in sorted(found.items(), key=lambda kv: -len(kv[1]))]

    def coupons(self):
        for it in self.items.values():
            if it["type"] != "shop_coupon" or it["status"] != "publish":
                continue
            m = dict(it["meta"])
            full = m.get("discount_type", "").endswith("percent") and m.get("coupon_amount", "").split(".")[0] == "100"
            expires = m.get("date_expires") or m.get("expiry_date") or ""
            limited = m.get("usage_limit", "0") not in ("", "0")
            notes = [n for n, on in (("100% off", full), ("no expiry date", not expires),
                                     ("no usage limit", not limited)) if on]
            if notes:
                prods = [p for p in re.findall(r"\d+", m.get("product_ids", ""))]
                gone = [p for p in prods if p not in self.pub]
                self.add("Store and media", "High" if full and not limited else "Medium", f"Coupon: {it['title']}",
                         self.edit(it), "Coupon has " + ", ".join(notes) + ".",
                         "Confirm it is still wanted; add a limit and an expiry date.",
                         f"Used {m.get('usage_count', '0')} time(s); limited to {len(prods)} product(s), "
                         f"{len(gone)} not published in this export" if prods else
                         f"Used {m.get('usage_count', '0')} time(s); applies to the whole store unless "
                         "limited by category")


def jetpack_recipient(to):
    """Where a Jetpack form sends, by domain only: the addresses themselves are never copied."""
    domains = sorted({d.lower() for d in re.findall(r"@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)", to)})
    if domains:
        return f"an address set on the form (at {', '.join(domains)})"
    return "the default (no address is set on the form): the page author's or site admin's email"


def order_totals(orders):
    groups = defaultdict(list)
    for month, status, method, total, ip in orders:
        groups[(month, status, method)].append((total, ip))
    out = []
    for (month, status, method), rows in sorted(groups.items()):
        amount, n = Counter(t for t, _ in rows).most_common(1)[0]
        out.append({"month": month, "status": status, "payment_method": method, "orders": len(rows),
                    "different_ip_addresses": len({ip for _, ip in rows if ip}),
                    "most_common_amount": amount, "orders_with_that_amount": n})
    return out


PACKAGE_FILE = re.compile(r"/[a-z0-9_-]+-\d+(?:\.\d+)+-[A-Za-z0-9]{6,}\.zip$", re.I)


def brief(v, limit=160):
    """A fact short enough to print: the details are in the output file, and everything printed here
    is read into the assistant's conversation, which costs usage (#225)."""
    text = json.dumps(v, ensure_ascii=False)
    if len(text) <= limit:
        return text
    if isinstance(v, dict):
        return f"{len(v)} entries (in the output file)"
    if isinstance(v, list):
        return f"{len(v)} (in the output file)"
    return text[:limit] + "..."


def link_key(u):
    """The same address however it's written: no www., no trailing slash, no #part."""
    x = urlsplit(u.replace("&amp;", "&"))
    return re.sub(r"^www\.", "", x.hostname or "") + x.path.rstrip("/") + ("?" + x.query if x.query else "")


def tested_note(test, when):
    st = test.get("status")
    if st in (404, 410):
        return f"Tested live {when}: not found ({st}). "
    return f"Tested live {when}: status {st}. Open it in a browser to confirm before changing it. "


def read_collected(path):
    """The file collect_public_lists.js saves (#178): public lists, site map, menus, link tests, live pages."""
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    if not isinstance(c, dict) or "collected" not in c or "site" not in c:
        sys.exit(f"{path} isn't a file from collect_public_lists.js (or a connection's content: use connection_to_export.py).")
    old = c.pop("live", None)  # the Dec 2026 test collector kept live results under "live"
    if isinstance(old, dict):
        c.setdefault("link_tests", {u: {"status": t.get("status"), "final": ""} for u, t in (old.get("suspects") or {}).items()})
        c.setdefault("pages", old.get("pages"))
        c.setdefault("source", {k: old.get(k) for k in ("plugins", "themes", "generator")})
    if "lists" not in c:
        c["lists"] = {k + "s": {"status": 200, "count": n} for k, n in (c.get("counts") or {}).items()}
        for n in c.get("notes") or []:
            m = re.match(r"(\w+): (\d{3})$", n)
            if m:
                c["lists"][m.group(1)] = {"status": int(m.group(2)), "count": 0}
    return c


def glance_facts(items, today, source):
    """Site at a glance (#169): published content by type, the oldest and newest edit, recent posts."""
    pub = Counter(it["type"] for it in items.values() if it["status"] == "publish"
                  and it["type"] not in ("nav_menu_item", "wp_navigation", "attachment") and not it["type"].startswith(("wp_", "feedback")))
    edits = sorted(it["modified"][:10] for it in items.values() if it["status"] == "publish"
                   and it["type"] in ("page", "post") and re.match(r"\d{4}-\d{2}-\d{2}", it.get("modified") or ""))
    year_ago = (today - timedelta(days=365)).isoformat()
    recent = sum(1 for it in items.values() if it["type"] == "post" and it["status"] == "publish" and (it.get("date") or "")[:10] >= year_ago)
    return {"pages": pub.pop("page", 0), "posts": pub.pop("post", 0),
            "media": sum(1 for it in items.values() if it["type"] == "attachment"),
            "other": dict(pub.most_common(4)), "oldest_edit": edits[0] if edits else "",
            "newest_edit": edits[-1] if edits else "", "posts_last_12_months": recent, "source": source}


def collected_extras(c, glance):
    """What the collector adds to findings: live rows, hand checks, site size, storage and coverage."""
    from wp_audit_common import live_rows
    when = (c.get("collected") or "")[:10]
    rows, checks = live_rows(c.get("pages"), when)
    lists = c.get("lists") or {}
    closed = [b for b, v in lists.items() if v.get("status") not in (200, None) and b in ("pages", "posts")]
    counts = c.get("counts") or {}
    sm = c.get("sitemap") or {}
    if sm.get("urls"):
        by = Counter(u.get("type") or "other" for u in sm["urls"])
        glance.update({"pages": by.pop("page", 0), "posts": by.pop("post", 0), "other": dict(by.most_common(4)),
                       "source": "the site map (the public lists are closed)",
                       "oldest_edit": min((u["lastmod"] for u in sm["urls"] if u.get("lastmod")), default=""),
                       "newest_edit": max((u["lastmod"] for u in sm["urls"] if u.get("lastmod")), default="")})
    else:
        glance["source"] = "the public lists"
    if (lists.get("media") or {}).get("status") == 200:
        glance["media"] = (lists["media"]).get("count", glance.get("media"))
    sampled = [p for p in c.get("pages") or [] if not p.get("error")]
    glance["sampled"] = len(sampled)
    st = c.get("storage")
    if st:
        glance["storage"] = {"bytes": st["bytes"], "files_with_size": st["files_with_size"], "files": st["files"],
                             "largest": st.get("largest", [])[:10],
                             "note": "from the public media list; files from before WordPress 6.0 have no size"}
    size = {"pages": glance["pages"], "posts": glance["posts"], "media": glance.get("media"),
            "other": glance.get("other") or {}, "source": glance["source"], "sampled": len(sampled)}
    if (lists.get("media") or {}).get("status") not in (200, None):
        size["media"] = None
        size["not_counted"] = "media (the public media list is closed)"
    cov = [{"check": "Public content lists", "status": "Checked" if not closed else "Partly checked",
            "note": ", ".join(f"{b}: {v.get('count', 0)}" if v.get("status") == 200 else f"{b}: closed ({v.get('status')})"
                              for b, v in lists.items() if v.get("status") == 200 or b in ("pages", "posts", "media")) + "."},
           {"check": "Menus and sidebars", "status": "Checked",
            "note": f"Read on {len(c.get('menus_read_on') or [])} page(s): " + ", ".join((c.get("menus_read_on") or [])[:8]) + "."},
           {"check": "Links tested live", "status": "Checked" if c.get("link_tests") is not None else "Not checked",
            "note": f"{len(c.get('link_tests') or {})} suspect link(s) tested while collecting, {when}."
                    + (" " + "; ".join(n for n in c.get("notes") or [] if "not tested" in n) if c.get("notes") else "")}]
    if c.get("pages") is not None:
        errs = [p for p in c["pages"] if p.get("error")]
        cov.append({"check": "Live accessibility checks (axe-core, reflow at 320 px)",
                    "status": "Partly checked" if sampled else "Not checked",
                    "note": f"{len(sampled)} page(s) checked, {when}: " + ", ".join(p.get("title") or p["url"] for p in sampled)
                            + "." + (" Couldn't check: " + "; ".join(f"{p['url']} ({p['error']})" for p in errs) + "." if errs else "")
                            + " Keyboard, focus, forms and screen readers still need a person."})
    facts = {"seen_in_page_source": c.get("source") or {}, "collector_notes": c.get("notes") or []}
    return rows, checks, size, cov, facts, bool(closed) and not c.get("items")


def collected_only(c, a):
    """The public lists were closed: no content to analyze, so findings come from the live pages alone (#220)."""
    glance = {"pages": 0, "posts": 0, "media": None, "other": {}, "oldest_edit": "", "newest_edit": "",
              "posts_last_12_months": None, "source": ""}
    rows, checks, size, cov, facts, _ = collected_extras(c, glance)
    site = c["site"]["url"].rstrip("/")
    closed = ", ".join(f"{b} ({v.get('status')})" for b, v in (c.get("lists") or {}).items() if v.get("status") != 200)
    tabs = {"Accessibility": rows} if rows else {}
    tabs["Other checks"] = [{"priority": "Info", "item": "Public content lists closed", "link": site + "/wp-json/wp/v2/pages",
                             "problem": "The site turns off WordPress's public lists, so the content of every page couldn't be read.",
                             "fix": "Nothing to fix: it's a reasonable privacy setting. A full audit needs an export or a connection.",
                             "evidence": f"Lists answered: {closed}." + (f" The site map lists {len((c.get('sitemap') or {}).get('urls') or [])} address(es)."
                                                                         if c.get("sitemap") else " No site map found."),
                             "kind": "Public lists closed"}]
    result = {"site": site, "export_dates": [], "content_checked": False,
              "warnings": ["The public lists are closed: no content checks (unlinked pages, broken links, stale content, "
                           "images in content). The Scorecard shows findings but no grade. Set outside_review if it's someone else's site."],
              "facts": {**facts, "site_map": [u["loc"] for u in ((c.get("sitemap") or {}).get("urls") or [])][:2000]},
              "priorities_reviewed": False, "summary": [], "coverage": cov, "tabs": tabs,
              "hand_checks": checks, "site_size": size, "site_at_a_glance": glance}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(json.loads(redact(json.dumps(result, ensure_ascii=False))), f, indent=1, ensure_ascii=False)
    print(f"Site: {site}\nPublic lists closed: {closed}. Site map: {size.get('pages')} page(s), {size.get('posts')} post(s).")
    for tab, rs in tabs.items():
        print(f"tab {tab}: {len(rs)} rows")
    print("Priorities are starting points. Review them before building.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exports", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--site")
    ap.add_argument("--expect-site", default="",
                    help="the site the earlier audits are for: warn if the export is from another one (#140)")
    ap.add_argument("--alias", action="append", default=[])
    ap.add_argument("--live-links")
    ap.add_argument("--include-store", action="store_true")
    ap.add_argument("--classic-theme", action="store_true",
                    help="the theme is a classic (non-block) theme, so navigation blocks aren't shown")
    ap.add_argument("--used-media", default="",
                    help="media IDs the site settings use (site logo, site icon, header image), comma-separated")
    a = ap.parse_args()
    used_media = {x.strip() for x in a.used_media.split(",") if x.strip()}
    if any(not x.isdigit() for x in used_media):
        sys.exit("--used-media takes media IDs (numbers), comma-separated, such as 84,86")

    collected, paths = None, []
    for path in a.exports:  # a collect_public_lists.js file can stand in for the export (#178)
        if path.lower().endswith(".json"):
            collected = read_collected(path)
        else:
            paths.append(path)
    if collected and not collected.get("items"):
        return collected_only(collected, a)
    tmp = None
    if collected:
        import tempfile
        from connection_to_export import convert
        tmp = tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-8")
        try:
            tmp.write(convert(collected))
        except (ValueError, KeyError, TypeError) as e:
            sys.exit(f"Can't read the collected lists: {e}")
        tmp.close()
        paths.append(tmp.name)
    try:
        site, items, private, orders, problems, dates, terms, responses = load(paths)
    finally:
        if tmp:
            os.unlink(tmp.name)
    if a.site:
        site["base_blog_url"] = a.site
    if not items:
        sys.exit("No content found. " + " ".join(problems))
    live = []
    if a.live_links:
        with open(a.live_links, encoding="utf-8") as f:
            live = [line.strip() for line in f if line.strip()]
    if collected:
        live = list(dict.fromkeys(live + (collected.get("live_links") or [])))

    audit = Audit(site, items, a.alias, live, terms, classic_theme=a.classic_theme)
    if collected and collected.get("link_tests") is not None:
        audit.tested = {link_key(u): t for u, t in collected["link_tests"].items()}
        audit.tested_on = (collected.get("collected") or "")[:10]
    audit.scan()
    audit.media_ids.update(used_media)  # logo, icon and header image: in use though no content names them
    types = Counter(it["type"] for it in items.values())
    counts = audit.unlinked(bool(types["nav_menu_item"]))
    audit.broken(types)
    audit.drafts()
    today = date.today()
    comment_counts = audit.comments(today)
    audit.stale(today)
    form_pages = audit.forms()
    response_counts = audit.form_responses(responses, form_pages, today)
    audit.leftovers()
    audit.suspicious()
    audit.page_text(today)
    total_media, unused, lib_no_alt = audit.media()
    audit.accessibility()
    if a.include_store:
        audit.coupons()

    if not types["nav_menu_item"] and not types["wp_navigation"]:
        problems.append("No menus in this export (only 'All content' includes them). Unlinked pages are "
                        "unreliable until --live-links or the site's menus are added.")
    if not live:
        problems.append("No --live-links file: links in the header, footer, widgets and theme settings were not counted.")
    for t, label in (("page", "pages"), ("post", "posts"), ("attachment", "media")):
        if not types[t]:
            problems.append(f"No {label} in this export; related results are incomplete.")
    if types["attachment"] and not (types["page"] and types["post"]):
        problems.append("Media was compared with partial content, so 'possibly unused' is overstated.")
    # Is the export fit to build on? (#140) Old exports miss recent changes; another site's export misleads.
    from email.utils import parsedate_to_datetime
    for d in dates:
        try:
            made = parsedate_to_datetime(d).date()
        except (TypeError, ValueError):
            continue
        age = (today - made).days
        if age > 14:
            problems.append(f"The export was made {age} days ago ({made}): recent changes and fixes won't show. "
                            "Ask for a fresh one before building the audit.")
            break
    if a.expect_site:
        want = re.sub(r"^(https?://)?(www\.)?", "", a.expect_site.lower()).strip("/")
        have = re.sub(r"^(https?://)?(www\.)?", "", (audit.base or "").lower()).strip("/")
        if want and have and want != have:
            problems.append(f"The export is from {audit.base}, but the earlier audits are for {a.expect_site}. "
                            "Check it's the right site (not staging or another site) before going on.")

    rank = {"High": 0, "Medium": 1, "Low": 2, "Info": 3}
    for rows in audit.tabs.values():
        rows.sort(key=lambda r: rank[r["priority"]])
    result = {
        "site": audit.base,
        "export_dates": dates,
        "warnings": problems,
        "facts": {
            "items_by_type_and_status": {f"{t} / {s}": n for (t, s), n in sorted(
                Counter((it["type"], it["status"]) for it in items.values()).items())},
            "private_records_counted_only": {f"{t} / {s}": n for (t, s), n in sorted(private.items())},
            "unlinked_pages": dict(counts),
            "posts_events_products_reached_only_through_listings": len(audit.listing_only),
            "media_files": total_media, "media_possibly_unused": unused,
            "library_images_without_alt_text": lib_no_alt,
            "possibly_broken_links": sum(1 for r in audit.tabs.get("Broken links", []) if "NOT YET TESTED" in r["evidence"]
                                         or r["evidence"].startswith("Tested live")),
            "working_http_links": sum(p["links"] for p in audit.http_links),
            "pages_and_posts_with_http_links": len(audit.http_links),
            "http_links_by_page": audit.http_links,
            "shortcodes_to_compare_with_active_plugins": audit.shortcodes(),
            "blocks_to_compare_with_active_plugins": audit.blocks(),
            "comments": comment_counts,
            "forms": list(form_pages.values()),
            "form_responses": response_counts,
            "outside_links": audit.outside_links(),
            "unused_media_all": audit.unused_list,
            # Criteria the export's content checks reach, in part (content only, not the theme): see wp_audit_common.py
            "wcag_partly_checked_from_export": EXPORT_PARTLY,
        },
        # Set to true once each kind's starting priority has been reviewed for this site (SKILL.md, section 5).
        "priorities_reviewed": False,
        "listing_only": audit.listing_only,
        "summary": [], "coverage": [],
        "tabs": dict(audit.tabs),
        "site_at_a_glance": glance_facts(items, today, "the export"),
    }
    if audit.redirects:
        result["facts"]["links_that_redirect"] = audit.redirects
    if collected:
        rows, checks, size, cov, facts, _ = collected_extras(collected, result["site_at_a_glance"])
        result["tabs"].setdefault("Accessibility", []).extend(rows)
        result["hand_checks"], result["site_size"], result["coverage"] = checks, size, cov
        result["facts"].update(facts)
        result["warnings"] = [w for w in problems if not any(x in w for x in ("No --live-links", "export was made",
                                                                              "No menus in this export", "Media was compared"))]
        result["tabs"].pop("Unused media", None)  # the public media list can't show what themes and widgets use
        pkgs = [r for r in result["tabs"].get("Store and media", []) if r["kind"] == "Plugin and theme install files in the media library"]
        if pkgs:
            result["tabs"]["Store and media"] = [r for r in result["tabs"]["Store and media"] if r not in pkgs] + [{
                **pkgs[0], "item": f"{len(pkgs)} plugin or theme install file(s) in the media library",
                "link": audit.base + "/wp-json/wp/v2/media",
                "evidence": f"From the public media list: {len(pkgs)} .zip file(s) named like plugin or theme packages. Names not listed; none opened."}]
        data = [r for r in result["tabs"].get("Store and media", []) if r["kind"] == "Data files or archives anyone can download"]
        if data:  # from outside, a count only: no file names in a note that may go to another site's owner
            kinds = Counter(os.path.splitext(urlsplit(r["link"]).path)[1].lower().lstrip(".") or "other" for r in data)
            rest = [r for r in result["tabs"]["Store and media"] if r not in data]
            result["tabs"]["Store and media"] = rest + [{
                "priority": "Medium", "item": f"{len(data)} data file(s) or archive(s) in the public media list",
                "link": audit.base + "/wp-json/wp/v2/media",
                "problem": "Data files or archives (spreadsheets, CSV, ZIP and the like) that anyone with the address can "
                           "download. Some may hold lists of people or other private data.",
                "fix": "Ask whoever looks after the site to open each one and remove any that shouldn't be public.",
                "evidence": "By type: " + ", ".join(f"{n} {k}" for k, n in kinds.most_common()) + ". Names not listed; none opened.",
                "kind": "Data files or archives anyone can download"}]
        result["facts"].pop("unused_media_all", None)
        result["warnings"].append("Content came from the public lists: published items only, so drafts, private "
                                  "pages and unused media are Not checked. Set outside_review if it's someone else's site.")
    if a.include_store:
        result["facts"]["orders_by_month"] = order_totals(orders)
    for part in ("facts", "listing_only"):
        result[part] = json.loads(redact(json.dumps(result[part], ensure_ascii=False)))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)

    print(f"Site: {audit.base}\nExport dates: {', '.join(dates) or 'unknown'}")
    for k, v in result["facts"].items():
        if k == "unused_media_all":
            if v:
                print(f"unused_media_all: {len(v)} files, grouped by folder; the full list goes in a CSV beside the spreadsheet")
            continue
        if k == "outside_links":
            print(f"outside_links: {v['total']} address(es) on other sites, untested; see the output file")
            continue
        if k == "http_links_by_page":
            continue  # long; it is in the output file
        print(f"{k}: {brief(v)}")
    for tab, rows in result["tabs"].items():
        print(f"tab {tab}: {len(rows)} rows")
    print("Priorities are starting points. Review them, one kind of problem at a time:")
    kinds = Counter((tab, r["priority"], r["kind"]) for tab, rows in result["tabs"].items() for r in rows)
    for (tab, priority, kind), n in sorted(kinds.items(), key=lambda kv: (rank[kv[0][1]], kv[0])):
        print(f"  {priority}: {kind} ({tab}, {n} row{'s' if n != 1 else ''})")
    for p in result["warnings"]:
        print("WARNING:", p)


if __name__ == "__main__":
    main()
