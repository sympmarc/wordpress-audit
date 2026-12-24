<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# If no connection is set up

Not for assistants that can't use connectors or MCP servers, such as Microsoft 365 Copilot Chat.

Explain briefly, in plain words:
- **Why:** with a connection, the assistant can read plugins, users and settings directly, and the WordPress.com connector also reaches backups, security scans, error logs and server metrics. Without one, those checks are partly done through the browser or left to the owner, and some are marked "Not checked".
- **Which one:** WordPress.com's if the site is on WordPress.com or uses Jetpack AI or Complete: the built-in connector in Claude or ChatGPT, or its MCP server in other assistants. It is run by Automattic, and the owner approves each change. In GitHub Copilot on a Business or Enterprise plan, an admin may need to allow MCP servers first. For other self-hosted sites, WPVibe or a similar plugin. WPVibe is free, but requests pass through its company's servers, and it can change files and run commands, so connect it with the least access that covers the audit.
- **Either way:** the audit stays read-only until the owner approves a specific fix, and it is worth having a recent backup first.

Then ask whether they want to set one up now or go ahead without it. Do not set up or install anything for them; if they choose to, wait until they confirm it is connected. A connection is optional: the audit still works with an export and the live site.
