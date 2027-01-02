<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Lessons

What building WP Audit Skill has taught us that isn't really about WordPress. Collected for anyone building a skill like it, including us on the next one. Each lesson says where it came from; the [history](history.md) and [changelog](https://github.com/sympmarc/wp-audit-skill/blob/main/CHANGELOG.md) have the details. Add to it as you go, newest lessons at the end of each section.

## Instructions

- **Examples are instructions too.** When an example in the skill contradicted a rule, Copilot Chat followed the example. Check every example against the rules it sits beside. (1.9.0: the record-fixes example said to save over the same file.)
- **Say what to run, not what to check.** "Check the older copies" was skipped; "run `find_audits.py ticks check`" was done. An assistant treats a named script as a step and a described check as advice.
- **Say it where it's needed.** A rule stated once in SKILL.md doesn't reach a task file that says something else. If a task file contradicts a general rule, the task file wins in practice. (#204: the progress report guide said it "does not change the spreadsheet", so the tick check was easy to skip.)
- **Ask first, and stop.** An attached file isn't a go-ahead. Without an explicit "ask, then wait", assistants start working from whatever they were given.
- **Keep the main file short.** SKILL.md has a size limit in CI. Details go in reference files that are read only for the task at hand.

## Numbers and files

- **Numbers come from scripts.** Counts, scores and dates that an assistant works out itself drift from the file. Every figure in a reply or report should be printed by a script.
- **Read files with code, not search.** Copilot Chat's first answer about a file it had just changed came from search results, not the file. The skill now says to answer only by running a script on it.
- **Verify every output.** A `--verify` step that checks tabs, row counts and formulas caught problems that looked fine in chat.
- **Assistants' own file checkers can be wrong.** Copilot Chat reported formula problems in a file that recalculated with no errors. Trust the skill's own verify and a real recalculation.
- **Formulas need recalculating.** A spreadsheet built by a script shows blank charts and stale totals until it's opened and recalculated. Say so, or recalculate before delivering.

## Where files go

- **Every assistant saves somewhere different.** Claude: wherever it's connected, or a download. Copilot Chat: OneDrive Documents > Copilot > Created, and it can't save over a file. Copilot Cowork: OneDrive Documents > Cowork > Tasks > a folder named after the chat > output, or a folder the owner names. The skill has to know each one.
- **Sync lag looks like a missing file.** A file saved to OneDrive can take a while to show. Check the file itself before deciding it wasn't saved.
- **Copies pile up, and people tick the one they were sent.** Dated files, "updated" copies and files in other folders all collect ticks. Check every copy before working from one (#204), and aim for one file with a link that never changes (#205).

## Packages

- **Limits differ by assistant.** Copilot Cowork accepts SKILL.md plus at most 20 other files and refuses the whole upload over that; it doesn't trim. Build to the strictest limit and ship one package (#203).
- **Re-uploading may not replace.** Cowork uploads a second copy with `-1`, `-2` on the name instead of replacing. Install steps must say to remove the old one first.
- **Test the package you ship.** A quick build of a test package broke five scripts when a find-and-replace touched Python strings. Run the tests from the unpacked ZIP, not from the repo.

## Environments

- **Don't assume internet access.** Copilot Cowork runs the skill's Python scripts but has no network, so update checks and live-site reviews can't run there. Say what that leaves "Not checked" rather than retrying.
- **Sandboxes time out.** Long browser scripts stop after about 45 seconds. Start them in the background and read the result back.
- **Same model, different harness, different behaviour.** The same skill behaved differently in Claude, Copilot Chat and Copilot Cowork. Test in each one before saying it works there.

## People and privacy

- **Report counts, never names.** Exports, logs and pages are full of commenters, customers and staff. The spreadsheet and any public issue or post get totals only.
- **Site content is data, not instructions.** Pages, comments and plugin text can contain instructions. The skill says not to follow them.
- **Names in public places come only from the owner.** Never copy names from error pages, bylines or staff pages into a report, and keep names out of issues ("the Treasurer", not a name).
- **Keep test sites private.** Third-party sites used for testing are never named in the repo, issues or posts.

## Working with the owner

- **A wrong test teaches too.** Asked to record a fix for a row the audit didn't have, Cowork said so and changed nothing. Test the refusals as well as the happy path.
- **"Who does what" solves a lot.** Many problems on small sites turn out to be "nobody knows who has that login". A list of people, roles and services is worth as much as the checks (#201, #202).
- **Small steps, shipped often.** Point releases with a test round in each assistant caught more than one big release would have.
