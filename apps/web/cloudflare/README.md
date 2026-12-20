# Cloudflare

The site is also served from Cloudflare, on the Worker `wemute` (static assets
only, no server code), at wemute.entropinia.com. Vercel still builds and
deploys `main` on its own and stays as the fallback.

- The Astro build is fully static (no adapter, no server routes), so
  `dist/client` is the whole site.
- `stage.sh` copies `_headers` and `_redirects`, which mirror `headers` and
  `redirects` in `vercel.json`, into `dist/client`. Keep the two in step.
- `wrangler.jsonc`: `drop-trailing-slash` gives `/zh/` → `/zh` like Vercel's
  `cleanUrls` and `trailingSlash: false`, and `404-page` serves `404.html`
  with a 404.
- `.github/workflows/cloudflare.yml` builds with the same public settings as
  the Vercel project (site URL, AdSense client) and deploys on every push to
  `main` that touches `apps/web/`. If a Vercel environment variable changes,
  change it there too. It needs the repo secret `CLOUDFLARE_API_TOKEN`
  (account token, Workers Scripts: Edit).

Local preview, from `apps/web`: `npm run build && cloudflare/stage.sh && npx wrangler@4 dev --config cloudflare/wrangler.jsonc`.
