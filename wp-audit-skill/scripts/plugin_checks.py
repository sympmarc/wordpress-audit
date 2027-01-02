#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Turn what was gathered about plugins and themes into audit rows, the same way every time.

  python3 -I plugin_checks.py plugins.json findings.json --out findings.json

Scripts get no network, so look things up first (the connection's plugin list, or
Plugins > Installed Plugins; each plugin's WordPress.org page; Site Health) and write
plugins.json:

{
 "site": {"wp_version": "6.9", "latest_wp": "6.9", "php_version": "7.4",
          "php_target": "8.3", "php_upgrade": "planned" | "scheduled" | ""},
 "all_installed": true,   # the list holds every installed plugin, not just the ones looked up
 "plugins": [
  {"name": "Gravity Forms", "slug": "gravityforms", "type": "plugin" | "theme",
   "active": true, "version": "1.9.1.2",
   "wporg": {"closed": false, "closed_reason": "", "last_updated": "2016-05-01",
             "tested": "4.5", "requires_php": "5.6", "max_php": ""} | null,
   "license_expired": false, "shortcodes": ["gravityform"], "block_namespaces": [],
   "required_by": [], "in_menus_or_widgets": ""}
 ],
 "leftovers": {"site_health_autoload": "" | "recommended" | "critical",
               "autoload_options": [{"name": "...", "bytes": 1234, "plugin": "Old plugin"}],
               "dropins": [{"file": "object-cache.php", "plugin": "Old cache plugin"}],
               "cron": [{"hook": "...", "plugin": "Old plugin"}]}
}

"wporg": null means no public page (custom or premium): reported as not checked. Leave a
field out when it wasn't looked at. Leftovers are leads: list only what clearly belongs to
a plugin that is no longer installed.

Adds rows to the Plugins, Broken links and Other checks tabs, and coverage rows saying
what was and wasn't checked (#109, #110, #111, #112, #114, #115, #116). Replacement leads
come from "Plugin replacements" in references/checks.md. Reads and writes only these two files.
"""
import argparse
import json
import os
import re
import sys
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPLACEMENTS = os.path.join(HERE, "..", "references", "checks.md")  # its "Plugin replacements" section

# When each PHP version came out: a plugin with no release since is a lead for the upgrade (#116).
PHP_RELEASES = {"7.4": "2019-11-28", "8.0": "2020-11-26", "8.1": "2021-11-25", "8.2": "2022-12-08",
                "8.3": "2023-11-23", "8.4": "2024-11-21", "8.5": "2025-11-20"}

# Block namespaces whose plugin slug isn't the namespace itself (#111).
NAMESPACES = {"yoast": "wordpress-seo", "yoast-seo": "wordpress-seo", "uagb": "ultimate-addons-for-gutenberg",
              "kadence": "kadence-blocks", "stackable": "stackable-ultimate-gutenberg-blocks",
              "themeisle-blocks": "otter-blocks", "otter": "otter-blocks", "wpforms": "wpforms-lite",
              "premium-content": "jetpack", "a8c": "jetpack", "crowdsignal-forms": "crowdsignal-forms",
              "ninja-forms": "ninja-forms", "gravityforms": "gravityforms", "contact-form-7": "contact-form-7",
              "fluentform": "fluentform", "eventin": "wp-event-solution"}

STEPS = ("Try it on a staging copy; export the old plugin's data; list where its shortcodes and blocks are used; "
         "rebuild and test what it did; redirect changed addresses; then back up, deactivate and delete the old one.")


# Block namespaces that belong to WordPress itself, current and historical (#211).
CORE_BLOCK_NAMESPACES = {"core", "core-embed", "wp"}
# The usual plugin for common block namespaces, to name it when it isn't in the list.
KNOWN_BLOCK_PLUGINS = {"jetpack": "Jetpack", "kadence": "Kadence Blocks", "woocommerce": "WooCommerce",
                       "yoast": "Yoast SEO", "yoast-seo": "Yoast SEO", "gravityforms": "Gravity Forms",
                       "coblocks": "CoBlocks", "generateblocks": "GenerateBlocks", "stackable": "Stackable",
                       "uagb": "Spectra", "otter-blocks": "Otter Blocks", "themeisle-blocks": "Otter Blocks",
                       "ninja-forms": "Ninja Forms", "wpforms": "WPForms", "tribe": "The Events Calendar",
                       "atomic-blocks": "Atomic Blocks", "getwid": "Getwid", "ugb": "Stackable"}

def days_since(day, today):
    try:
        return (today - datetime.strptime(str(day)[:10], "%Y-%m-%d").date()).days
    except ValueError:
        return None


def release(v):
    """'6.4.2' -> 64, so major releases can be counted apart (6.9 -> 7.0 is one)."""
    m = re.match(r"(\d+)\.(\d+)", str(v or ""))
    return int(m.group(1)) * 10 + int(m.group(2)) if m else None


def older(a, b):
    """True if version a is lower than version b."""
    pa, pb = [int(x) for x in re.findall(r"\d+", str(a))[:3]], [int(x) for x in re.findall(r"\d+", str(b))[:3]]
    return bool(pa and pb) and pa < pb


def replacements():
    out = {}
    try:
        text = open(REPLACEMENTS, encoding="utf-8").read()
    except OSError:
        return out
    m = re.search(r"^# Plugin replacements.*?(?=^# |\Z)", text, re.M | re.S)
    text = m.group(0) if m else ""
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 6 and re.match(r"\d{4}-\d{2}-\d{2}$", cells[5]):
            out[cells[0].lower()] = {"alternatives": cells[3], "checked": cells[5]}
    return out


def row(priority, item, link, problem, fix, evidence, kind):
    return {"priority": priority, "item": item, "link": link, "problem": problem, "fix": fix,
            "evidence": evidence, "kind": kind}


def stale(p, site, today, leads):
    """Rows for a closed, old, untested or unlicensed plugin or theme (#109, #115)."""
    out, theme = [], p.get("type") == "theme"
    what = "theme" if theme else "plugin"
    active, w = bool(p.get("active")), p.get("wporg")
    link = site.get("base", "") + ("/wp-admin/themes.php" if theme else "/wp-admin/plugins.php")
    name = f"{p['name']} ({'active' if active else 'inactive'} {what})"
    lead = leads.get(str(p.get("slug", "")).lower())
    if active and theme:
        swap = ("Plan a change of theme on a staging copy, not a quick swap: note what depends on it first "
                "(widgets, menus, custom templates, a child theme).")
    elif active:
        swap = (f"Replace it. Leads ('Plugin replacements' in references/checks.md, checked {lead['checked']}): "
                f"{lead['alternatives']}. Confirm each is maintained first. " if lead else
                "Find a maintained replacement that covers what this site uses it for. ") + STEPS
    else:
        swap = ("Delete it, keeping one current default theme as a fallback." if theme else
                "Delete it, once nothing on the site still uses it (see the inactive plugin row).")
    reasons = []
    if w and w.get("closed"):
        why = w.get("closed_reason") or "reason not given"
        security = "secur" in why.lower()
        pri = ("High" if security or not w.get("closed_reason") else "Medium") if active else "Low"
        out.append(row(pri, name, link, f"Closed on WordPress.org ({why}), so it gets no updates there.",
                       swap, f"WordPress.org page: closed{', ' + why if why else ''}. "
                       "Closures for security issues are the most urgent.", f"Stale {what}s"))
        return out
    age = days_since((w or {}).get("last_updated"), today) if w else None
    if age is not None and age >= 730:
        reasons.append(f"no update for {age // 365} years (last {str(w['last_updated'])[:10]})")
    latest = release(site.get("latest_wp") or site.get("wp_version"))
    tested = release((w or {}).get("tested"))
    if latest and tested and latest - tested >= 3:
        reasons.append(f"tested only up to WordPress {w['tested']}")
    if p.get("license_expired"):
        reasons.append("its license has expired, so it gets no updates")
    if reasons:
        out.append(row("Medium" if active else "Low", name, link,
                       f"The {what} looks unmaintained: " + "; ".join(reasons) + ".", swap,
                       "From its WordPress.org page" + (" and license status" if p.get("license_expired") else "")
                       + ". Old isn't always broken: check whether the site needs what it does.", f"Stale {what}s"))
    req = (w or {}).get("requires_php")
    if req and site.get("php_version") and older(site["php_version"], req):
        out.append(row("Medium", name, link,
                       f"Its current version needs PHP {req}; the site runs PHP {site['php_version']}, so it can't "
                       "be updated.", "Upgrade PHP (on staging first), then update it.",
                       "From its WordPress.org page", "Updates held back by the PHP version"))
    return out


def php_readiness(p, site, today):
    """A lead for the PHP upgrade (#116): no release since the target PHP came out, or a stated maximum below it."""
    target = site.get("php_target")
    if not target or not p.get("active") or not p.get("wporg"):
        return []
    w, why = p["wporg"], []
    out_on = PHP_RELEASES.get(re.sub(r"^(\d+\.\d+).*", r"\1", str(target)))
    if out_on and w.get("last_updated") and str(w["last_updated"])[:10] < out_on:
        why.append(f"no release since PHP {target} came out ({out_on}); last {str(w['last_updated'])[:10]}")
    if w.get("max_php") and older(w["max_php"], target):
        why.append(f"says it supports PHP up to {w['max_php']}")
    if not why:
        return []
    what = "theme" if p.get("type") == "theme" else "plugin"
    return [row("High" if site.get("php_upgrade") == "scheduled" else "Medium",
                f"{p['name']} ({what})", site.get("base", "") + "/wp-admin/site-health.php?tab=debug",
                f"May not work on PHP {target}: " + "; ".join(why) + ".",
                f"Upgrade PHP on a staging copy first and test this {what} on its own; replace it if it fails "
                "('Plugin replacements' in references/checks.md).",
                "These are signs, not proof: many older plugins work on new PHP, and some updated ones don't.",
                "To test before the PHP upgrade")]


def uses(p, facts):
    """Where content still uses a plugin: shortcodes and blocks from the export's facts."""
    found = []
    names = {s.lower() for s in p.get("shortcodes") or []}
    for s in facts.get("shortcodes_to_compare_with_active_plugins") or []:
        if s["shortcode"].lower() in names:
            found.append(f"[{s['shortcode']}] on {s['pages']} page(s), e.g. {', '.join(s['examples'][:2])}")
    spaces = {n.lower() for n in p.get("block_namespaces") or []} | {str(p.get("slug", "")).lower()}
    for b in facts.get("blocks_to_compare_with_active_plugins") or []:
        if b["namespace"] in spaces or NAMESPACES.get(b["namespace"]) == str(p.get("slug", "")).lower():
            found.append(f"{b['namespace']}/ blocks on {b['pages']} page(s), e.g. {', '.join(b['examples'][:2])}")
    return found


def owner_of(namespace, plugins):
    slug = NAMESPACES.get(namespace, namespace)
    for p in plugins:
        s = str(p.get("slug", "")).lower()
        if s and (s == slug or s.startswith(namespace) or namespace.startswith(s)
                  or namespace in {n.lower() for n in p.get("block_namespaces") or []}):
            return p
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plugins")
    ap.add_argument("findings")
    ap.add_argument("--out", required=True)
    ap.add_argument("--today", default="", help=argparse.SUPPRESS)
    a = ap.parse_args()
    today = datetime.strptime(a.today, "%Y-%m-%d").date() if a.today else date.today()
    with open(a.plugins, encoding="utf-8") as f:
        info = json.load(f)
    with open(a.findings, encoding="utf-8") as f:
        data = json.load(f)
    site = dict(info.get("site") or {})
    site["base"] = (data.get("site") or "").rstrip("/")
    facts = data.get("facts") or {}
    plugins = info.get("plugins") or []
    leads = replacements()
    tabs = data.setdefault("tabs", {})
    add = lambda tab, rows: tabs.setdefault(tab, []).extend(rows)  # noqa: E731
    coverage = data.setdefault("coverage", [])
    counts = {"stale": 0, "php": 0, "verdicts": 0, "blocks": 0, "leftovers": 0}

    looked, unlisted = [], []
    for p in plugins:
        (looked if p.get("wporg") else unlisted).append(p["name"])
        r = stale(p, site, today, leads)
        add("Plugins", r)
        counts["stale"] += len(r)
        r = php_readiness(p, site, today)
        add("Other checks", r)
        counts["php"] += len(r)
    coverage.append({"check": "Stale plugins and themes",
                     "status": "Checked" if plugins and not unlisted else "Partly checked" if plugins else "Not checked",
                     "note": f"{len(looked)} looked up on WordPress.org" + (
                         f"; not checked (no public page): {', '.join(unlisted[:8])}" if unlisted else "")})
    if site.get("php_target"):
        coverage.append({"check": "PHP upgrade readiness", "status": "Checked" if not unlisted else "Partly checked",
                         "note": f"Active plugins and theme compared with PHP {site['php_target']}; signs, not proof"})

    # Inactive plugins: safe to delete, check first, or not checked (#112).
    have_export = "shortcodes_to_compare_with_active_plugins" in facts
    gone = {str(x.get("plugin", "")).lower() for k in ("autoload_options", "dropins", "cron")
            for x in (info.get("leftovers") or {}).get(k) or []}
    for p in plugins:
        if p.get("active") or p.get("type") == "theme":
            continue
        why = uses(p, facts)
        why += [f"required by {', '.join(p['required_by'])}"] if p.get("required_by") else []
        why += [f"used in {p['in_menus_or_widgets']}"] if p.get("in_menus_or_widgets") else []
        name = f"{p['name']} (inactive plugin)"
        link = site["base"] + "/wp-admin/plugins.php"
        if why:
            add("Plugins", [row("Low", name, link, "Inactive, but the site still uses it: " + "; ".join(why) + ".",
                                "Reactivate it, or replace what uses it, before deleting it.",
                                "From the export and the plugin list", "Inactive plugins: check first")])
        elif have_export:
            add("Plugins", [row("Low", name, link, "Inactive, and nothing in the content, menus or other plugins uses it.",
                                "Back up, delete it, then check one page that used to use it, if any.",
                                "No shortcodes or blocks from it in the export; nothing requires it"
                                + ("; its leftover settings are listed separately" if p["name"].lower() in gone else ""),
                                "Inactive plugins: safe to delete")])
        else:
            continue
        counts["verdicts"] += 1
    if any(not p.get("active") and p.get("type") != "theme" for p in plugins):
        coverage.append({"check": "Inactive plugins safe to delete", "status": "Checked" if have_export else "Not checked",
                         "note": "Shortcodes and blocks in content, plugin requirements, menus and widgets"
                         if have_export else "Needs the export to see whether content still uses them"})

    # Blocks whose plugin isn't active (#111).
    if plugins and facts.get("blocks_to_compare_with_active_plugins") is not None:
        for b in facts["blocks_to_compare_with_active_plugins"]:
            if b["namespace"] in CORE_BLOCK_NAMESPACES:  # WordPress itself still reads these (#211)
                continue
            p = owner_of(b["namespace"], plugins)
            if p and p.get("active"):
                continue
            known = KNOWN_BLOCK_PLUGINS.get(b["namespace"])
            state = (f"{p['name']} is inactive" if p else
                     f"{known} isn't in the plugin list given" if known else
                     "no installed plugin matches it (it may come from the theme)")
            # Without the full installed list, a missing match is only a lead to confirm (#211).
            sure = bool(p) or bool(info.get("all_installed"))
            add("Broken links", [row("Medium" if sure else "Low", f"{b['namespace']}/ blocks", "",
                                     f"{b['pages']} published page(s) use {b['namespace']}/ blocks "
                                     f"({', '.join(b['blocks'][:4])}), but {state}. Visitors may see nothing there, "
                                     "and the editor shows an invalid-block warning.",
                                     "Reactivate the plugin, or convert the blocks page by page (the editor's "
                                     "'Attempt block recovery' or 'Convert to HTML'). Open one page live first.",
                                     "For example: " + ", ".join(b["examples"][:3]), "Blocks from removed plugins")])
            counts["blocks"] += 1
        coverage.append({"check": "Blocks from removed plugins", "status": "Checked",
                         "note": "Block names in published content compared with installed plugins"})

    # Leftovers from removed plugins: options, drop-ins, scheduled jobs (#110, #114).
    left = info.get("leftovers")
    if left is not None:
        installed = {str(p.get("name", "")).lower() for p in plugins}
        health = left.get("site_health_autoload")
        if health in ("recommended", "critical"):
            add("Plugins", [row("Medium" if health == "critical" else "Low", "Autoloaded options",
                                site["base"] + "/wp-admin/site-health.php",
                                "Site Health says the settings loaded on every page are large enough to slow the site.",
                                "Back up, then remove settings that clearly belong to deleted plugins, or set them not "
                                "to autoload. Never delete in bulk.", f"Site Health: {health}",
                                "Large autoloaded options")])
            counts["leftovers"] += 1
        groups = {}
        for o in left.get("autoload_options") or []:
            if str(o.get("plugin", "")).lower() not in installed:
                g = groups.setdefault(o.get("plugin") or "unknown", [0, 0])
                g[0] += 1
                g[1] += int(o.get("bytes") or 0)
        for plug, (n, size) in sorted(groups.items()):
            add("Plugins", [row("Low", f"Settings left by {plug}", "", f"{n} autoloaded setting(s), about "
                                f"{max(1, round(size / 1024))} KB, from a plugin that is no longer installed.",
                                "Back up, then delete them or set them not to autoload, unless it may be reinstalled.",
                                "Matched by name prefix: a lead, not proof", "Leftovers from removed plugins")])
            counts["leftovers"] += 1
        for d in left.get("dropins") or []:
            if str(d.get("plugin", "")).lower() not in installed:
                add("Plugins", [row("Medium", d.get("file", "drop-in"), "",
                                    f"A drop-in file from {d.get('plugin') or 'a removed plugin'}, which is no longer "
                                    "installed. It still runs, and can break the site or serve old cached pages.",
                                    "Back up, then remove the file from wp-content (or reinstall the plugin and remove "
                                    "it from there).", "Site Health > Info > Drop-ins", "Leftovers from removed plugins")])
                counts["leftovers"] += 1
        jobs = {}
        for c in left.get("cron") or []:
            if str(c.get("plugin", "")).lower() not in installed:
                jobs.setdefault(c.get("plugin") or "unknown", []).append(c.get("hook", ""))
        for plug, hooks in sorted(jobs.items()):
            add("Plugins", [row("Low", f"Scheduled jobs left by {plug}", "",
                                f"{len(hooks)} scheduled job(s) from a plugin that is no longer installed.",
                                "Back up, then remove them (WP-CLI: wp cron event delete HOOK, or a cron plugin).",
                                "Hooks: " + ", ".join(hooks[:5]), "Leftovers from removed plugins")])
            counts["leftovers"] += 1
        seen = [k for k in ("site_health_autoload", "autoload_options", "dropins", "cron") if k in left]
        coverage.append({"check": "Leftovers from removed plugins", "status": "Checked" if len(seen) == 4 else "Partly checked",
                         "note": "Looked at: " + ", ".join(seen).replace("_", " ")})
    else:
        coverage.append({"check": "Leftovers from removed plugins", "status": "Not checked",
                         "note": "Needs Site Health, and WP-CLI or a connection that lists options, drop-ins and scheduled jobs"})

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print(f"Added: {counts['stale']} stale plugin/theme row(s), {counts['php']} PHP upgrade lead(s), "
          f"{counts['verdicts']} inactive plugin verdict(s), {counts['blocks']} block row(s), "
          f"{counts['leftovers']} leftover row(s).")
    if unlisted:
        print(f"Not looked up (no public page): {', '.join(unlisted)}. Check their vendors' sites by hand.")
    old = [k for k, v in leads.items() if days_since(v["checked"], today) and days_since(v["checked"], today) > 365]
    if old:
        print(f"WARNING: Plugin replacements rows over a year old: {', '.join(old)}. Check them before using.")


if __name__ == "__main__":
    main()
