<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# If no connection is set up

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
