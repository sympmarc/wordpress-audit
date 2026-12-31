<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Plugin replacements: a list of leads

When the audit finds a stale plugin that the site still uses (`checks.md`, Plugins), this list suggests where to look for a replacement. **It's leads, not answers.** Before suggesting anything from it:

- Confirm on WordPress.org (or the vendor's site) that each alternative is still maintained, and that the importer still exists and covers what this site uses (entries, payments, add-ons).
- Check which features the site actually uses: a replacement only has to cover those.
- Say what it costs. Alternatives are listed alphabetically, free and paid side by side; none is "the best".
- If a row has changed (an alternative closed, an importer gone, a new one), add a line to the audit's What was checked tab saying the row needs updating, and suggest an issue on the skill's GitHub repository.

The standard conversion plan goes in the row's fix, whatever the plugin: try it on a staging copy; export the old plugin's data; list where its shortcodes and blocks are used; rebuild and test what the plugin did (forms, checkout, notifications, payments); redirect any addresses that change; then, after a backup, deactivate and delete the old plugin. Add plugin-specific steps only where the new plugin has its own importer, from its current documentation.

`plugin_checks.py` reads the table below: keep one row per plugin, the slug in the first column as WordPress.org spells it, and a date in the last.

| Slug | Old plugin | Why sites move off it | Alternatives (importer?) | Migration guides | Last checked |
|---|---|---|---|---|---|
| gravityforms | Gravity Forms, when the copy is too old to update or its license has lapsed | Gravity Forms itself is maintained, but very old, unlicensed copies get no updates and can block PHP 8 upgrades. Renewing the license and updating is the first option to price. | Fluent Forms (yes: forms and entries); Formidable Forms (yes: forms, via a free migrator plugin; entries by CSV); WPForms (no Gravity Forms importer: rebuild the forms) | Fluent Forms: https://docs.fluentforms.com/migrator-wpforms-contact-form-7-gravity-forms-ninja-forms-caldera-forms ; Formidable: https://wordpress.org/plugins/formidable-gravity-forms-importer/ | 2026-12-30 |
| pushpress | PuSHPress | Last updated about five years ago and tested only up to WordPress 5.9. It tells WebSub hubs when the feed changes. | WebSub (formerly PubSubHubbub), free (no importer needed: nothing to move). Or delete it with no replacement if nobody relies on hub pings. | https://wordpress.org/plugins/pubsubhubbub/ | 2026-12-30 |
| xrds-simple | XRDS-Simple | Closed on WordPress.org at its author's request (August 2024). An OpenID-era plugin that a modern site doesn't use. | None needed: deactivate and delete. | — | 2026-12-30 |
