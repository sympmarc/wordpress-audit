<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Connecting to the site

Not for assistants that can't use connectors or MCP servers, such as Microsoft 365 Copilot Chat.

Explain briefly, in plain words:
- **Why:** with a connection, the assistant can read plugins, users and settings directly, and the WordPress.com connector also reaches backups, security scans, error logs and server metrics. Without one, those checks are partly done through the browser or left to the owner, and some are marked "Not checked".
- **Which one:**
  - **WordPress.com's,** if the site is on WordPress.com or is a self-hosted site connected through Jetpack. It is the built-in connector in Claude and ChatGPT, or its MCP server in other assistants. It is run by Automattic, and the owner approves each change.
    - Jetpack's documentation (December 2026) says agents can connect on every Jetpack site, including the Free plan. MCP access is off by default: in WP Admin, go to **Jetpack > Jetpack AI > Settings**, turn it on, and for an audit allow Read permissions only. Some connector listings still say Jetpack AI or Complete is needed; if the site doesn't appear once connected, that may be why.
    - One connection reaches every site on that WordPress.com account, so confirm which site the tools are pointed at before checking anything.
    - On a self-hosted site, backups and security scan results come through only if those Jetpack services (Jetpack Backup, Jetpack Scan) are active on the site; otherwise mark them "Not checked" and get them from the host. Error logs and server metrics usually need the host's own tools.
    - In GitHub Copilot on a Business or Enterprise plan, an admin may need to allow MCP servers first.
  - **For other self-hosted sites,** WPVibe or a similar plugin. WPVibe is free, but requests pass through its company's servers, and it can change files and run commands, so connect it with the least access that covers the audit.
  - **The WordPress MCP Adapter** (github.com/WordPress/mcp-adapter) is WordPress's own MCP server for self-hosted sites. It runs on the site with no outside service, but it needs a developer to install and to choose which abilities to expose (none are exposed by default), so suggest it only to owners with that help.
- **Either way:** the audit stays read-only until the owner approves a specific fix, and it is worth having a recent backup first.

Then ask whether they want to set one up now or go ahead without it. Do not set up or install anything for them; if they choose to, wait until they confirm it is connected. A connection is optional: the audit still works with an export and the live site.

## Without an export

On a small site (about 25 posts and pages or fewer) a connection that can read everything replaces the export. Use it the same way on every run:
1. Read, through the connection: posts and pages of every status (published, draft, private, scheduled), with their content; media, with addresses and alt text; menus and navigation; widgets; users; form responses (type, status, date and parent page only, never names or messages); and the site settings, including the site logo, site icon and header image.
2. Save what you read to a JSON file and turn it into an export-format file: `python3 -I <skill folder>/scripts/connection_to_export.py content.json --out site.xml`. The JSON's layout is described at the top of that script.
3. Run `analyze_export.py` on that file as usual, with `--used-media` for the logo, icon and header image IDs.
4. In `coverage`, say the content came from the connection, not an export.

If the connection can't read some of it (drafts, say), ask for the export instead. On larger sites, always ask for the export: the script is quicker and more thorough with it.

## What each kind of access allows

| Check | WordPress.com / Jetpack tools | wp-admin in a browser | Export only | Public address only |
|---|---|---|---|---|
| Unlinked pages, drafts, unused media | Yes | Yes, with export | Yes; menus need "All content" | No |
| Broken links, menus | Yes | Yes | Suspects only | Pages that can be reached |
| Accessibility | Yes, plus live pages | Yes | Content only | Live pages only |
| Users | Yes | Yes | No | No |
| Plugins | Yes; on WordPress.com, plans with plugins only | Yes | No | No |
| Store totals, coupons | Partly | Yes | Often partly; see below | No |
| Backups, security scan | Yes, on plans that include them | If a plugin or the host shows them | No | No |
| Server metrics and logs | Some plans | Host's control panel; Tools > Site Health | No | No |

# Checking for a newer version

The version is also `VERSION` in `scripts/scoring.py`; keep the two the same.

`scripts/check_version.py` tries the GitHub releases API, then the repository's version tags with git, and prints one line: "up to date", "update available" or "could not check" (with the reason).

- **Always run it when asked for the version,** even where scripts may have no network (Microsoft 365 Copilot Chat). If nothing below works, say "I couldn't check for a newer release from here" (not the error or HTTP code: it means nothing to most people) and give https://github.com/sympmarc/wp-audit-skill/releases/latest, so the person can look.
- **If it can't check,** fetch https://api.github.com/repos/sympmarc/wp-audit-skill/releases/latest with a web tool if you have one, and compare its `tag_name` with this version. A fetched page may be an old stored copy: trust it only if it shows a newer version, and otherwise treat the check as failed, never as "up to date".
- **If neither works** (Microsoft 365 Copilot Chat scripts have no network, for example), say once per conversation, in one line, which version this is and that new versions are posted at https://github.com/sympmarc/wp-audit-skill/releases/latest.
- **If a newer version exists,** say so in one or two lines: this version, the new one, and that link (its notes say what changed; the README says how to install it). Ask whether to update first or carry on with this version. Never download or install it yourself.
- **When asked for the version,** give it and run this check too. A newly saved version is used from the next new chat, so a chat that's already open still shows the old one.
- **If an older copy is installed too:** versions up to 1.8.0 were called `wordpress-site-cleanup-audit`. If the assistant lists both, say to remove that one, so the right skill runs.
