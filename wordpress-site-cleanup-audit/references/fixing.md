<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Fixing things


Start from the latest spreadsheet (if there are several, see `spreadsheets.md`, Which spreadsheet to start from). Ask which steps to work on, then go one step or one batch at a time: say exactly what will change, get approval, make the change, check the live page.

- Confirm a recent backup before the first change and before any bulk deletion. Published edits go live immediately.
- **PHP, WordPress or major plugin updates:** try them on a staging site first. If staging breaks after a PHP update, deactivate plugins one at a time there to find the cause, then update, replace or remove that plugin before changing the live site. After a live change, confirm the version, load key pages, reread the error log, and ask the owner to test checkout and forms.
- **Unlinked or old pages:** unpublish before deleting, and add a redirect if the address may be bookmarked or printed.
- **Alt text:** saving it in the Media Library does not update most images already placed in content. Edit those pages too. Work in approved batches of about 20, and do not guess who is in a photo.
- **Unused media and plugins:** remove in small batches and check the site after each.
- **Saving a post can change its web address.** WordPress gives a post a new slug when another item, even a draft copy, already has the same one ("-2" is added), and may rewrite slugs with encoded characters (`%e2%80%93`). Note each post's slug before saving, compare it with the one returned, and put it back if it changed: rename the other item's slug first if they clash. Say in the note if an address changed and whether the old one still redirects.
- **Theme-level fixes:** don't edit the theme's own files, which updates overwrite. Read the template to see what it already does, then use a child theme, the Site Editor or a small must-use plugin, and tell the owner the file's name so it can be removed if the theme changes.
- **Record every fix on the Summary tab:** tick Done, fill in Date fixed and add a short note. If a fix was not on the list, add a step for it. Tick the matching rows on the detail tab as well.
- **Adding a row or step, or changing a priority, mid-session:** edit the findings, then rebuild today's file with `build_workbook.py findings.json "SAME.xlsx" --keep-ticks "SAME.xlsx"`. It carries over Done, Date fixed, Owners and notes by what each row says, not its row number, so ticks made earlier in the session aren't lost.

## When the owner has to paste a fix

Some fixes can't go through a connection (no write access, or the connector refuses the post: a link that looks like a key or password, such as a Power BI embed, can be blocked; tell the owner and give the steps below, never try to get around the block). Pasting HTML is where posts get damaged: pasted into the visual view, the markup is saved as text that visitors see, and saving a classic post from the visual view can rewrite the rest of it (code samples in `[sourcecode]` shortcodes get wrapped in `<pre>` tags). An old post may have no earlier revision to go back to.

1. **Save a copy of the post's raw content first** (from the connection or the export), so it can be compared and put back.
2. **Say how to reach the code view:** in the block editor, Options (⋮, top right) > Code editor; in the classic editor, the Code tab above the text box (Text on older versions). Say to use the menu or tab rather than a keyboard shortcut.
3. **Give the exact text to find and the exact replacement.** For a post with shortcodes or code samples, give the whole corrected post as a file to paste over everything in the code view.
4. **Warn:** paste only in the code view, save (Update) before switching back, and don't switch to the visual view on a classic post with code samples.
5. **Read it back:** fetch the post again, compare it with the saved copy (only the intended lines should differ), and check the live page.

At the end of a fix session, record what was done in the latest spreadsheet straight away with `record_fixes.py` (see `record-fixes.md`), so the next re-check and progress report know about it.
