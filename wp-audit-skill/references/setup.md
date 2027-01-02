<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Connecting to the site

Not for assistants that can't use connectors or MCP servers, such as Microsoft 365 Copilot Chat.

Explain briefly, in plain words:
- **Why:** a connection reads plugins, users and settings directly, and WordPress.com's also reaches backups, security scans, error logs and server metrics. Without one, those checks are done partly through the browser or by the owner, and some are "Not checked".
- **Which one:**
  - **WordPress.com's,** for sites on WordPress.com or self-hosted with Jetpack: the built-in connector in Claude and ChatGPT, or its MCP server elsewhere. Automattic runs it, and the owner approves each change.
    - Jetpack's documentation (December 2026) says every Jetpack site can connect, including the Free plan. MCP access is off by default: in WP Admin, **Jetpack > Jetpack AI > Settings**, turn it on and, for an audit, allow Read only. Some listings still say Jetpack AI or Complete is needed; that may be why a connected site doesn't appear.
    - One connection reaches every site on the account: confirm which site the tools point at first.
    - Self-hosted: backups and scans come through only if Jetpack Backup and Jetpack Scan are active; otherwise "Not checked", and ask the host. Error logs and server metrics usually need the host's tools.
    - GitHub Copilot on Business or Enterprise: an admin may need to allow MCP servers first.
  - **Other self-hosted sites:** WPVibe or a similar plugin. WPVibe is free, but requests pass through its company's servers and it can change files and run commands: connect it with the least access the audit needs.
  - **The WordPress MCP Adapter** (github.com/WordPress/mcp-adapter): WordPress's own MCP server, with no outside service, but a developer must install it and choose the abilities to expose (none by default). Suggest it only to owners with that help.
- **Either way:** the audit stays read-only until the owner approves a fix; have a recent backup first.

Then ask whether to set one up now or go ahead without. Don't set up or install anything for them; if they do, wait until they confirm it's connected. The audit works without one, from an export and the live site.

## Without an export

On a small site (about 25 posts and pages or fewer), a connection that can read everything replaces the export. Every run:
1. Read posts and pages of every status (published, draft, private, scheduled) with content; media with addresses and alt text; menus and navigation; widgets; users; form responses (type, status, date and parent page only, never names or messages); and the settings, including site logo, icon and header image.
2. Save it as JSON (layout at the top of the script) and convert it: `python3 -I <skill folder>/scripts/connection_to_export.py content.json --out site.xml`.
3. Run `analyze_export.py` on it as usual, with `--used-media` for the logo, icon and header image IDs.
4. In `coverage`, say the content came from the connection.

If the connection can't read some of it (drafts, say), or the site is larger, ask for the export: the script is quicker and more thorough with it.

## What each kind of access allows

| Check | WordPress.com / Jetpack tools | wp-admin in a browser | Export only | Public address only |
|---|---|---|---|---|
| Unlinked pages, drafts, unused media | Yes | Yes, with export | Yes; menus need "All content" | No |
| Broken links, menus | Yes | Yes | Suspects only | Pages that can be reached |
| Accessibility | Yes, plus live pages | Yes | Content only | Live pages only |
| Users | Yes | Yes | No | No |
| Plugins | Yes; on WordPress.com, plans with plugins only | Yes | No | No |
| Store totals, coupons | Partly | Yes | Often partly | No |
| Backups, security scan | Yes, on plans that include them | If a plugin or the host shows them | No | No |
| Server metrics and logs | Some plans | Host's control panel; Tools > Site Health | No | No |

A plugin connection such as WPVibe covers what wp-admin covers, but not backups, scans or server metrics.

# Where you're running

Each assistant saves, reaches the network and delivers files differently. Say which applies before question 5.

| | Saves to | Network | Notes |
|---|---|---|---|
| Claude, ChatGPT, GitHub Copilot | the folder the owner names, or a download | usually | Connectors and a browser may be available. |
| Microsoft 365 Copilot Chat | OneDrive, Documents > Copilot > Created | scripts have none | Can't save over a file: every result is a new file. No WordPress connector, no browser scripts. |
| Copilot Cowork | the folder the owner names (a OneDrive or SharePoint link or path), else Documents > Cowork > Tasks > <task name> > output | none | Ask question 5 and honor it. A changed file is saved as a new "updated" file beside the original: that's the normal result, not a failure. |

- **Earlier audits** may be in any of those places: look in all that apply, and pass each folder to `find_audits.py`.
- **No network** (Copilot Chat's scripts, Cowork): the version check always says "could not check" (say so once; don't retry), and outside reviews, live links and the collector need a browser elsewhere: mark them Not checked unless the owner supplies the data.
- **Installing in Cowork:** one copy only. Uploading again doesn't replace the skill but adds a copy (`wp-audit-skill-1`), so remove the old one first (Plugins > Cowork > Added > the skill). A skill made with Copilot Chat's Agent Builder shows in the same list.

# Checking for a newer version

The version is also `VERSION` in `scripts/wp_audit_common.py`; keep the two the same. `scripts/check_version.py` tries the GitHub releases API, then the repository's tags with git, and prints "up to date", "update available" or "could not check" (with the reason).

- **Run it whenever asked for the version,** even where scripts may have no network (Copilot Chat). A newly saved version is used from the next new chat, so an open chat still shows the old one.
- **If it can't check,** fetch https://api.github.com/repos/sympmarc/wp-audit-skill/releases/latest with a web tool and compare `tag_name`. A fetched page may be an old stored copy: trust it only if it shows a newer version; otherwise the check failed, never "up to date".
- **If neither works,** say once per conversation, in one line, which version this is and that new versions are at https://github.com/sympmarc/wp-audit-skill/releases/latest. Say "I couldn't check for a newer release from here", never the error or HTTP code.
- **If a newer version exists,** say so in one or two lines (this version, the new one, that link: its notes say what changed, the README how to install) and ask whether to update first or carry on. Never download or install it yourself.
- **An older copy installed too:** up to 1.8.0 it was called `wordpress-site-cleanup-audit`. If both are listed, say to remove that one.
