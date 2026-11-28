# Disk use of site checkouts (macOS, APFS)

`du` overstates: pnpm installs `node_modules` as APFS clones of its store, so a 24 MiB tree often frees
0.2 MiB. Measure what deletion really frees (APFS private bytes, per part):

```bash
python3 ~/.agents/skills/website-dev/scripts/site_disk.py report ~/code/*/site-*
```

> [!NOTE]
> Measured on seven sites (2026-11): 898 MiB in `du`, 768 MiB private. The real weight is the site's own
> images, PDFs and video, held three times: in `.git`, in the checkout, and copied into `_site/`.

| Part | Keep or reclaim |
|---|---|
| `.git` | Keep a normal full clone. Blobless (`--filter=blob:none`) saved ≤25 MiB per site because old assets are still at HEAD, and its lazy fetch broke a long `git log -p` midway. Shallow breaks sitemap `<lastmod>` (git dates per page). |
| Many packs or loose objects (`git count-objects -v`: packs > 10, size > 10 MiB) | `git gc` once; refs and history unchanged (25 MiB on one site). |
| `_site/`, `dist/`, `.astro/`, `.wrangler/tmp` | Regenerable: free on idle sites. `pnpm install && bash build.sh` rebuilt a byte-identical `_site/`. |
| `node_modules/` | ~0 private when installed with the site's pinned pnpm; one pnpm major per machine keeps one store (a second major duplicates every package). Reinstall a tree whose private bytes are high. |
| `.wrangler/state` | Never delete: local D1/KV/R2 data. |
| Tracked assets | Compress images (WebP/AVIF) before the first commit; keep imports and provenance dumps out of the site repo. A committed file stays in every clone's history after deletion. |

Free idle sites (dry run first; skips dirty checkouts and ones built or installed in the last 14 days):

```bash
python3 ~/.agents/skills/website-dev/scripts/site_disk.py clean ~/code/*/site-*
python3 ~/.agents/skills/website-dev/scripts/site_disk.py clean --yes ~/code/*/site-*
```

It removes only git-ignored, regenerable directories, and `node_modules` only next to a `pnpm-lock.yaml`.
