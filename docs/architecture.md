# One CRM: architecture

Status: plan only. Nothing is built yet. Written 23 Dec 2026 from the plan agreed with Amit.

## 1. What it is

One private admin panel for Amit's own business, with one user (Amit). Every lead from every site, WhatsApp chat and ad campaign lands here. Follow-ups, money, projects, ad results and site/app analytics sit in the same place.

### The clean-data rule

Every lead, message and number carries two tags:

- **`source_platform`**: where it came from. Fixed list (a Postgres enum or a reference table, never free text):
  `website_form`, `whatsapp`, `meta_ads`, `google_ads`, `google_search`, `play_store`, `admob`, `adsense`, `email`, `manual_import`.
- **`property_id`**: what it is for. One row per site, app or offer in `properties`, such as `ameetpandey.co.uk`, `Save Video`, `Dubai dental WhatsApp bot`.

Because both come from fixed lists, filters and totals always add up. Every page has the same three filters: source, site or app, and dates.

## 2. Tech stack

| Part | Choice |
| --- | --- |
| Database | Neon Postgres, one new project for the CRM, a `dev` branch for testing |
| App | One FastAPI app (Python 3.12). Serves the lead API, the WhatsApp webhook, the tracking endpoint and the admin pages |
| Admin pages | Server-rendered Jinja2 templates + HTMX. One codebase, no separate frontend build |
| Data layer | SQLModel (on SQLAlchemy 2) with Alembic migrations |
| Scheduled jobs | A small job runner for nightly syncs, reminder checks and FX rates (host cron or Cloud Scheduler, depending on hosting) |
| AI | Gemini API, for reply drafts (chunk 12) and ad suggestions (chunk 13) |
| Secrets | Environment variables on the host. Ad and Google tokens stored encrypted in the database |
| Sites tag | Plain JavaScript, no dependencies, under 5 KB (`tracking-tag/`) |
| App SDK | Dart package for Flutter apps (`flutter-sdk/`) |

## 3. Folder layout (target)

```
one-crm/
  backend/
    app/
      main.py              FastAPI app, routers mounted here
      config.py            settings from environment
      db.py                engine and session (Neon)
      models/              SQLModel tables, one file per area
      routers/
        api_leads.py       POST /api/v1/leads
        api_track.py       POST /api/v1/events, GET /t.js
        webhooks_whatsapp.py
        admin_*.py         admin pages
      services/            dedupe, attribution, fx, whatsapp, gemini, syncs
      jobs/                nightly syncs, reminders, fx
    migrations/            Alembic
    tests/
    pyproject.toml
  admin/
    templates/             Jinja2 templates (base.html, pages, partials)
    static/css/tokens.css  design tokens
    static/css/app.css
    static/js/htmx.min.js
  tracking-tag/
    src/t.js
    README.md
  flutter-sdk/
    one_crm_tracker/       Dart package
  docs/
```

## 4. Hosting (open question)

Vercel Hobby is paused, and FastAPI with webhooks and scheduled jobs fits a normal app host better. Check prices before picking.

1. **Google Cloud Run:** scales to zero, has a free tier, Cloud Scheduler for jobs. Fits well since GA4 and Search Console use Google service accounts anyway. Cold starts must stay fast enough for Meta's webhook timeout.
2. **Render:** simple web service plus cron jobs. The free tier sleeps, which delays webhooks, so it needs a paid plan.
3. **Railway or Fly.io:** similar to Render.

The CRM lives on a subdomain, for example `crm.<one of Amit's domains>`. Amit picks the domain and deploys. Keep the app host-neutral (a `Dockerfile`, settings from env) until this is decided.

## 5. Data model

Every table that holds a lead, message or number has `source_platform` and `property_id`. All tables get `id` (UUID or bigint), `created_at`, `updated_at`. Money is stored as `amount` (numeric(12,2)) plus `currency` (ISO code).

### Reference

- **properties:** id, name, slug, type (`website`, `app`, `offer`), domain or package name, market (`IN`, `AE`, `UK`, `US`, `other`), currency, active.
- **site_keys:** property_id, public_key, allowed_origins (array), active.
- **pipeline_stages:** name, position. Default: New, Contacted, Replied, Demo, Proposal, Won, Lost.
- **fx_rates:** date, currency, rate_to_inr.

### People and leads

- **contacts:** name, company, phone (E.164), email, country, language. Unique on phone and on email, so duplicates merge.
- **leads:** contact_id, property_id, source_platform, campaign_id, stage_id, service_wanted, value_amount, value_currency, owner, first_seen_at, last_activity_at, UTM fields (utm_source, utm_medium, utm_campaign, utm_content, utm_term), click ids (gclid, gbraid, wbraid, fbclid), WhatsApp ad referral (ad_id, ctwa_clid, headline), first_touch (json), last_touch (json), visitor_id, raw_payload (jsonb).
- **activities:** lead_id, type (`form`, `wa_in`, `wa_out`, `email`, `call`, `note`, `stage_change`), body, at, by (`bot`, `amit`, `system`).
- **follow_ups:** lead_id, due_at, note, status (`open`, `done`, `skipped`).

### Tracking

- **visitors:** anonymous visitor_id, property_id, first_touch (json), last_touch (json), contact_id (set once they enquire).
- **events:** visitor_id, property_id, source_platform, type (`page_view`, `app_open`, `form_submit`, `wa_click`), page, at, meta (jsonb).

### WhatsApp

- **wa_conversations:** contact_id, lead_id, wa_number, last_inbound_at (for the 24-hour window), bot_on (bool).
- **wa_messages:** conversation_id, direction (`in`, `out`), meta_message_id (unique), type, body, status (`sent`, `delivered`, `read`, `failed`), at, by (`bot`, `amit`, `customer`).

### Campaigns and money

- **campaigns:** name, source_platform, property_id, external_id (Meta or Google campaign id), market, start, end, budget_amount, budget_currency.
- **ad_spend_daily:** campaign_id, date, spend_amount, currency, impressions, clicks, platform_leads, origin (`typed`, `upload`, `sync`). Unique on (campaign_id, date).
- **clients:** contact_id, from_lead_id.
- **projects:** client_id, property_id, title, price_amount, currency, status, start, due.
- **invoices:** project_id, number, amount, currency, issued, due, status.
- **payments:** invoice_id, amount, currency, received_at, method, note.

### Analytics (one long table, so every chart works the same way)

- **metrics_daily:** date, source_platform, property_id, campaign_id (nullable), metric (`visits`, `users`, `clicks`, `impressions`, `ctr`, `position`, `installs`, `uninstalls`, `rating`, `ad_revenue`, ...), value, currency (money metrics only). Unique on (date, source_platform, property_id, campaign_id, metric).
- **search_queries_daily:** date, property_id, query, page, clicks, impressions, position.

### Offers and replies (phase 2)

- **offers:** property_id, service, market, language, price_amount, currency, short_pitch, proposal_link, auto_send (default false).
- **reply_drafts:** lead_id, offer_id, channel (`whatsapp`, `email`), body, status (`waiting`, `approved`, `sent`, `rejected`).

### System

- **integrations:** platform, account_label, encrypted_token, scopes, last_sync_at, last_error.
- **audit_log:** actor, action, entity, entity_id, before (jsonb), after (jsonb), at.

## 6. How each source gets in

### Site forms (chunk 2)

- One endpoint: `POST /api/v1/leads`, with the site's public key in `X-Site-Key`.
- Fields: name, phone, email, message, service, page_url, utm_*, click ids, visitor_id, consent.
- A small form snippet for Astro sites and a short guide for Lovable sites. Each form keeps working as it does now if the CRM is down (the CRM call is extra, not a replacement).
- Protection: allowed origins per key (CORS), rate limit per IP and key, hidden honeypot field, body size limit, phone normalised to E.164.
- Dedupe: match contact by phone, then email. Same contact + same property within 7 days adds an activity to the open lead instead of a new lead.

### Tracking tag for every site and app (chunk 2)

One first-party tag, like a Google Analytics tag but owned by the CRM, so every enquiry carries its source. GA4 stays for full analytics. The tag only tracks where leads come from.

**Websites**

- One line in each site's `<head>`:
  `<script src="https://crm.[your domain]/t.js" data-site="ameetpandey-co-uk" async></script>`
- It reads `utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, `utm_term`, `gclid`, `gbraid`, `wbraid`, `fbclid`, `document.referrer` and the landing page.
- **First and last touch:** kept in a first-party cookie `oc_t` for 90 days (first touch never overwritten, last touch updated on each tagged visit). Anonymous `visitor_id` in cookie `oc_v`.
- **Forms:** adds hidden fields with those tags to every form on the page, so each enquiry lands already tagged. Also exposes `window.OneCRM.getTouch()` for custom forms.
- **Page views:** sends light `page_view` events to `POST /api/v1/events` with `navigator.sendBeacon`.
- **WhatsApp buttons:** rewrites each `wa.me` link to add a short reference code to the first message (for example `Ref: A7K2`), so a chat started from a site page is tied to that visit. The webhook looks the code up in `events`.
- **Consent:** UK and EU visitors see a small cookie banner, and the tag sets no cookies and sends no events until they say yes. Forms still work without it (they send what the URL holds, with no cookie).
- Size under 5 KB, no dependencies, fails silently.

**Flutter apps**

- A Dart package `one_crm_tracker`: reads the Play Store install referrer (via the `play_install_referrer` plugin or similar) and deep-link UTM tags, sends `app_open` events and in-app enquiries to the same endpoints with the app's site key.

### Existing outreach sheets (chunk 3)

- One-time import from the Google Sheet "Dubai dental clinics outreach": tabs Clinics, UK plumbing & heating, UK plumbing & heating 2 (and Gulf clinics once it exists).
- Amit downloads each tab as CSV and uploads it in Settings > Import. No Google sign-in needed for this.
- Status, "Sent on" date and reply column map to stage and activities. Source platform: `manual_import`. Property: the matching offer (Dubai dental WhatsApp bot, UK trades CRM).
- A preview step shows the mapping before anything is saved.

### WhatsApp Cloud API (chunk 6)

- Number: **+91 93XXX XX877** (heard on a call; Amit to confirm the digits).
- Endpoints: `GET /webhooks/whatsapp` for Meta's verify step (`hub.verify_token`), `POST /webhooks/whatsapp` for messages and statuses.
- Every POST is checked against the `X-Hub-Signature-256` header with the Meta app secret. Reply 200 fast and do the work in a background task.
- The CRM becomes the number's only webhook, replacing the dummy dental admin. Amit changes the webhook address in his Meta app once chunk 6 is live and tested.
- New chat = new or merged contact + lead, source `whatsapp`.
- **Click-to-WhatsApp ads:** the first message carries a `referral` object (source_id = ad id, ctwa_clid, headline). The lead is tied to that campaign.
- **Site reference code:** if the first message holds a `Ref:` code from the tag, the lead gets that visit's first and last touch.
- **Bot:** the bot logic moves into the CRM (`services/whatsapp_bot.py`). Every bot and human message is saved on the lead.
- **Take over:** Amit switches the bot off on a chat and replies from the lead page. Free-form replies only within 24 hours of the customer's last message; after that only Meta-approved templates. The reply box shows how long is left.
- Message ids are unique, so Meta's retries never create duplicates.

### Ad spend (chunk 7, then chunk 10)

- Phase 1: type in or upload a CSV per campaign per day.
- Phase 2: nightly read-only sync from the Meta Marketing API (insights) and the Google Ads API.

### Analytics (chunk 11)

- GA4 Data API, Search Console API, Play Console reports: one Google service account added as a viewer to each property. Works across all of Amit's Google accounts.
- AdMob and AdSense: a read-only Google sign-in per account.
- Nightly sync into `metrics_daily` and `search_queries_daily`.

## 7. Screens

- **Home:** one row per platform and one row per site/app. Each row: leads this week, cost per lead, won value, and a small trend line. Due-today follow-ups at the top.
- **Leads inbox:** table with filters for source, property, campaign, stage, market, date.
- **Lead page:** contact, tags, stage, value, "where this lead came from" panel, full timeline (form, WhatsApp chat, notes), follow-ups, and a Take over button for WhatsApp.
- **Pipeline:** columns by stage, drag to move. Each card shows its source tag and its site or app tag.
- **Follow-ups:** due today, overdue, this week.
- **WhatsApp chats:** all conversations, bot on/off, 24-hour window.
- **Campaigns:** spend, leads, cost per lead, won value, ROI per campaign, with source and property tags.
- **Clients and projects:** status, price, invoiced, paid, owed.
- **Money:** received this month, owed, by currency and in INR.
- **Analytics (phase 2):** a page per site/app with visits, search clicks, top queries, installs, earnings.
- **Settings:** properties, site keys, stages, integrations, offers, import.

Design rules: `docs/design.md`.

## 8. Money and currency

- Every amount keeps its own currency (INR, AED, GBP, USD, QAR, SAR and so on).
- Totals and ROI show in INR, using the daily FX rate on the date of the spend or payment (nightly job fills `fx_rates`).
- ROI per campaign = (won value - spend) / spend. Cost per lead = spend / leads.

## 9. Security and privacy

- One admin login (Amit). Password (argon2 hash) plus a second step (TOTP authenticator, or email code). Session cookie: HttpOnly, Secure, SameSite=Lax. CSRF token on every admin form.
- All secrets in host settings, never in code or in the repo. Ad and Google tokens encrypted at rest (Fernet key from env).
- Ad and analytics access is read-only. The CRM never creates, edits, pauses or spends on ads.
- Replies only go to people who enquired, never to cold lists. Auto-send is off until Amit switches it on for an offer.
- Audit log of every send, stage change and setting change.
- Daily database backups through Neon branches or snapshots.
- Personal data: store only what forms and chats send; a "delete contact" action removes the contact, its leads and messages.

## 10. The 13 chunks

Each chunk ships on its own and is usable before the next starts. The prompt for each is in `docs/chunk-prompts.md`.

| # | Chunk | Phase | Done when |
| --- | --- | --- | --- |
| 1 | Foundations: database, login, app shell | 1 | Amit logs in and sees an empty inbox |
| 2 | Lead intake and tracking tag | 1 | A test form on one site creates a lead tagged with that site and its UTM source |
| 3 | Import outreach sheets | 1 | All sheet rows show as leads with the right stage |
| 4 | Inbox, lead page, pipeline | 1 | Amit can work a lead from New to Won in the CRM |
| 5 | Follow-ups and reminders | 1 | A follow-up set for today shows on Home |
| 6 | WhatsApp leads and bot | 1 | A test message to the number creates a lead with the chat on it |
| 7 | Campaigns and ROI | 1 | One campaign shows spend, leads and ROI |
| 8 | Clients, projects, payments | 1 | A project shows price, paid and owed |
| 9 | Overview pages | 1 | Home answers "where did leads come from this week and what did they cost" at a glance |
| 10 | Ads data sync, read-only | 2 | Last 30 days of Meta and Google spend appear without typing |
| 11 | Analytics sync, read-only | 2 | Each site/app page shows visits, search clicks and installs |
| 12 | Offers library and replies | 2 | A new enquiry gets an instant thank-you and a drafted reply waiting for approval |
| 13 | Competitor ads and AI ad suggestions | 3 | A competitor ads view and three Gemini ad briefs from top ads |

### Chunk notes

- **10 needs:** a Meta read-only token for the ad account; a Google Ads developer token (approval can take days, apply early) and a read-only sign-in.
- **11 needs:** a Google service account added as viewer to each GA4 property, Search Console site and Play Console; AdMob/AdSense read-only sign-ins.
- **12:** offers per service and market, instant thank-you, Gemini-written reply from the matching offer, approval queue, per-offer auto-send switch (off by default), follow-up reminder if no answer. WhatsApp replies after 24 hours need an approved template.
- **13:** Meta Ad Library view and Gemini ad text and design briefs from top-performing ads. To check first: the Ad Library API may only return political ads and ads shown in the EU, so Dubai and India competitors may need the public Ad Library page instead.
