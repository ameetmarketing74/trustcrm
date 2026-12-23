# One CRM

One private admin panel for Amit's own business. Every lead from every site, WhatsApp chat and ad campaign lands here. Follow-ups, money, projects, ad results and site/app analytics sit in the same place.

**The clean-data rule (Amit's words):** "I can understand data from which platform, for what platform, and how they are performing." So every lead and every number carries two tags:

- **Source platform:** where it came from (fixed list).
- **Property:** which site, app or offer it is for.

This folder is a starter. Nothing is built yet: it holds the plan, the design rules, the Cursor rules and one prompt per build chunk. The code folders are empty placeholders.

## What's in here

| Path | What it is |
| --- | --- |
| `docs/architecture.md` | The full architecture: stack, data model, every lead source, tracking tag, WhatsApp, ads, analytics, auto-replies, security, the 13 chunks |
| `docs/design.md` | Colours, type, components and the five screens |
| `docs/chunk-prompts.md` | One prompt per chunk, in Intent / Structure / Style blocks, to paste into Cursor |
| `docs/open-questions.md` | What still needs Amit's answer before or during the build |
| `.cursor/rules/` | Rules Cursor's AI reads on every request (stack, design, safety, how to work) |
| `AGENTS.md` | A short pointer for any AI agent that opens the folder |
| `.env.example` | Every setting the app will need, with no real values |
| `backend/` | FastAPI app (empty) |
| `admin/` | Admin page templates and styles, served by the FastAPI app (empty, plus the colour tokens) |
| `tracking-tag/` | The first-party JS tag for all sites (empty) |
| `flutter-sdk/` | The Dart package for the Flutter apps (empty) |

## How to start in Cursor

1. Unzip this folder and open it in Cursor (File > Open Folder).
2. Check that Cursor sees the rules: open Cursor Settings > Rules and look for the four project rules (01-project, 02-backend, 03-design, 04-safety).
3. Read `docs/open-questions.md` and answer what you can. Chunk 1 needs the Neon go-ahead and a hosting choice.
4. Create the Neon project yourself (or tell Cursor to, once you're happy), and put its connection string in a `.env` file copied from `.env.example`. Never commit `.env`.
5. Open `docs/chunk-prompts.md`, copy the **Chunk 1** prompt into Cursor's Agent chat, and let it build.
6. Review what it made against the chunk's "Done when" line. Run it locally (`uvicorn` command in the chunk 1 prompt) and check it in the browser.
7. Commit, then move to the next chunk. One chunk at a time, each usable before the next starts.

## Build order

| # | Chunk | Phase |
| --- | --- | --- |
| 1 | Foundations: database, login, app shell | 1 |
| 2 | Lead intake and tracking tag for all sites and apps | 1 |
| 3 | Import existing outreach sheets | 1 |
| 4 | Leads inbox, lead page, pipeline | 1 |
| 5 | Follow-ups and reminders | 1 |
| 6 | WhatsApp Cloud API leads and bot | 1 |
| 7 | Campaigns and ROI (spend typed in or uploaded) | 1 |
| 8 | Clients, projects, payments | 1 |
| 9 | Overview pages | 1 |
| 10 | Ads data sync (Meta, Google Ads), read-only | 2 |
| 11 | Analytics sync (GA4, Search Console, Play, AdMob, AdSense), read-only | 2 |
| 12 | Offers library and replies to enquiries (approval first) | 2 |
| 13 | Competitor ads and AI ad suggestions | 3 |

## Stack in one line

Neon Postgres + FastAPI (Python) + Jinja2/HTMX admin pages + Gemini API, with a small JS tag for sites and a Dart package for Flutter apps.

## Reference

- Architecture doc (original): https://claude.ai/artifact/Mqm8YNCviQetMvzKXPHG1D
- Design canvas (original): https://claude.ai/artifact/JCAzDodAfwTgEndXWiRgzM
