<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# WP Audit Skill style guide

How the WP Audit Skill brand looks: the logo, colours and type, for the docs site, the spreadsheet, progress reports and social posts. The files are in this folder.

## Logo

The mark is five rounded tiles: four areas of the audit (cleanup, security, upkeep, accessibility) and a green tick for done.

| File | Use it for |
|---|---|
| `mark.svg`, `mark.png` | The mark on its own, 3:2, on a white or light background. |
| `logo-square-navy.svg` (+ `.png`, `-400.png`) | **Small square uses**: social avatars, the Scorecard, app icons. The mark on a white card on navy. |
| `logo-square-white.svg` (+ `.png`, `-400.png`) | Small square uses on a light background. |
| `logo-square-name-navy.png`, `logo-square-name-white.png` | **Large square uses** (about 200 pixels and up): link previews, post images, a page logo. The name is added under the mark. |
| `banner-strip.png`, `banner-card.png` (+ `@2x`) | The README and docs pages, and wide social images. |
| `favicon.svg`, `favicon-32.png`, `apple-touch-icon.png` | The docs site. |

- **The name goes only on large uses.** At avatar size it turns into a smudge and takes away from the mark.
- The square logos are sized so nothing is cut off when a site crops them to a circle.
- Keep the tiles' colours and order. Don't stretch, recolour, outline or add effects.
- Leave clear space around the mark of at least half a tile.
- Always give the logo alt text: "WP Audit Skill".

## Colours

### Brand

| Colour | Hex | Use |
|---|---|---|
| Navy | `#13233D` | Banner and square-logo background; the Scorecard's title band. |
| Cleanup tile | `#1F2A44` | Broom tile. |
| Security tile | `#B5481F` | Shield tile. |
| Upkeep tile | `#5B3A99` | Wrench tile. |
| Accessibility tile | `#2F5FA8` | Figure tile. |
| Done tile | `#1E7A4C` | Tick tile; grade A badge in the banner. |
| Card | `#F7F9FB` | The Scorecard card in the banner. |

White text passes WCAG AA (4.5:1) on every brand colour: 15.7:1 on navy, 5.3:1 on the done green, the lowest.

### Spreadsheet

| Role | Hex | Notes |
|---|---|---|
| Title band | `#13233D` | White title; date line `#C9D3E0` (10.4:1). |
| Table headers | `#1F3A4D` | White text (11.9:1). **Proposed:** change to `#13233D` so there is one navy. |
| Secondary text | `#5A6570` | Date lines, captions (5.9:1 on white). |
| Notes that need attention | `#8A5A00` | "Limited", "new since last check" (5.9:1). |
| Links | `#0B5CAD` | Underlined (6.7:1). |
| Row lines | `#D9DEE3` | Thin bottom borders. |
| Work done bar, "fixed" in charts | `#1D9E75` | Bar only; see "To fix" below. |
| Score trend line | `#534AB7` | Chart line and markers. |
| Better / worse | `#1E7B34` / `#B42318` | "Change" column text (5.3:1, 6.6:1). |

Fills behind black text (all above 15:1):

| Meaning | Fill |
|---|---|
| High priority; grade D or F; "Fails" | `#F8D2CC` (criteria tab `#F4C7C3`) |
| Medium priority; grade C; "Partly checked" | `#FCE9BF` (criteria tab `#FCE8B2`) |
| Low priority | `#E3EDF3` |
| Info | `#F1F3F5` |
| Grade A or B; "No failures found" | `#D5EDDA` (criteria tab `#D9EAD3`) |

**To fix** (our own spreadsheet should meet the contrast it checks for):
- Done rows and the credit line use `#8A949E` (3.1:1) and "weighted by importance" uses `#1D9E75` (3.4:1), both below 4.5:1 for text. Use `#5A6570` for done rows (with the strike-through) and the credit, and `#137A5A` or darker for the green label.
- The criteria tab's fills differ slightly from the other tabs'. Use one set.

## Type

- **Spreadsheet:** Calibri, 11 point; the Scorecard title 15 point bold. Calibri is on every Excel install; Aptos is Excel's newer default and could replace it later.
- **Graphics** (logos with the name, banners, social images): Inter, bold for the name.
- **Docs site:** the site theme's default type.

## Writing

- The name is **WP Audit Skill**; the skill ID is `wp-audit-skill`. Credit: Marc D. Anderson, Sympraxis Consulting.
- Plain words, short sentences, American spelling. Say what was checked and what wasn't.
- Tested in Claude, Microsoft 365 Copilot Chat and Copilot Cowork; built to the Agent Skills standard.
