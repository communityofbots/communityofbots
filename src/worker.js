// Community of Bots — Cloudflare Worker entry.
// Serves the static site from ./public (ASSETS binding) and answers
// GET /api/ai-tickers with live quotes for major AI tech stocks,
// sorted by biggest daily percentage move (absolute value).
//
// Data sources:
//   1. Finnhub (only if the optional FINNHUB_API_KEY secret is set)
//   2. Yahoo Finance public chart endpoint (no API key), used as the default
//      and as the fallback for any symbol Finnhub could not return.
// No prices are hardcoded; if no source returns data the endpoint responds
// with an empty list and the banner stays hidden.

const SYMBOLS = [
  { symbol: "NVDA", name: "NVIDIA" },
  { symbol: "MSFT", name: "Microsoft" },
  { symbol: "GOOGL", name: "Alphabet" },
  { symbol: "META", name: "Meta" },
  { symbol: "AMZN", name: "Amazon" },
  { symbol: "AMD", name: "AMD" },
  { symbol: "AVGO", name: "Broadcom" },
  { symbol: "TSM", name: "TSMC" },
  { symbol: "PLTR", name: "Palantir" },
  { symbol: "ORCL", name: "Oracle" },
  { symbol: "ARM", name: "Arm" },
  { symbol: "ANET", name: "Arista" },
  { symbol: "CRWD", name: "CrowdStrike" },
  { symbol: "PANW", name: "Palo Alto Networks" },
  { symbol: "SMCI", name: "Supermicro" },
];

const TTL_SECONDS = 300;
const BROWSER_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";

function round(n, places) {
  const f = Math.pow(10, places);
  return Math.round(n * f) / f;
}

function makeQuote(symbol, name, price, prevClose) {
  price = Number(price);
  prevClose = Number(prevClose);
  if (!Number.isFinite(price) || price <= 0) return null;
  if (!Number.isFinite(prevClose) || prevClose <= 0) return null;
  const change = price - prevClose;
  return {
    symbol,
    name,
    price: round(price, 2),
    change: round(change, 2),
    changePercent: round((change / prevClose) * 100, 2),
  };
}

async function fetchWithTimeout(url, options, ms) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms || 8000);
  try {
    return await fetch(url, Object.assign({}, options, { signal: controller.signal }));
  } finally {
    clearTimeout(timer);
  }
}

// Yahoo Finance chart endpoint: range=1d means meta.chartPreviousClose is the
// previous trading session's close, so the change is the daily move.
async function yahooQuote(item) {
  const url =
    "https://query1.finance.yahoo.com/v8/finance/chart/" +
    encodeURIComponent(item.symbol) +
    "?range=1d&interval=1d";
  const res = await fetchWithTimeout(url, {
    headers: { "User-Agent": BROWSER_UA, Accept: "application/json" },
  });
  if (!res.ok) throw new Error("yahoo " + item.symbol + " " + res.status);
  const data = await res.json();
  const result = data && data.chart && data.chart.result && data.chart.result[0];
  if (!result || !result.meta) throw new Error("yahoo " + item.symbol + " empty");
  const meta = result.meta;
  let prev = meta.previousClose;
  if (!(Number(prev) > 0)) prev = meta.chartPreviousClose;
  if (!(Number(prev) > 0)) {
    // Fall back to the daily closes in the response.
    const closes = ((result.indicators && result.indicators.quote && result.indicators.quote[0] &&
      result.indicators.quote[0].close) || []).filter((c) => Number(c) > 0);
    if (closes.length >= 2) prev = closes[closes.length - 2];
  }
  const q = makeQuote(item.symbol, item.name, meta.regularMarketPrice, prev);
  if (!q) throw new Error("yahoo " + item.symbol + " invalid");
  return q;
}

// Finnhub /quote: c = current price, pc = previous close, d = change, dp = percent change.
async function finnhubQuote(item, apiKey) {
  const url =
    "https://finnhub.io/api/v1/quote?symbol=" +
    encodeURIComponent(item.symbol) +
    "&token=" +
    encodeURIComponent(apiKey);
  const res = await fetchWithTimeout(url, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error("finnhub " + item.symbol + " " + res.status);
  const data = await res.json();
  const q = makeQuote(item.symbol, item.name, data && data.c, data && data.pc);
  if (!q) throw new Error("finnhub " + item.symbol + " invalid");
  return q;
}

function sortByBiggestMove(tickers) {
  return tickers.slice().sort((a, b) => {
    const diff = Math.abs(b.changePercent) - Math.abs(a.changePercent);
    return diff !== 0 ? diff : a.symbol.localeCompare(b.symbol);
  });
}

async function collectQuotes(env) {
  const apiKey = env && typeof env.FINNHUB_API_KEY === "string" ? env.FINNHUB_API_KEY.trim() : "";
  const found = new Map();
  const sources = new Set();

  if (apiKey) {
    const results = await Promise.allSettled(SYMBOLS.map((s) => finnhubQuote(s, apiKey)));
    results.forEach((r, i) => {
      if (r.status === "fulfilled") {
        found.set(SYMBOLS[i].symbol, r.value);
        sources.add("finnhub");
      }
    });
  }

  const missing = SYMBOLS.filter((s) => !found.has(s.symbol));
  if (missing.length) {
    const results = await Promise.allSettled(missing.map((s) => yahooQuote(s)));
    results.forEach((r, i) => {
      if (r.status === "fulfilled") {
        found.set(missing[i].symbol, r.value);
        sources.add("yahoo");
      }
    });
  }

  const tickers = sortByBiggestMove(Array.from(found.values()));
  return {
    updatedAt: new Date().toISOString(),
    source: sources.size ? Array.from(sources).sort().join("+") : "none",
    tickers,
  };
}

function jsonResponse(body, status, cacheSeconds) {
  return new Response(JSON.stringify(body), {
    status: status || 200,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": cacheSeconds ? "public, max-age=" + cacheSeconds : "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}

async function handleTickers(request, env, ctx) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return jsonResponse({ error: "Method not allowed" }, 405, 0);
  }
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const cacheKey = new Request(new URL("/api/ai-tickers", request.url).toString(), { method: "GET" });

  if (cache) {
    const hit = await cache.match(cacheKey);
    if (hit) {
      const res = new Response(hit.body, hit);
      res.headers.set("X-Cache", "HIT");
      return res;
    }
  }

  const payload = await collectQuotes(env);
  if (!payload.tickers.length) {
    // Don't cache failures, so the next visitor retries the upstream sources.
    return jsonResponse(payload, 503, 0);
  }

  const response = jsonResponse(payload, 200, TTL_SECONDS);
  response.headers.set("X-Cache", "MISS");
  if (cache) {
    const toCache = response.clone();
    if (ctx && typeof ctx.waitUntil === "function") ctx.waitUntil(cache.put(cacheKey, toCache));
    else await cache.put(cacheKey, toCache);
  }
  return response;
}

export { SYMBOLS, collectQuotes, sortByBiggestMove, makeQuote };

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api/ai-tickers" || url.pathname === "/api/ai-tickers/") {
      return handleTickers(request, env, ctx);
    }
    return env.ASSETS.fetch(request);
  },
};
