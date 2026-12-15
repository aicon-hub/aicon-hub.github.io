# Post package checklist

Run these before a package is pushed. Each line comes from a defect that reached the live site or nearly did.

## Share images

- `og:image` and `twitter:image` must point at this post's own poster, normally `https://aicon-hub.github.io/assets/<pkg>/poster.png`.
- Do not point them at `https://aicon-hub.github.io/assets/og/<slug>.svg` unless that file actually exists in `assets/og/`. The build does not create it.
- Check that neither tag carries a URL from another post. A copied `twitter:image` pointing at a different guide has shipped twice.
- After publishing, open the live article and confirm the two image URLs in the head return 200.
- Note: `scripts/remote_media.py` strips share images from posts with no official publisher media record, so such a post ships without an `og:image` whatever the package says. The site build then sets `twitter:card` to `summary`. That is site policy, not a package defect.

## Article head

- `<title>`, `rel="canonical"`, `og:url`, `article:published_time` and the JSON-LD `datePublished` all name this slug and this date.
- `<meta name="description">` ends in a full sentence. The build's audit prints "Description audit: N cut descriptions"; it must print 0.

## Images and assets

- Every `<img src>` resolves under `assets/<pkg>/`. Figures are 1920x1080 unless the package says otherwise.
- `assets/<pkg>/poster.png` (1080x1080) and `assets/<pkg>/poster-vertical.png` (1080x1920) are both present. The card uses `poster.png`; the vertical one is for WhatsApp Status.
- No state emblem, no other post's poster, no dead hotlink.

## Deadlines

- Add a deadline block and card `data-deadlines` only when the article itself states the date, and make the card match the article exactly.
- A post with no stated date ships with no deadline and no Closing soon entry.

## Text and source

- Money lines cite the official order number, PDF or page, with the date checked.
- Footer, byline and mailto links stay as the site has them.
- No "not tested" or "not verified" labels; state the fact plainly instead.
