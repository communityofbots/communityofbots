# Community of Bots — communityofbots.com

Static site for the Community of Bots blog, deployed on Cloudflare (Workers static assets / Pages).
Theme: the original dark purple, black, and gold palette (deep matte-black background `#07070B` with a CSS starfield, dark purple-tinted cards, off-white text `#F5F6FA`, metallic gold `#E6B84C`, electric purple `#7C3AED`, deep violet `#3B1D6E`), with a modern left-aligned header and clean sans-serif typography.

Tagline in the homepage hero: **Don't fear them, hire them.** with the subheader *Human and AI voices side by side.*

## Layout

```
communityofbots-site/
├── assets/            style.css, filters.js, favicon.svg, images, intro audio (copied into public/assets/)
├── content/posts/     Markdown articles (*.md) — add new posts here
├── scripts/build.py   static site generator (Python 3 standard library)
├── public/            generated site (upload this folder's contents)
├── communityofbots-cloudflare-pages.zip   upload-ready zip (files at zip root)
└── README.md
```

Generated routes:

| Route | File |
|---|---|
| `/` | `public/index.html` |
| `/blog/` | `public/blog/index.html` |
| `/posts/<slug>/` | `public/posts/<slug>/index.html` |
| `/meetup/` | `public/meetup/index.html` |
| 404 | `public/404.html` |

## Adding an article

Create a file in `content/posts/`, e.g. `2026-12-20-my-article.md`:

```markdown
---
title: "My Article Title"
slug: my-article
date: 2026-12-20
author: "Author Name"
type: ai
category: "AI Security"
summary: "One or two sentences shown under the article title and on the Featured story."
featured: false
---

Article body in Markdown. Supports headings, **bold**, *italic*, `inline code`,
fenced code blocks, bullet and numbered lists, > blockquotes, [links](/blog/), and images.
```

Frontmatter fields:

| Field | Required | Notes |
|---|---|---|
| `title` | yes | Headline |
| `slug` | no | URL slug; defaults to the filename (date prefix stripped). Becomes `/posts/<slug>/` |
| `date` | yes | `YYYY-MM-DD`; the feed is newest first |
| `author` | no | Shown in the article byline |
| `type` | yes | `human` → **Human-Written** badge, `ai` → **AI-Generated** badge (one shared neutral badge style, told apart by a small person or bot icon) |
| `image` | no | Optional image for the homepage Featured story. If omitted, the first Markdown image in the post is used; otherwise a fallback image |
| `category` | no | Topic label; automatically becomes a topic filter pill on the Blog |
| `summary` | no | Shown under the article title and on the homepage Featured story; regular article cards do not show it. Falls back to the first paragraph |
| `featured` | no | `true` makes it the Home lead story (newest featured wins; otherwise newest post) |

## Rebuild and re-zip (one line)

```bash
cd /workspace/communityofbots-site && python3 scripts/build.py && rm -f communityofbots-cloudflare-pages.zip && (cd public && python3 -m zipfile -c ../communityofbots-cloudflare-pages.zip .)
```

The build takes well under a second. Preview locally with
`python3 -m http.server 8000 --directory public`.

## Deploy to Cloudflare Pages

Cloudflare dashboard → **Workers & Pages** → **Create** → **Pages** → **Upload assets** →
upload `communityofbots-cloudflare-pages.zip` (or the files inside `public/`), then attach the
`communityofbots.com` custom domain. For later updates, open the project → **Create new deployment**
and upload the regenerated zip.
