# Tracking tag

One line on a site tells the CRM where each enquiry came from. It has no dependencies and is under 5 KB. If the CRM is down, the site carries on as normal.

## Connect a site

1. In the CRM, go to Settings > Sites, apps and offers, and add the site.
2. Go to Settings > Site keys and create a key for it. Add `http://localhost:4321` (or whichever address you test on) to its list while you are testing.
3. Copy the line the CRM shows you into the site's `<head>`, on every page:

   ```html
   <script src="https://crm.[your domain]/t.js" data-site="your-site_0123456789abcdef" async></script>
   ```

   The key is public: anyone can see it in the page. It only works from the addresses you list.

4. Send a test enquiry, then check it shows in the CRM under Leads with the right site.

The site needs a privacy page that mentions these cookies. If it sends a `Content-Security-Policy` header, allow the CRM's address in `script-src` and `connect-src`.

## Send a form's enquiries

The form keeps working as it does now. The CRM gets an extra copy.

### Astro, or any plain HTML form

Add `data-onecrm` to the form:

```html
<form method="post" action="/your-current-address" data-onecrm>
  <label>Name <input name="name" autocomplete="name"></label>
  <label>Phone <input name="phone" type="tel" autocomplete="tel"></label>
  <label>Email <input name="email" type="email" autocomplete="email" required></label>
  <label>Message <textarea name="message"></textarea></label>
  <input type="hidden" name="service" value="Website design">

  <!-- A trap for bots. People never see it. -->
  <input name="hp_url" tabindex="-1" autocomplete="off" aria-hidden="true"
         style="position:absolute;left:-9999px">

  <button type="submit">Send</button>
</form>
```

The CRM reads `name`, `company`, `phone`, `email`, `message` and `service`. A phone or an email is required. If a field already has another name, keep it and add `data-crm`:

```html
<input name="your-tel" data-crm="phone">
```

### Lovable, or any React form

These forms check the answers in code first, so send the copy once that has passed. Paste this into Lovable:

> **Intent:** Send a copy of each contact form enquiry to my CRM, without changing how the form works now.
>
> **Structure:** In `index.html`, add this line inside `<head>`: [paste the line from the CRM]. In the contact form's submit handler, after the answers pass validation, call `window.OneCRM?.sendLead({ name, phone, email, message, service })`. Don't wait for it, and don't show an error if it fails.
>
> **Style:** Don't change the design, the wording or any other behaviour.

Use `sendLead` or `data-onecrm` on a form, never both, or each enquiry is sent twice.

## What the tag does

- **Where they came from:** reads the UTM tags, `gclid`, `gbraid`, `wbraid`, `fbclid`, the landing page and the referring page. The first visit is never overwritten. The last one changes on each visit with new tags.
- **Forms:** adds those tags as hidden fields to every `method="post"` form, so your current form emails show them too. It leaves alone search forms and forms with a password.
- **Page views:** sends the page address without anything after the `?`.
- **WhatsApp links:** adds a short code to the first message, such as `Ref: A7K2QX`, on `wa.me` and `api.whatsapp.com` links. Chunk 6 uses it to match the chat to the visit.

## Cookies and consent

| Cookie | What it holds | Kept for |
| --- | --- | --- |
| `oc_v` | A random visitor id | 90 days |
| `oc_t` | First and last touch | 90 days |
| `oc_c` | The visitor's answer to the banner | 180 days |

Visitors in the UK and EU see a small banner. Nothing is stored or tracked until they accept. If they decline, only that answer is saved, so they aren't asked on every page. Forms still work, and send only what the current page's address holds.

The tag tells who to ask from the device's time zone, so someone travelling or using a VPN can be judged wrongly.

People must be able to change their mind. Add this to the privacy page:

```html
<button type="button" onclick="OneCRM.consent(false)">Stop tracking me</button>
```

## For developers

- `OneCRM.getTouch()` returns `{ visitor_id, first_touch, last_touch }`.
- `OneCRM.sendLead(data)` sends an enquiry. It resolves to `true` or `false` and never throws.
- `OneCRM.consent(true)` or `OneCRM.consent(false)` records an answer.
- The CRM strips comments and indentation when it serves `src/t.js`. Keep every comment on a line of its own that starts with `//` or `/*`.
