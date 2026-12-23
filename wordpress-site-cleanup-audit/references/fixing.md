<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Fixing things


Start from the latest spreadsheet (if there are several, see `monthly-recheck.md`, Which spreadsheet to start from). Ask which steps to work on, then go one step or one batch at a time: say exactly what will change, get approval, make the change, check the live page.

- Confirm a recent backup before the first change and before any bulk deletion. Published edits go live immediately.
- **PHP, WordPress or major plugin updates:** try them on a staging site first. If staging breaks after a PHP update, deactivate plugins one at a time there to find the cause, then update, replace or remove that plugin before changing the live site. After a live change, confirm the version, load key pages, reread the error log, and ask the owner to test checkout and forms.
- **Unlinked or old pages:** unpublish before deleting, and add a redirect if the address may be bookmarked or printed.
- **Alt text:** saving it in the Media Library does not update most images already placed in content. Edit those pages too. Work in approved batches of about 20, and do not guess who is in a photo.
- **Unused media and plugins:** remove in small batches and check the site after each.
- **Record every fix on the Summary tab:** tick Done, fill in Date fixed and add a short note. If a fix was not on the list, add a step for it. Tick the matching rows on the detail tab as well.

At the end of a fix session, record what was done in the latest spreadsheet straight away with `record_fixes.py` (see `record-fixes.md`), so the next re-check and progress report know about it.
