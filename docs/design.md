# One CRM: design

Taken from the design canvas (https://claude.ai/artifact/JCAzDodAfwTgEndXWiRgzM) and Amit's standing design rules. The goal: clean and easy to read. At a glance Amit sees where each number came from, what it is for, and how it is doing.

## Rules that never bend

- **Light mode** for the admin panel.
- **One main colour (deep navy), one accent (terracotta)**, warm neutral grounds. No rainbow token sets.
- **Never:** gradients, glassmorphism, blurred blobs, gradient mesh backgrounds, floating card stacks, purple, indigo or cyan, emoji as icons, stock illustration packs (Undraw, Storyset and the like), looping or parallax animation.
- **Type:** Inter only. Never Roboto or a bare system font stack.
- **Cards:** flat or lightly raised (1 px border, no heavy shadow).
- **Buttons:** solid fills or strong outlines. A ghost-only button is never the main action.
- **Spacing:** 8 pt grid (4 px allowed only inside tight components). Generous padding, nothing cramped.
- **Icons:** one style only, outlined (for example Lucide, 1.5 px stroke). Never mix outlined and filled.
- **Motion:** subtle only. 150 to 200 ms fades and slides, and none at all under `prefers-reduced-motion`.

## Colours

| Token | Hex | Use |
| --- | --- | --- |
| `--navy` | `#1F2A44` | Main colour: side nav, headings, primary buttons, stage tags |
| `--terracotta` | `#C4622D` | The one accent: active nav item, overdue flags, key action, focus ring. Fills, borders and text of 18 px bold and up |
| `--terracotta-text` | `#A9501F` | Terracotta for small text and for button fills with white text (passes 4.5:1) |
| `--ground` | `#F7F5F1` | Page background |
| `--surface` | `#FFFFFF` | Cards and tables |
| `--surface-muted` | `#FBFAF7` | Table header rows |
| `--line` | `#E4DFD6` | Borders and dividers |
| `--ink` | `#1B1F2A` | Body text |
| `--muted` | `#5E6472` | Labels and second lines |
| `--forest` | `#2F6B4F` | Won and growth only |

Contrast checked: navy on ground 13:1, muted on ground 5.4:1, forest on white 6.3:1. Plain `#C4622D` on white is only 4.1:1, so small terracotta text uses `#A9501F`.

The tokens are in `admin/static/css/tokens.css`.

## Type (Inter)

| Role | Size / weight |
| --- | --- |
| Page title | 32 px, 700 |
| Section heading | 20 px, 600 |
| Body (tables, notes, chats) | 15 px, 400 |
| Label (field names, second lines) | 13 px, 500, `--muted` |
| Big number on a stat card | 28 px, 700, tabular figures |

Use `font-variant-numeric: tabular-nums` for every column of numbers.

## Components

- **Buttons:** Primary = navy fill, white text. Secondary = navy 1.5 px outline, navy text. Key action (one per screen at most) = `--terracotta-text` fill, white text. Height 40 px, radius 8 px, touch target at least 44 px.
- **Tags (the clean-data rule made visible):**
  - **Source tag:** outlined pill (1 px `--navy` border, navy text). Example: `WhatsApp`, `Google Ads`.
  - **Site or app tag:** filled pill (light navy tint `#E8EBF1`, navy text). Example: `ameetpandey.co.uk`.
  - **Stage tag:** solid navy pill, white text.
  - Every lead row and card shows a source tag and a site or app tag, in that order.
- **Stat card:** white, 1 px line border, radius 12 px, 24 px padding. Label on top, big number, one muted line under it (for example "12 more than last week").
- **Tables:** white, 1 px line border, radius 12 px, header row `--surface-muted` 13 px 600 muted text, cells 12 x 16 px padding, numbers right-aligned.
- **Filters bar:** the same three selects on every page: Source, Site or app, Dates. Native `<select>` with `<label>`.
- **Trend line:** a small inline SVG sparkline in navy, no fill, no gradient.
- **Side nav:** navy background, white text, active item with a 3 px terracotta marker and a slightly lighter navy fill.

## Accessibility

- Real `<button>`, `<a href>`, `<input>` with `<label>`. No click handlers on divs.
- `aria-label` on icon-only buttons.
- Visible focus ring (2 px terracotta outline, 2 px offset).
- Colour is never the only signal: overdue also says "Overdue", won also says "Won".

## The five screens

1. **Home dashboard:** headline sentence ("42 leads this week at ₹1,840 each") and one line under it on what stands out. Filters bar. Four stat cards: Leads, Ad spend (INR), Won value, Return on investment. Table "By source platform: where leads came from" (Source, Leads, Spend, Cost per lead, Won). Table "By site or app: what the leads were for" (Site or app, Leads, Main source, Won, Market). A "Leads each day" sparkline. "Follow-ups due today" list, each line with its source and site tags. Link "Open pipeline".
2. **Pipeline:** headline ("11 open leads, 3 won this week"), filters, "Add lead" button. Columns New, Contacted, Demo, Proposal, Won (Replied and Lost behind a toggle). Each card: name and city, value in its own currency, source tag, site or app tag, next step ("Reply today", "Overdue since Mon"). Drag to change stage.
3. **Lead page:** name, contact person, languages. Tags row (source, for, stage). Buttons "Move to <next stage>" and "Add follow-up". Panel "Where this lead came from": source platform, site or app, campaign, ad, first touch, last touch, market and currency, value (own currency and INR). "Tags the CRM saved" line with the raw UTM and referral values. "Next follow-up" box. "WhatsApp chat and history" timeline with customer, bot and Amit messages and system events, a "Take over from the bot" button, and a reply box that says how long the 24-hour window stays open.
4. **Brand:** this page.
5. **Big picture:** four columns: Where data comes from, How it gets in, One database, What you see and do. Footer line: "The CRM only reads from ad and Google accounts. It never edits or spends."

Sample names and numbers in the canvas are only there to show the layout. Never ship them as seed data.
