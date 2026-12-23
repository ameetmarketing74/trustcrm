/* One CRM tag. What it does and how to use it: tracking-tag/README.md */
(() => {
  try {
    const d = document, loc = location, me = d.currentScript, json = JSON.stringify;
    if (!me || window.OneCRM) return;
    const key = me.dataset.site, api = new URL(me.src).origin + "/api/v1/";
    const TAGS = "utm_source utm_medium utm_campaign utm_content utm_term gclid gbraid wbraid fbclid".split(" ");
    let visitor = null, ref, lastPage, bar;

    const here = () => loc.origin + loc.pathname;
    const getCookie = (n) => {
      const m = d.cookie.match("(?:^|; )" + n + "=([^;]*)");
      return m && decodeURIComponent(m[1]);
    };
    const setCookie = (n, v, days) => {
      d.cookie = `${n}=${encodeURIComponent(v)};path=/;SameSite=Lax;max-age=${days * 86400}` +
        (loc.protocol == "https:" ? ";Secure" : "");
    };
    // No 0, O, 1 or I, so a code is easy to read out.
    const random = (n) => Array.from(crypto.getRandomValues(new Uint8Array(n)),
      (b) => "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[b % 32]).join("");
    const make = (tag, props) => Object.assign(d.createElement(tag), props);
    const safely = (f) => (e) => { try { f(e); } catch {} };
    const on = (type, f) => addEventListener(type, safely(f), true);

    // This visit, read once: single-page sites drop the tags from the address later.
    const now = { at: new Date().toISOString(), landing_page: here().slice(0, 200) };
    const query = new URLSearchParams(loc.search);
    let tagged = false;
    TAGS.forEach((t, i) => {
      const v = query.get(t);
      if (v) { now[t] = v.slice(0, i < 5 ? 100 : 300); tagged = true; }
    });
    const from = d.referrer && new URL(d.referrer);
    if (from && from.host != loc.host) now.referrer = (from.origin + from.pathname).slice(0, 200);
    const fresh = { first_touch: now, last_touch: now };
    let touch = fresh;

    // UK and EU visitors are asked first. The time zone tells us, without looking up an address.
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const choice = getCookie("oc_c");
    let allowed = choice ? choice == 1
      : !/^(Europe|Atlantic\/(Can|Mad|Azo|Rey|Fa)|Asia\/(Nic|Fam))/.test(zone);

    const start = () => {
      let saved;
      try { saved = JSON.parse(getCookie("oc_t")); } catch {}
      visitor = getCookie("oc_v");
      if (saved) touch = { first_touch: saved.first_touch, last_touch: tagged ? now : saved.last_touch };
      if (!saved || !visitor || tagged) {
        visitor = visitor || random(24);
        let text = json(touch);
        // Browsers drop cookies over 4 KB, so long ones lose the least useful parts.
        if (encodeURIComponent(text).length > 3800)
          text = json(touch, (k, v) => /page|referrer|content|term/.test(k) ? undefined : v);
        setCookie("oc_v", visitor, 90);
        setCookie("oc_t", text, 90);
      }
      view();
    };
    const track = (type, extra) => allowed && navigator.sendBeacon(api + "events",
      json({ site_key: key, type, visitor_id: visitor, page: here(), ...touch, ...extra }));
    const view = () => {
      if (allowed && lastPage != here()) { lastPage = here(); track("page_view"); }
    };

    // Flat fields for a form: the last touch, the page and the visitor.
    const fields = () => {
      const f = { page_url: here() };
      if (visitor) f.visitor_id = visitor;
      TAGS.forEach((t) => { if (touch.last_touch[t]) f[t] = touch.last_touch[t]; });
      return f;
    };
    const sendLead = (data) => fetch(api + "leads", {
      method: "POST", keepalive: true,
      body: json({ ...fields(), ...data, site_key: key, ...touch })
    }).then((r) => r.ok, () => false);

    on("submit", (e) => {
      const form = e.target, data = {};
      if (form.querySelector("[type=password]")) return;
      if (form.hasAttribute("data-onecrm")) {
        for (const el of form.elements) {
          const n = el.dataset.crm || el.name;
          if (n && el.value && !/file|submit|button/.test(el.type) &&
            (!/checkbox|radio/.test(el.type) || el.checked)) data[n] = el.value;
        }
        sendLead(data);
      }
      if (/^post$/i.test(form.getAttribute("method"))) {
        Object.entries(fields()).forEach(([name, value]) => {
          const el = form.querySelector(`[name=${name}]`);
          if (!el) form.append(make("input", { type: "hidden", name, value }));
          else if (!el.value) el.value = value;
        });
      }
      track("form_submit");
    });

    on("click", (e) => {
      const a = e.target.closest("a[href]");
      if (!allowed || !a || !/^(wa\.me|api\.whatsapp\.com)$/.test(a.hostname)) return;
      ref = ref || random(6);
      const u = new URL(a.href), text = u.searchParams.get("text") || "Hi";
      if (!text.includes("Ref: ")) {
        u.searchParams.set("text", text + "\nRef: " + ref);
        a.href = u.href.replace(/\+/g, "%20");
      }
      track("wa_click", { ref });
    });

    const consent = (yes) => {
      if (bar) bar.remove();
      setCookie("oc_c", yes ? 1 : 0, 180);
      allowed = yes;
      if (yes) return start();
      visitor = null;
      touch = fresh;
      setCookie("oc_v", "", 0);
      setCookie("oc_t", "", 0);
    };
    const ask = () => {
      bar = make("div", { role: "region", ariaLabel: "Cookies" });
      bar.style = "position:fixed;inset:auto 0 0;z-index:99999;display:flex;flex-wrap:wrap;gap:8px 16px;place-items:center;place-content:center;padding:16px;background:#fff;color:#1B1F2A;border-top:1px solid #E4DFD6";
      bar.append("We use cookies to see which page or ad brought you here.");
      ["Accept", "Decline"].forEach((textContent, i) => {
        const b = make("button", { type: "button", textContent, onclick: () => consent(!i) });
        b.style = "min-height:44px;padding:0 16px;border:0;border-radius:8px;background:#1F2A44;color:#fff;font:inherit";
        bar.append(b);
      });
      d.body.append(bar);
    };

    window.OneCRM = { getTouch: () => ({ visitor_id: visitor, ...touch }), sendLead, consent };
    const push = history.pushState;
    history.pushState = function (...args) { push.apply(this, args); safely(view)(); };
    on("popstate", view);
    if (allowed) start();
    else if (!choice) d.body ? ask() : on("DOMContentLoaded", ask);
  } catch {}
})();
