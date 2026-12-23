# Chunk prompts for Cursor

Paste one chunk at a time into Cursor's Agent chat. Each prompt is in three blocks: Intent, Structure, Style. The Cursor rules in `.cursor/rules/` already cover the stack, design and safety, so the prompts stay short.

After each chunk: run the tests, check the "Done when" line yourself, commit, then move on.

---

## Chunk 1: Foundations (database, login, app shell)

**Intent**
Set up the FastAPI app, connect it to Neon, create the first tables, add Amit's login, and build the admin shell with the side nav, so Amit can log in and see an empty leads inbox.

**Structure**
- `backend/pyproject.toml` with FastAPI, uvicorn, SQLModel, Alembic, psycopg (v3), pydantic-settings, jinja2, python-multipart, argon2-cffi, pyotp, itsdangerous, httpx, pytest.
- `backend/app/config.py` (settings from env, see `.env.example`), `db.py` (engine with `pool_pre_ping`, Neon `sslmode=require`), `main.py` (mount routers, static files from `admin/static`, templates from `admin/templates`).
- Models and first Alembic migration: `properties`, `site_keys`, `pipeline_stages` (seed the 7 default stages), `fx_rates`, `contacts`, `leads`, `activities`, `audit_log`, plus the `source_platform` enum.
- Login: one admin user created by a CLI command (`python -m app.cli create-admin`), argon2 password, TOTP second step (TODO(open-question #7) if not answered), session cookie, CSRF, logout.
- Admin shell `admin/templates/base.html`: navy side nav (Home, Leads and pipeline, WhatsApp chats, Follow-ups, Campaigns and ROI, Clients and projects, Money, Analytics, Settings), filters bar partial (Source, Site or app, Dates), empty Leads inbox page with an empty state.
- `GET /healthz`. A `Dockerfile`. Tests for login and health.
- README section: how to run locally (`uvicorn app.main:app --reload` from `backend/`), how to run migrations against the Neon `dev` branch.

**Style**
Light mode, tokens from `admin/static/css/tokens.css`, Inter, flat cards, strong headings, 8 pt spacing, solid navy primary buttons. No gradients, glass, purple or cyan. Empty state is plain text and one button, no illustration.

**Done when:** Amit logs in and sees an empty inbox.

---

## Chunk 2: Lead intake and tracking tag

**Intent**
Every site and app can send leads and visits to the CRM, and every lead arrives tagged with its source platform, its site or app, and its first and last touch.

**Structure**
- `POST /api/v1/leads`: `X-Site-Key` header, allowed origins per key, rate limit, honeypot, size limit. Fields per `docs/architecture.md` section 6. Phone to E.164, dedupe contact by phone then email, same contact + property within 7 days adds an activity instead of a new lead. Writes `leads.source_platform` (`website_form` unless a click id or UTM says paid: `gclid/gbraid/wbraid` = `google_ads`, `fbclid` or `utm_source=meta|facebook|instagram` = `meta_ads`).
- `POST /api/v1/events` and tables `visitors`, `events` (migration).
- `GET /t.js` serves `tracking-tag/src/t.js`. Build the tag: reads UTM, click ids, referrer, landing page; cookies `oc_v` (visitor id) and `oc_t` (first and last touch, 90 days); adds hidden fields to forms; `window.OneCRM.getTouch()`; page views by `sendBeacon`; rewrites `wa.me` links with a short `Ref:` code; consent banner for UK/EU visitors (no cookies or events until yes). Under 5 KB, no dependencies.
- Settings pages: Properties (add site, app or offer) and Site keys (create, revoke, allowed origins).
- `tracking-tag/README.md`: the one `<head>` line, an Astro form example, a Lovable guide.
- `flutter-sdk/one_crm_tracker`: Dart package with `OneCrm.init(siteKey, endpoint)`, install referrer, deep-link UTM, `appOpen()`, `sendEnquiry()`. README with usage.
- Tests: lead API (key, origin, dedupe, source detection), events API.
- Site list: TODO(open-question #1). App list: TODO(open-question #2).

**Style**
Settings pages follow `docs/design.md` (tables, tags, solid buttons). The consent banner is small, bottom of the page, plain text, two solid buttons (Accept, Decline), no overlay.

**Done when:** a test form on one site creates a lead tagged with that site and its UTM source.

---

## Chunk 3: Import outreach sheets

**Intent**
Bring the existing outreach rows (Dubai clinics, UK plumbing and heating, later Gulf clinics) into the CRM as leads, so nothing tracked in the Google Sheet is lost.

**Structure**
- Settings > Import: upload a CSV (one tab of "Dubai dental clinics outreach", downloaded by Amit), pick the property (offer) and market, map columns (name, WhatsApp/phone, email, status, sent on, response), preview the first 20 rows, then import.
- Status maps to stage (Sent = Contacted, Replied = Replied, Bounced = Lost with a note, Not sent = New). "Sent on" and "Response" become activities.
- `source_platform = manual_import`. Dedupe with chunk 2's rules. An import log row per file.
- Tests with a small fake CSV.

**Style**
A three-step page (Upload, Map, Preview and import) with a step indicator in navy, plain tables, one solid primary button per step.

**Done when:** all those rows show as leads with the right stage.

---

## Chunk 4: Leads inbox, lead page, pipeline

**Intent**
Amit can find any lead, see where it came from, and move it from New to Won.

**Structure**
- Leads inbox: table with filters (source, site or app, campaign, stage, market, dates), search by name, phone, email. HTMX for filtering without page reloads. Pagination.
- Lead page: header with tags (source, for, stage), "Move to <next stage>" and "Add follow-up"; panel "Where this lead came from" (source platform, site or app, campaign, ad, first touch, last touch, market, value in own currency and INR); "Tags the CRM saved" line; timeline of activities; add a note.
- Pipeline: kanban columns by stage, drag a card to change stage (HTMX + a small sortable script), card shows name, city, value, source tag, site or app tag, next step.
- Every stage change writes an activity and an audit log row.
- Tests for stage changes and filters.

**Style**
Exactly as the Lead and Pipeline screens in `docs/design.md`. Source tag outlined, site or app tag filled, stage solid navy.

**Done when:** Amit can work a lead from New to Won in the CRM.

---

## Chunk 5: Follow-ups and reminders

**Intent**
No lead is forgotten: every lead can have a next follow-up, and Amit sees what is due today the moment he opens the CRM.

**Structure**
- `follow_ups` table (migration). Add, complete, skip, reschedule from the lead page.
- Follow-ups page: Due today, Overdue, This week.
- Home: "Follow-ups due today" list at the top, each with its source and site tags.
- Job: optional morning email of the day's list (TODO(open-question #8)).
- Tests.

**Style**
Overdue items show a terracotta marker and the word "Overdue". Lists, not cards. Plain dates in Indian time.

**Done when:** a follow-up set for today shows on Home.

---

## Chunk 6: WhatsApp Cloud API leads and bot

**Intent**
Every chat on Amit's WhatsApp Cloud API number becomes a lead in the CRM, tagged with the ad or site page it came from, with the bot's whole conversation saved and a way for Amit to take over.

**Structure**
- `GET /webhooks/whatsapp` (verify token) and `POST /webhooks/whatsapp` (signature check with `META_APP_SECRET`, 200 fast, background processing, idempotent on message id).
- Tables `wa_conversations`, `wa_messages` (migration).
- New chat: contact + lead, `source_platform = whatsapp`; click-to-WhatsApp `referral` (ad id, ctwa_clid, headline) ties it to a campaign; a `Ref:` code from the site tag ties it to that visit's touches.
- Bot: `services/whatsapp_bot.py`, moved from the current dental demo bot (TODO(open-question #5)). Sends through the Graph API with `WHATSAPP_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID`.
- WhatsApp chats page and the chat on the lead page; "Take over from the bot" (bot off for that chat); reply box with time left in the 24-hour window; template send after it.
- Message statuses (sent, delivered, read, failed) update `wa_messages`.
- Tests with recorded fake webhook payloads (no real numbers).
- Number: +91 93XXX XX877, TODO(open-question #4) to confirm. Amit switches the webhook in his Meta app himself after testing.

**Style**
Chat timeline like the Lead page design: customer messages left on white, bot and Amit messages right on a light navy tint, each with who and when. "Take over from the bot" is the one terracotta key action on that screen.

**Done when:** a test message to the number creates a lead with the chat on it.

---

## Chunk 7: Campaigns and ROI

**Intent**
Amit sees what each campaign cost and what it brought in, so he knows where to put money next.

**Structure**
- Tables `campaigns`, `ad_spend_daily` (migration).
- Campaigns page: list with source, property, spend, leads, cost per lead, won value, ROI. Add campaign, type in daily spend, or upload a CSV (date, campaign, spend, currency, impressions, clicks).
- Leads link to campaigns by UTM campaign, ad id or manual pick.
- FX job fills `fx_rates` daily (a free FX source; TODO pick one and say which). Totals in INR at the rate of each day.
- ROI = (won value - spend) / spend. Cost per lead = spend / leads.
- Tests for the maths with fixed FX rates.

**Style**
One table, numbers right-aligned with tabular figures, each amount in its own currency with INR beside totals. ROI in forest when positive, plain ink when negative, with a + or - sign.

**Done when:** one campaign shows spend, leads and ROI.

---

## Chunk 8: Clients, projects, payments

**Intent**
A won lead becomes a client with a project, and Amit always knows what each client has paid and still owes.

**Structure**
- Tables `clients`, `projects`, `invoices`, `payments` (migration).
- "Mark as won" on a lead creates the client and opens a new project form.
- Clients and projects page: status, price, invoiced, paid, owed.
- Money page: received this month, owed, by currency and in INR.
- Invoice records only (number, amount, dates, status). No payment gateway.
- Tests for paid and owed sums across currencies.

**Style**
Same tables and stat cards as Home. Owed amounts past due show a terracotta marker and the word "Overdue".

**Done when:** a project shows price, paid and owed.

---

## Chunk 9: Overview pages

**Intent**
Home answers at a glance: where did leads come from this week, what were they for, what did they cost, and how are they doing.

**Structure**
- Home: headline sentence, filters bar, four stat cards (Leads, Ad spend, Won value, ROI), table by source platform, table by site or app, leads-each-day sparkline, follow-ups due today.
- One overview page per source platform and per site or app (same layout, filtered).
- Queries in `services/overview.py`, with tests on fake data.

**Style**
Exactly the Home dashboard in `docs/design.md`. Inline SVG sparklines, no chart library needed. No gradients.

**Done when:** Home answers "where did leads come from this week and what did they cost" at a glance.

---

## Chunk 10: Ads data sync (Meta, Google Ads), read-only

**Intent**
Real spend and results come in every night, so ROI uses real numbers instead of typed ones.

**Structure**
- `integrations` table (migration), tokens encrypted with `ENCRYPTION_KEY`.
- Settings > Integrations: add a Meta ad account (read-only token) and a Google Ads account (developer token + OAuth refresh token, read-only).
- Nightly jobs: Meta Marketing API insights per campaign per day; Google Ads API (GAQL) per campaign per day. Upsert into `campaigns` and `ad_spend_daily` with `origin = sync`.
- Read-only: only GET/report calls. No create, update, pause or budget calls anywhere.
- Last sync time and last error shown in Settings.
- Tests with recorded fake API responses.

**Style**
Integrations page: one row per account with status ("Synced 6 h ago", "Needs sign-in") as text plus a small tag. Solid "Connect" buttons.

**Done when:** last 30 days of Meta and Google spend appear without typing.

---

## Chunk 11: Analytics sync, read-only

**Intent**
One place for every site and app's numbers: visits, search clicks, top queries, installs and earnings.

**Structure**
- Service account JSON from env (`GOOGLE_SERVICE_ACCOUNT_JSON`), added by Amit as a viewer on each property.
- Nightly jobs: GA4 Data API (visits, users per property), Search Console (clicks, impressions, CTR, position, top queries into `search_queries_daily`), Play Console reports (installs, uninstalls, rating), AdMob and AdSense (earnings, read-only OAuth).
- Everything into `metrics_daily` with `source_platform` and `property_id`.
- Analytics page per site or app.
- Tests with fake responses.

**Style**
Per-property page: a row of stat cards, one sparkline each, a top-queries table. Same filters as everywhere.

**Done when:** each site/app page shows visits, search clicks and installs.

---

## Chunk 12: Offers library and replies to enquiries

**Intent**
Every enquiry gets an instant thank-you, and a tailored reply drafted from the right offer waits for Amit's one-tap approval.

**Structure**
- Tables `offers`, `reply_drafts` (migration).
- Settings > Offers: service, market, language, price, short pitch, proposal link, auto-send switch (off by default).
- On a new lead: instant thank-you on its own channel (WhatsApp within the 24-hour window, or email); Gemini drafts a reply from the matching offer; the draft waits in an Approvals queue (approve, edit, reject).
- Auto-send only for offers where Amit switched it on.
- Follow-up reminder if the lead doesn't answer in N days.
- Only to inbound leads. No bulk or cold sends.
- Tests (Gemini mocked).

**Style**
Approvals queue as a list: lead name, tags, the draft in full, and two buttons (Approve and send in navy, Edit as outline). Never hide the draft text.

**Done when:** a new enquiry gets an instant thank-you and a drafted reply waiting for approval.

---

## Chunk 13: Competitor ads and AI ad suggestions

**Intent**
Amit sees what similar businesses advertise and gets better ad ideas based on what already works for him.

**Structure**
- First check and write down: the Meta Ad Library API may only return political ads and ads shown in the EU. If so, the competitor view uses saved links and notes Amit adds by hand from the public Ad Library page.
- Competitor ads page: by market and service.
- Gemini writes ad text and design briefs from the top-performing campaigns and won leads (data from chunks 7 and 10).
- Suggestions are text only. Nothing is created or published in any ad account.

**Style**
Briefs as plain cards with headline, body, call to action and the reason ("based on your best Dubai campaign"). Copy button on each.

**Done when:** a competitor ads view and three Gemini ad briefs from top ads exist.
