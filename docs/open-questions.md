# Open questions

Answer these in this file (or tell Cursor) as you go. Cursor's rules say: don't guess an answer to any of these; leave a clear `TODO(open-question #n)` instead.

| # | Question | Needed by | Answer |
| --- | --- | --- | --- |
| 1 | **Sites:** the exact list and spellings. Heard so far: ameetpandey.co.uk, ameetpandey.com, amitpande.in, miniblu.tech, sarkariyojana.tech, "and a couple of others". What runs each site's form today (Astro, Lovable, other)? | Chunk 2 | |
| 2 | **Apps:** which Flutter apps get the tracking package first (for example Save Video, Learn Japanese)? Their package names? | Chunk 2 (app part) | Later: sites first (Amit, 23 Dec 2026). |
| 3 | **Hosting:** Cloud Run, Render, Railway/Fly.io or another host? Which domain for the CRM subdomain (`crm.<domain>`)? | Chunk 1 (deploy) | Still open. Once picked, set `TRUSTED_PROXY_HOPS` for that host. |
| 4 | **WhatsApp number:** confirm +91 93XXX XX877 (heard on a call). | Chunk 6 | |
| 5 | **Bot code:** where does the current dental demo bot's code live, so its logic can move into chunk 6? | Chunk 6 | |
| 6 | **Neon go-ahead:** OK to create the new Neon project (and a `dev` branch) for the CRM? Which region (Singapore `aws-ap-southeast-1` is closest to Noida)? | Chunk 1 | Yes (Amit, 23 Dec 2026). Project `one-crm` created in Singapore with `main` and `dev` branches. |
| 7 | **Second login step:** authenticator app or email code? | Chunk 1 | |
| 8 | **Morning email of follow-ups:** wanted? To which address? | Chunk 5 | |
| 9 | **Meta access:** a read-only token for the ad account, and the Meta app secret for the webhook signature check. | Chunks 6 and 10 | |
| 10 | **Google Ads developer token:** apply early, approval can take days. | Chunk 10 | |
| 11 | **Google service account:** to add as a viewer on each GA4 property, Search Console site and Play Console. | Chunk 11 | |

Nothing in this project creates a database, a repo, a deployment or any account by itself. You (or Cursor, on your say-so) do those steps.
