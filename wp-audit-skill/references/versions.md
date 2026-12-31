<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Checking for a newer version

The version is also `VERSION` in `scripts/scoring.py`; keep the two the same.

`scripts/check_version.py` tries the GitHub releases API, then the repository's version tags with git, and prints one line: "up to date", "update available" or "could not check" (with the reason).

- **Always run it when asked for the version,** even where scripts may have no network (Microsoft 365 Copilot Chat). If nothing below works, say "I couldn't check for a newer release from here" (not the error or HTTP code: it means nothing to most people) and give https://github.com/sympmarc/wp-audit-skill/releases/latest, so the person can look.
- **If it can't check,** fetch https://api.github.com/repos/sympmarc/wp-audit-skill/releases/latest with a web tool if you have one, and compare its `tag_name` with this version. A fetched page may be an old stored copy: trust it only if it shows a newer version, and otherwise treat the check as failed, never as "up to date".
- **If neither works** (Microsoft 365 Copilot Chat scripts have no network, for example), say once per conversation, in one line, which version this is and that new versions are posted at https://github.com/sympmarc/wp-audit-skill/releases/latest.
- **If a newer version exists,** say so in one or two lines: this version, the new one, and that link (its notes say what changed; the README says how to install it). Ask whether to update first or carry on with this version. Never download or install it yourself.
- **When asked for the version,** give it and run this check too. A newly saved version is used from the next new chat, so a chat that's already open still shows the old one.
- **If an older copy is installed too:** versions up to 1.8.0 were called `wordpress-site-cleanup-audit`. If the assistant lists both, say to remove that one, so the right skill runs.
