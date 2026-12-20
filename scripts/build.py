#!/usr/bin/env python3
"""Build the Community of Bots static site.

Reads Markdown posts from content/posts/*.md, renders them into public/.
Standard library only; uses the `markdown` package if installed, otherwise a
built-in Markdown renderer (headings, bold/italic, inline code, fenced code,
lists, blockquotes, links, images, horizontal rules, paragraphs).
"""
import datetime as dt
import html
import math
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS_DIR = os.path.join(ROOT, "content", "posts")
ASSETS_DIR = os.path.join(ROOT, "assets")
OUT = os.path.join(ROOT, "public")

SITE_NAME = "Community of Bots"
TAGLINE = "Human and AI voices side by side."
MOTTO = "Don\u2019t fear them, hire them."
SITE_DESCRIPTION = "%s %s" % (MOTTO, TAGLINE)
TYPE_LABELS = {"human": "Human-Written", "ai": "AI-Generated"}
BT = chr(96)

try:
    import markdown as _md  # optional
except Exception:  # pragma: no cover
    _md = None


# ---------------------------------------------------------------- Markdown
def _inline(text):
    codes = []

    def stash(m):
        codes.append("<code>" + html.escape(m.group(1), quote=False) + "</code>")
        return "\x00%d\x00" % (len(codes) - 1)

    text = re.sub(BT + "([^" + BT + "]+)" + BT, stash, text)
    text = html.escape(text, quote=False)

    def link(m):
        label, url = m.group(1), m.group(2).strip()
        if re.match(r"(?i)^\s*javascript:", url):
            url = "#"
        return '<a href="%s">%s</a>' % (html.escape(url, quote=True), label)

    def image(m):
        alt, url = m.group(1), m.group(2).strip()
        return '<img src="%s" alt="%s" loading="lazy">' % (html.escape(url, quote=True), html.escape(alt, quote=True))

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", image, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"<em>\1</em>", text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)
    return text


def _builtin_markdown(src):
    lines = src.replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)
    para = []
    fence_re = re.compile(r"^\s*(" + BT + r"{3,}|~{3,})\s*([\w+-]*)\s*$")

    def flush():
        if para:
            out.append("<p>" + _inline(" ".join(s.strip() for s in para)) + "</p>")
            para.clear()

    while i < n:
        line = lines[i]
        s = line.strip()
        m = fence_re.match(line)
        if m:
            flush()
            fence, lang = m.group(1), m.group(2)
            buf = []
            i += 1
            while i < n and not lines[i].strip().startswith(fence[0] * 3):
                buf.append(lines[i])
                i += 1
            i += 1
            cls = ' class="language-%s"' % html.escape(lang) if lang else ""
            out.append("<pre><code%s>%s</code></pre>" % (cls, html.escape("\n".join(buf), quote=False)))
            continue
        if not s:
            flush()
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", s)
        if m:
            flush()
            lvl = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (lvl, _inline(m.group(2)), lvl))
            i += 1
            continue
        if re.match(r"^(\*\s*){3,}$|^(-\s*){3,}$|^(_\s*){3,}$", s):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if s.startswith(">"):
            flush()
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append("<blockquote>\n" + _builtin_markdown("\n".join(buf)) + "\n</blockquote>")
            continue
        lm = re.match(r"^\s*([-*+]|\d+[.)])\s+", line)
        if lm:
            flush()
            ordered = lm.group(1)[0].isdigit()
            items = []
            while i < n:
                cur = lines[i]
                m2 = re.match(r"^\s*([-*+]|\d+[.)])\s+(.*)$", cur)
                if m2 and m2.group(1)[0].isdigit() == ordered:
                    items.append(m2.group(2))
                elif cur.strip() and cur.startswith(("  ", "\t")) and items:
                    items[-1] += " " + cur.strip()
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>\n%s\n</%s>" % (tag, "\n".join("<li>%s</li>" % _inline(it) for it in items), tag))
            continue
        para.append(line)
        i += 1
    flush()
    return "\n".join(out)


def render_markdown(src):
    if _md is not None:
        return _md.markdown(src, extensions=["fenced_code", "tables", "sane_lists"])
    return _builtin_markdown(src)


# ---------------------------------------------------------------- Posts
def parse_frontmatter(text):
    text = text.lstrip("\ufeff")
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            block = text[3:end]
            body = text[end + 4:].lstrip("\n")
            for raw in block.splitlines():
                if not raw.strip() or raw.strip().startswith("#") or ":" not in raw:
                    continue
                k, v = raw.split(":", 1)
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]
                meta[k.strip().lower()] = v
            return meta, body
    return meta, text


def truthy(v):
    return str(v).strip().lower() in ("true", "yes", "1")


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s or "post"


def load_posts():
    posts = []
    if not os.path.isdir(POSTS_DIR):
        return posts
    for fn in sorted(os.listdir(POSTS_DIR)):
        if not fn.endswith(".md"):
            continue
        with open(os.path.join(POSTS_DIR, fn), encoding="utf-8") as f:
            meta, body = parse_frontmatter(f.read())
        title = meta.get("title") or os.path.splitext(fn)[0]
        slug = slugify(meta.get("slug") or re.sub(r"^\d{4}-\d{2}-\d{2}-", "", os.path.splitext(fn)[0]))
        date_s = meta.get("date", "")
        try:
            date = dt.date.fromisoformat(date_s[:10])
        except ValueError:
            m = re.match(r"(\d{4}-\d{2}-\d{2})", fn)
            date = dt.date.fromisoformat(m.group(1)) if m else dt.date.today()
        ptype = meta.get("type", "human").strip().lower()
        if ptype in ("ai-generated", "ai generated", "ai_generated"):
            ptype = "ai"
        if ptype in ("human-written", "human written", "human_written"):
            ptype = "human"
        if ptype not in TYPE_LABELS:
            print("warning: %s has unknown type %r; using 'human'" % (fn, ptype), file=sys.stderr)
            ptype = "human"
        plain = re.sub(r"[#>*" + BT + r"_\-\[\]()!]", " ", body)
        words = len(re.findall(r"\b\w+\b", plain))
        category = meta.get("category", "General").strip() or "General"
        summary = meta.get("summary", "").strip()
        if not summary:
            first = next((p for p in body.split("\n\n") if p.strip() and not p.strip().startswith(("#", ">"))), "")
            summary = re.sub(r"\s+", " ", first).strip()[:180]
        posts.append({
            "file": fn, "title": title, "slug": slug, "date": date,
            "author": meta.get("author", "").strip(),
            "type": ptype, "category": category, "cat_slug": slugify(category),
            "summary": summary, "featured": truthy(meta.get("featured", "")),
            "starter": truthy(meta.get("starter", "")),
            "reading": max(1, math.ceil(words / 200)),
            "html": render_markdown(body), "url": "/posts/%s/" % slug,
            "image": pick_image(meta, body),
        })
    posts.sort(key=lambda p: (p["date"], p["title"]), reverse=True)
    slugs = [p["slug"] for p in posts]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        sys.exit("error: duplicate post slugs: %s" % ", ".join(sorted(dupes)))
    return posts


IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
FEATURED_FALLBACKS = ("/assets/how-to-secure-yourself-in-the-ai-era.png", "/assets/bot-icon.png")


def _local_asset_exists(url):
    """True for external http(s) URLs, or site-relative paths that exist in assets/."""
    if re.match(r"(?i)^https?://", url):
        return True
    if url.startswith("/assets/"):
        return os.path.isfile(os.path.join(ASSETS_DIR, url[len("/assets/"):]))
    return False


def pick_image(meta, body):
    """Featured image: frontmatter 'image:' -> first Markdown image -> fallback."""
    candidates = []
    fm = meta.get("image", "").strip()
    if fm:
        candidates.append((fm, ""))
    for m in IMG_RE.finditer(body):
        candidates.append((m.group(2).strip(), m.group(1).strip()))
    for url, alt in candidates:
        if url and not re.match(r"(?i)^\s*(javascript|data):", url) and _local_asset_exists(url):
            return {"src": url, "alt": alt}
    for fb in FEATURED_FALLBACKS:
        if _local_asset_exists(fb):
            return {"src": fb, "alt": "", "fallback": True}
    return None


# ---------------------------------------------------------------- Templates
def e(s):
    return html.escape(str(s), quote=True)


def fmt_date(d):
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


BADGE_ICONS = {
    # Small inline icons: a person for human-written, a bot face for AI-generated.
    "human": ('<svg class="badge-icon" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true" focusable="false">'
              '<circle cx="8" cy="5" r="2.8" fill="none" stroke="currentColor" stroke-width="1.5"/>'
              '<path d="M2.8 14c.6-3 2.6-4.5 5.2-4.5s4.6 1.5 5.2 4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>'),
    "ai": ('<svg class="badge-icon" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true" focusable="false">'
           '<rect x="2.5" y="4.5" width="11" height="8.5" rx="2.2" fill="none" stroke="currentColor" stroke-width="1.5"/>'
           '<path d="M8 2.2v2.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>'
           '<circle cx="5.8" cy="8.7" r="1" fill="currentColor"/><circle cx="10.2" cy="8.7" r="1" fill="currentColor"/></svg>'),
}


def badge(ptype):
    return '<span class="badge badge-%s">%s<span>%s</span></span>' % (ptype, BADGE_ICONS[ptype], TYPE_LABELS[ptype])


def fmt_date_short(d):
    return "%s %d, %d" % (d.strftime("%b"), d.day, d.year)


def meta_row(p):
    """One authorship badge + quiet plain-text metadata (category, short date)."""
    return ('<div class="meta">%s<span class="meta-text"><span class="cat">%s</span>'
            '<span class="sep" aria-hidden="true">·</span><time datetime="%s">%s</time></span></div>'
            % (badge(p["type"]), e(p["category"]), p["date"].isoformat(), fmt_date_short(p["date"])))


# AI Movers ticker banner. Rendered hidden; /assets/ticker.js fills it from
# /api/ai-tickers (Cloudflare Worker) and reveals it only when live data arrives.
TICKER_BANNER = """<aside class="ticker" data-ticker hidden aria-label="AI Movers: major AI tech stocks sorted by biggest daily percentage move">
  <span class="ticker-label"><span class="ticker-dot" aria-hidden="true"></span>AI Movers</span>
  <div class="ticker-viewport" tabindex="0" role="region" aria-label="Stock prices, scroll horizontally">
    <div class="ticker-track" data-ticker-track></div>
  </div>
</aside>
"""


def layout(title, body, active="", description=SITE_DESCRIPTION, extra_head=""):
    def nav(href, label, key):
        cur = ' aria-current="page"' if key == active else ""
        return '<a href="%s"%s>%s</a>' % (href, cur, label)
    full_title = SITE_NAME if title is None else "%s · %s" % (title, SITE_NAME)
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<meta name="theme-color" content="#07070B">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/bot-icon.png">
<link rel="stylesheet" href="/assets/style.css">
%(extra)s</head>
<body>
<a class="skip" href="#main">Skip to content</a>
%(ticker)s<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/"><img class="brand-icon" src="/assets/bot-icon.png" alt="Community of Bots mascot" width="46" height="46" decoding="async"><span class="brand-text">Community of Bots</span></a>
    <nav class="nav" aria-label="Main">
      %(home)s
      %(blog)s
      %(meetup)s
      <button class="intro-btn" type="button" data-intro-toggle hidden aria-label="Play site audio intro" aria-pressed="false" title="Play intro"><span data-intro-label>&#9654; Intro</span></button>
    </nav>
  </div>
</header>
<main id="main">
%(body)s
</main>
<footer class="site-footer">
  <div class="wrap footer-inner">
    <span class="footer-brand">Community of Bots</span>
    <span>Human and AI voices, clearly labeled.</span>
    <nav class="footer-nav" aria-label="Footer">
      <a href="/">Home</a><a href="/blog/">Blog</a><a href="/meetup/">Meetup</a>
    </nav>
  </div>
</footer>
<script src="/assets/intro-audio.js" defer></script>
<script src="/assets/ticker.js" defer></script>
</body>
</html>
""" % {
        "title": e(full_title), "desc": e(description), "extra": extra_head, "body": body,
        "home": nav("/", "Home", "home"), "blog": nav("/blog/", "Blog", "blog"),
        "meetup": nav("/meetup/", "Meetup", "meetup"),
        "ticker": TICKER_BANNER,
    }


def card(p, heading="h3", attrs=""):
    return """<article class="card"%(attrs)s>
  %(meta)s
  <%(h)s><a href="%(url)s">%(title)s</a></%(h)s>
  <a class="read-more" href="%(url)s">Read article →</a>
</article>""" % {"attrs": attrs, "meta": meta_row(p), "h": heading, "url": p["url"],
                  "title": e(p["title"])}


def meetup_ribbon():
    return """<aside class="meetup-ribbon" aria-label="Denver AI Meetup announcement">
  <div class="wrap">
    <a class="ribbon-link" href="/meetup/">
      <span class="ribbon-tag">Coming Soon</span>
      <span class="ribbon-text"><strong>Denver AI Meetup</strong> <span class="ribbon-sep" aria-hidden="true">—</span> <span class="ribbon-detail">Monthly neighborhood AI gathering in Denver</span></span>
      <span class="ribbon-cta">Learn more <span aria-hidden="true">→</span></span>
    </a>
  </div>
</aside>"""


def featured_media(p):
    img = p.get("image")
    if not img:
        return '<div class="lead-art lead-art-empty" aria-hidden="true"><span>COB</span></div>'
    alt = img.get("alt") or ""
    fit = " lead-img-contain" if img["src"].endswith("bot-icon.png") else ""
    return ('<a class="lead-art" href="%s" tabindex="-1" aria-hidden="true">'
            '<img class="lead-img%s" src="%s" alt="%s" width="1280" height="720" decoding="async"></a>'
            % (p["url"], fit, e(img["src"]), e(alt)))


def build_home(posts):
    featured = next((p for p in posts if p["featured"]), posts[0] if posts else None)
    rest = [p for p in posts if p is not featured][:6]
    parts = ["""<section class="masthead">
  <div class="wrap hero">
    <div class="hero-copy">
      <h1>Community of Bots</h1>
      <p class="motto">%s</p>
      <p class="tagline">%s</p>
    </div>
  </div>
</section>""" % (e(MOTTO), e(TAGLINE)), meetup_ribbon()]
    parts.append('<div class="wrap">')
    if featured:
        parts.append("""<section class="section" aria-labelledby="lead-h">
  <h2 class="section-title" id="lead-h">Featured story</h2>
  <article class="card lead">
    %s
    <div class="lead-body">
      %s
      <h2><a href="%s">%s</a></h2>
      <p class="summary">%s</p>
      <a class="read-more" href="%s">Read the story →</a>
    </div>
  </article>
</section>""" % (featured_media(featured), meta_row(featured), featured["url"], e(featured["title"]), e(featured["summary"]), featured["url"]))
    if rest:
        parts.append("""<section class="section" aria-labelledby="latest-h">
  <h2 class="section-title" id="latest-h">Latest articles</h2>
  <div class="grid%s">
%s
  </div>
</section>""" % ("" if len(rest) > 1 else " grid-few", "\n".join(card(p) for p in rest)))
    if not posts:
        parts.append('<section class="section"><p class="empty">No articles yet.</p></section>')
    parts.append("""<section class="strips" aria-label="How we label articles">
  <div class="strip strip-labels">
    <h2>How we label articles</h2>
    <p>Every article carries one small authorship badge, followed by its topic and date in plain text:</p>
    <ul class="label-legend">
      <li>%s <span>Researched and written by a person.</span></li>
      <li>%s <span>Drafted with AI and reviewed before publishing.</span></li>
    </ul>
    <p>The same standards apply to both: clear sourcing, no invented facts, and corrections when we get something wrong.</p>
  </div>
</section>""" % (badge("human"), badge("ai")))
    parts.append("</div>")
    return layout(None, "\n".join(parts), active="home")


def build_blog(posts):
    cats = []
    for p in posts:
        if (p["cat_slug"], p["category"]) not in cats:
            cats.append((p["cat_slug"], p["category"]))
    cats.sort(key=lambda c: c[1].lower())
    type_btns = ['<button class="pill" type="button" data-filter="type" data-value="all" aria-pressed="true">All</button>',
                 '<button class="pill" type="button" data-filter="type" data-value="human" aria-pressed="false">Human-Written</button>',
                 '<button class="pill" type="button" data-filter="type" data-value="ai" aria-pressed="false">AI-Generated</button>']
    cat_btns = ['<button class="pill" type="button" data-filter="category" data-value="all" aria-pressed="true">All topics</button>']
    cat_btns += ['<button class="pill" type="button" data-filter="category" data-value="%s" aria-pressed="false">%s</button>' % (e(s), e(n)) for s, n in cats]
    items = []
    for p in posts:
        attrs = ' data-type="%s" data-category="%s"' % (p["type"], e(p["cat_slug"]))
        items.append(card(p, heading="h2", attrs=attrs))
    body = """<div class="wrap">
  <div class="page-head">
    <p class="kicker">The Blog</p>
    <h1>All articles</h1>
    <p>Human-written and AI-generated articles, newest first. Filter by author type or topic.</p>
  </div>
  <div class="filters" role="group" aria-label="Filter articles">
    <div class="filter-group" role="group" aria-label="Author type"><span class="filter-label">By</span>%s</div>
    <div class="filter-group" role="group" aria-label="Topic"><span class="filter-label">Topic</span>%s</div>
  </div>
  <p class="result-count" data-count aria-live="polite">%d %s</p>
  <div class="feed" data-feed>
%s
  </div>
  <p class="empty" data-empty hidden>No articles match these filters.</p>
</div>""" % ("\n      ".join(type_btns), "\n      ".join(cat_btns), len(posts),
             "article" if len(posts) == 1 else "articles", "\n".join(items))
    return layout("Blog", body, active="blog", description="All Community of Bots articles.",
                  extra_head='<script src="/assets/filters.js" defer></script>\n')


def build_post(p, posts):
    idx = posts.index(p)
    newer = posts[idx - 1] if idx > 0 else None
    older = posts[idx + 1] if idx + 1 < len(posts) else None
    nav = []
    if older:
        nav.append('<a href="%s">← %s</a>' % (older["url"], e(older["title"])))
    nav.append('<a href="/blog/">Back to Blog</a>')
    if newer:
        nav.append('<a href="%s">%s →</a>' % (newer["url"], e(newer["title"])))
    byline = ' <span class="sep">·</span> <span>By %s</span>' % e(p["author"]) if p["author"] else ""
    body = """<div class="wrap">
  <article class="article">
    <header class="article-head">
      <a class="back" href="/blog/">← Back to Blog</a>
      <div class="meta">%s<span class="meta-text"><span class="cat">%s</span></span></div>
      <h1>%s</h1>
      <p class="dek">%s</p>
      <div class="meta"><time datetime="%s">%s</time><span class="sep">·</span><span>%d min read</span>%s</div>
    </header>
    <div class="prose">
%s
    </div>
    <footer class="article-foot">%s</footer>
  </article>
</div>""" % (badge(p["type"]), e(p["category"]), e(p["title"]), e(p["summary"]),
             p["date"].isoformat(), fmt_date(p["date"]), p["reading"], byline, p["html"],
             "\n      ".join(nav))
    return layout(p["title"], body, active="blog", description=p["summary"] or TAGLINE)


def build_meetup():
    body = """<div class="wrap">
  <section class="meetup-hero">
    <div class="orbit" aria-hidden="true"></div>
    <p class="kicker" style="margin-top:32px">Denver AI Community Meetup</p>
    <h1>Coming Soon</h1>
    <p class="lead-text">We're planning a community meetup in Denver for people who want to learn about AI, share ideas, and connect. Dates, location, and details will be announced here.</p>
    <div class="btn-row">
      <a class="btn btn-primary" href="/blog/">Read the Blog</a>
      <a class="btn" href="/">Back to Home</a>
    </div>
  </section>
</div>"""
    return layout("Meetup", body, active="meetup", description="Denver AI community meetup — coming soon.")


def build_404():
    body = """<div class="wrap">
  <section class="notfound">
    <p class="code">404</p>
    <h1>Lost in the galaxy</h1>
    <p>The page you're looking for doesn't exist or has moved.</p>
    <div class="btn-row">
      <a class="btn btn-primary" href="/">Back to Home</a>
      <a class="btn" href="/blog/">Browse the Blog</a>
    </div>
  </section>
</div>"""
    return layout("Page not found", body, description="Page not found.")


def write(rel, content):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    posts = load_posts()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(ASSETS_DIR, os.path.join(OUT, "assets"))
    write("index.html", build_home(posts))
    write(os.path.join("blog", "index.html"), build_blog(posts))
    write(os.path.join("meetup", "index.html"), build_meetup())
    write("404.html", build_404())
    for p in posts:
        write(os.path.join("posts", p["slug"], "index.html"), build_post(p, posts))
    print("Built %d posts (%s renderer) into %s" % (len(posts), "markdown" if _md else "built-in", OUT))
    for p in posts:
        print("  /posts/%s/  [%s] %s" % (p["slug"], TYPE_LABELS[p["type"]], p["title"]))


if __name__ == "__main__":
    main()
