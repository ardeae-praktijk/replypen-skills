# Images and PDFs: commit web-sized, never originals

A site repo holds what visitors download, not the camera or print original: every committed byte sits in
every clone's history forever, in the checkout, and again in `_site/`.

> [!NOTE]
> Measured 2026-11 on two sites: images ≤1600 px as WebP took 72 → 24 MiB and 66 → 19 MiB; a 32-page
> print brochure went 19.6 → 1.8 MiB at screen quality with no visible difference on screen.

| Asset | Rule |
|---|---|
| Photo, screenshot, illustration | ≤1600 px on the longest side, WebP quality 80 (keep PNG only for flat UI art that is smaller as PNG) |
| Smaller display variants | Generated at build for each slot, never committed: [responsive-images.md](responsive-images.md) |
| PDF (brochure, report) | Screen quality (`/ebook`, ~150 dpi); the print file stays with the customer |
| Animated GIF | MP4/WebM `<video autoplay muted loop playsinline>` |
| Logos, icons | SVG |

```bash
S=~/.agents/skills/website-dev/scripts/shrink_assets.sh
git ls-files '*.png' '*.jpg' '*.jpeg' '*.webp' '*.pdf' | tr '\n' '\0' | xargs -0 $S          # same names, no reference edits
$S --webp public/img/hero.png      # writes hero.webp: update every reference, then git rm the png
```

- New or replaced asset: shrink it before the first commit.
- Shrinking existing assets is visitor-visible: branch, preview, owner's OK (the loop, steps 6 and 9-10).
  Renaming to `.webp` breaks external links to the old URL: add a 301 in `_redirects` for any image a
  search engine or another site may link to. Put those static lines **above the first splat or `:placeholder`
  rule**: Cloudflare counts every rule below one as dynamic and silently drops all past 100.
- Keep the format (shrink in place only) for images other systems fetch: the product's emails and PDFs
  (Outlook and PDF renderers lack WebP; `git grep` the app repos for the site's domain), `og:image`/share
  images, favicons, and any file the site's tests pin.
- Old originals stay in Git history; only new clones of a rewritten history would drop them. Do not rewrite history.
