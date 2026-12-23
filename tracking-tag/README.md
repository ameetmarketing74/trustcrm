# tracking-tag

The first-party tracking tag for every site. Empty for now: chunk 2 builds `src/t.js`.

Target: one line in each site's `<head>`:

```html
<script src="https://crm.[your domain]/t.js" data-site="ameetpandey-co-uk" async></script>
```

Spec: `docs/architecture.md`, section 6, "Tracking tag for every site and app".
