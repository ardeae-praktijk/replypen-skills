# Responsive images: one master, build-time variants per slot

The committed **master** (≤1600 px WebP, [images.md](images.md)) is the source you can re-derive from later.
**Variants** are derived at build for the **slot** (where the image shows, at what CSS width) and land in the
build output only. Visitors download the variant that fits their slot × screen density, not the master.

> [!NOTE]
> Measured 2026-11 on an Eleventy site (Lighthouse mobile, median of 3, local A/B): home images 968 → 356 KB,
> LCP 3.49 → 3.09 s; a photo page 481 → 173 KB, LCP 3.50 → 2.50 s. Logos shown at ~100 px were loading
> 1600 px masters. Build +3 s locally, +17 s on GitHub Actions (18 → 35 s), output +9.6 MB, no layout change (same page heights at 390 and 1280 px).

## Rules

| Topic | Rule |
|---|---|
| Widths | Steps of ~2×, capped at the master: `160, 320, 640, 960, 1280, 1600`. The browser takes the smallest ≥ slot CSS width × DPR (3× phones: a 100 px logo → 320) |
| `srcset` + `sizes` | `w` descriptors always need `sizes` = the slot's rendered width, not the file's. Lazy images: `sizes="auto, <fallback>"` (layout-computed in Chrome/Edge/Firefox; others read the fallback, e.g. `120px`, `(max-width: 767px) 90vw, 350px`) |
| Measure the slot | Do not guess: read each `<img>`'s rendered width at 390 and 1280 px in the browser (`getBoundingClientRect().width`) and its `currentSrc` after the change |
| `width`/`height` | Always present (no layout shift); authored values are layout (a 100 px icon) and must survive the pipeline |
| Loading | Below the fold `loading="lazy"`; the LCP image never lazy, `fetchpriority="high"` on that one image only |
| CSS background hero | The pipeline never sees it: emit a WebP variant through a filter, put it in `style="--hero: url(…)"`, and `<link rel="preload" as="image" fetchpriority="high">` it. `cover` on a tall phone box needs height × DPR, often the full master, so the win is format + preload, not width |
| Formats | WebP everywhere (plain `<img>`, no markup change). AVIF (~20-30 % smaller, slower encode) only via `<picture>`, which can break CSS like `.card > img`: new sites or components you own |
| Location, naming | Build output only (`/_img/`, never a legacy `/img/` path), content-hashed names, `Cache-Control: public, max-age=31536000, immutable` in `_headers` |
| Old URLs | The master stays copied at its old URL: emails, other sites and search engines keep working |

## Eleventy (`@11ty/eleventy-img` v7 HTML transform)

Rewrites every `<img>` in the built HTML; no template changes needed beyond `sizes` for known slots.
Gotchas found in practice (all handled below):
- a numeric `width="…"` becomes the **only** output width; the plugin overwrites `width`/`height` with the
  master's pixels (a 100 px icon renders 1600 px wide);
- absolute `src` resolves against the input dir, not passthrough folders (`public/` served at `/`).
- add the package with the pnpm major CI runs (`CI=true mise exec pnpm@11 -- pnpm add -D @11ty/eleventy-img`): pnpm 11 refuses
  versions published under a day ago (`minimumReleaseAge`), so a pnpm 10 lockfile with a fresh `sharp` fails CI.

```js
// .eleventy.js (ESM). pnpm add -D @11ty/eleventy-img
import { existsSync } from "node:fs";
import Image, { eleventyImageTransformPlugin } from "@11ty/eleventy-img";
const WIDTHS = [160, 320, 640, 960, 1280, 1600];
const OPTS = { widths: WIDTHS, formats: ["webp"], outputDir: "_site/_img/", urlPath: "/_img/" };
const file = (src) => { const p = decodeURIComponent(src.split(/[?#]/)[0]);       // URL → source file
  return [p.startsWith("/assets/") ? p : "/public" + p].find((f) => existsSync("." + f)); };
export default function (cfg) {
  cfg.htmlTransformer.addPosthtmlPlugin("html", () => (tree) => { tree.match({ tag: "img" }, (img) => {
    const a = img.attrs || {}, f = a.src && !/^(https?:|data:|\/\/)/.test(a.src) && file(a.src);
    if (!f) { a["eleventy:ignore"] = ""; return img; }                              // remote/missing: as written
    a.src = f;
    a.sizes ||= a.width > 0 ? `auto, min(100vw, ${a.width}px)` : "auto, 100vw";
    if (a.width && a.height) [a["data-keep-w"], a["data-keep-h"]] = [a.width, a.height];
    if (a.width) a["eleventy:widths"] ||= WIDTHS.join(",");
    return img; }); return tree; }, { priority: 1 });                              // runs before the plugin
  cfg.addPlugin(eleventyImageTransformPlugin, { ...OPTS, htmlOptions: { imgAttributes: { decoding: "async" } } });
  cfg.htmlTransformer.addPosthtmlPlugin("html", () => (tree) => { tree.match({ tag: "img" }, (img) => {
    const a = img.attrs || {};
    if (a["data-keep-w"]) [a.width, a.height] = [a["data-keep-w"], a["data-keep-h"]];
    delete a["data-keep-w"]; delete a["data-keep-h"]; return img; }); return tree; }, { priority: -2 });
  cfg.addAsyncFilter("image_url", async (src) =>                                    // CSS backgrounds
    (await Image("." + file(src), { ...OPTS, widths: ["auto"] })).webp[0].url);
}
```

Layout: `{% if hero %}<link rel="preload" as="image" href="{{ hero | image_url }}" fetchpriority="high">{% endif %}`;
page: front matter `hero: /path.jpg`, `style="--hero: url('{{ hero | image_url }}')"`. CI needs nothing extra:
`build.sh` cleans `_site`, so all ~500 variants are re-encoded every build (+17 s on GitHub Actions).

## Astro (`astro:assets`)

One wrapper component around `<Picture>` (or `<Image>`): `formats={['avif','webp']}`, `layout="constrained"`,
`width` = the largest CSS width shown (srcset tops out at 2×), `sizes` per slot, `priority` on the LCP image
only (eager, `fetchpriority="high"`). In `astro.config`: `image: { layout: 'constrained', responsiveStyles: true,
breakpoints: [640, 828, 1080, 1280, 1600, 1920], service: { …sharp, config: { avif: { effort: 2 } } } }`: fewer
widths and a faster AVIF effort, because encoding dominates the uncached CI build. Images live in `src/assets`
(imported), not `public/`, or Astro cannot transform them.

## Proof before the preview

Lighthouse mobile on 2-3 pages before vs after (LCP, image bytes), build time, output size, and full-page
screenshots at 390 and 1280 px with a pixel diff (same page heights = no layout shift).

Sources: [web.dev responsive images](https://web.dev/learn/design/responsive-images),
[MDN responsive images](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images),
[web.dev fetchpriority](https://web.dev/articles/fetch-priority),
[Eleventy Image](https://www.11ty.dev/docs/plugins/image/),
[Astro images](https://docs.astro.build/en/guides/images/),
[caniuse `sizes="auto"`](https://caniuse.com/mdn-html_elements_img_sizes_auto).
