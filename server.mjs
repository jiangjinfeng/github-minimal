// GitHub 极简版 · 静态站 + 自有访问统计（零依赖，同站部署）
// 静态文件从 public/ 提供；POST /collect 收事件；GET /api/summary 聚合；GET /api/export.ndjson 导出。
import { createServer } from "node:http";
import { createReadStream, statSync } from "node:fs";
import { appendFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import { extname, join, normalize, resolve, sep } from "node:path";
import crypto from "node:crypto";

const root = resolve(process.argv[2] ?? "public");
const port = Number(process.env.PORT ?? 3000);
const dataDir = process.env.DATA_DIR || join(process.cwd(), "data");
mkdirSync(dataDir, { recursive: true });
const eventsPath = join(dataDir, "events.ndjson");

const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
  ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml",
  ".ico": "image/x-icon", ".xml": "application/xml; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
};

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

// ---- 静态文件 ----
async function fileAt(path) {
  try {
    const info = statSync(path);
    return info.isFile() ? { path, size: info.size } : undefined;
  } catch { return undefined; }
}
async function resolveFile(urlPath) {
  const rel = normalize(decodeURIComponent(urlPath)).replace(/^([/\\])+/, "");
  const base = join(root, rel);
  if (base !== root && !base.startsWith(root + sep)) return undefined;
  return (await fileAt(base)) ?? (await fileAt(`${base}.html`)) ?? (await fileAt(join(base, "index.html")));
}
function sendFile(req, res, file) {
  const type = MIME[extname(file.path).toLowerCase()] ?? "application/octet-stream";
  res.writeHead(200, { "Content-Type": type, "Content-Length": file.size, "Cache-Control": "no-cache" });
  if (req.method === "HEAD") return res.end();
  createReadStream(file.path).pipe(res);
}

// ---- 事件收集 ----
const ipid = req => crypto.createHash("sha256")
  .update(`${req.socket.remoteAddress}|${req.headers["user-agent"] ?? ""}|${new Date().toISOString().slice(0, 10)}`)
  .digest("hex").slice(0, 16);
const VALID_TYPES = new Set(["pv", "imp", "copy", "repo", "lb", "cat", "dur"]);

function collect(req, res, body) {
  if (body.length > 16_384) { res.writeHead(413).end(); return; }
  let ev;
  try { ev = JSON.parse(body.toString("utf-8")); } catch { res.writeHead(400).end(); return; }
  if (!ev || typeof ev !== "object" || !VALID_TYPES.has(ev.t)) { res.writeHead(400).end(); return; }
  const line = JSON.stringify({
    ts: new Date().toISOString(), t: ev.t, v: ev.v || "", s: ev.s || "",
    ip: ipid(req), p: ev.p || "", card: (ev.card || "").slice(0, 120),
    cat: (ev.cat || "").slice(0, 20), d: Number(ev.d) || 0,
  });
  try { appendFileSync(eventsPath, line + "\n"); } catch {}
  res.writeHead(204, CORS).end();
}

// ---- 聚合 ----
function summary(days) {
  let lines = [];
  if (existsSync(eventsPath)) {
    lines = readFileSync(eventsPath, "utf-8").split("\n").filter(Boolean);
  }
  const cutoff = Date.now() - days * 864e5;
  const evs = [];
  for (const l of lines) {
    try { const e = JSON.parse(l); if (Date.parse(e.ts) >= cutoff) evs.push(e); } catch {}
  }
  const byT = t => evs.filter(e => e.t === t);
  const distinct = arr => new Set(arr).size;
  const durs = byT("dur").map(e => e.d).filter(d => d > 0);
  const dailyMap = {};
  for (const e of evs) {
    if (e.t !== "pv") continue;
    const d = e.ts.slice(0, 10);
    dailyMap[d] ??= { date: d, pv: 0, uv: new Set() };
    dailyMap[d].pv++; dailyMap[d].uv.add(e.v);
  }
  const cardMap = {};
  for (const e of evs) {
    if (!e.card) continue;
    cardMap[e.card] ??= { card: e.card, imp: 0, copy: 0, repo: 0, lb: 0 };
    if (e.t === "imp") cardMap[e.card].imp++;
    if (e.t === "copy") cardMap[e.card].copy++;
    if (e.t === "repo") cardMap[e.card].repo++;
    if (e.t === "lb") cardMap[e.card].lb++;
  }
  // 标题对照（来自部署内的内容层）
  let titleMap = {}, titleZh = {};
  try {
    const capsAll = JSON.parse(readFileSync(join(root, "capability_zh.json"), "utf-8"));
    for (const [k, v] of Object.entries(capsAll)) {
      titleMap[k] = v;
      titleZh[k] = v.title || "";
    }
  } catch {}
  const titleZhRepo = readFileSync(join(root, "titles_zh.json"), "utf-8");
  try { Object.assign(titleZh, JSON.parse(titleZhRepo)); } catch {}
  const cards = Object.values(cardMap).sort((a, b) => b.imp - a.imp)
    .map(c => ({ ...c, title: titleZh[c.card] || c.card }));
  return {
    days, generatedAt: new Date().toISOString(),
    pv: byT("pv").length,
    uv: distinct(byT("pv").map(e => e.v)),
    sessions: distinct(byT("pv").map(e => e.s)),
    ips: distinct(evs.map(e => e.ip)),
    impressions: byT("imp").length,
    copies: byT("copy").length,
    repoClicks: byT("repo").length,
    lightboxes: byT("lb").length,
    avgDuration: durs.length ? Math.round(durs.reduce((a, b) => a + b, 0) / durs.length) : 0,
    daily: Object.values(dailyMap).map(d => ({ ...d, uv: d.uv.size })).sort((a, b) => a.date.localeCompare(b.date)),
    cards,
  };
}

// ---- 服务器 ----
createServer(async (req, res) => {
  const urlPath = (req.url ?? "/").split("?")[0];

  if (req.method === "OPTIONS") {
    res.writeHead(204, CORS).end(); return;
  }
  if (urlPath === "/collect" && req.method === "POST") {
    let body = "";
    req.on("data", c => { body += c; if (body.length > 16_384) req.destroy(); });
    req.on("end", () => collect(req, res, body));
    return;
  }
  if (urlPath === "/api/summary" && req.method === "GET") {
    const days = Math.min(90, Math.max(1, Number(new URL(req.url, "http://x").searchParams.get("days")) || 30));
    res.writeHead(200, { "Content-Type": "application/json; charset=utf-8", ...CORS });
    res.end(JSON.stringify(summary(days)));
    return;
  }
  if (urlPath === "/api/export.ndjson" && req.method === "GET") {
    if (!existsSync(eventsPath)) { res.writeHead(200, { ...CORS, "Content-Type": "text/plain" }).end(""); return; }
    res.writeHead(200, {
      "Content-Type": "application/x-ndjson; charset=utf-8",
      "Content-Disposition": "attachment; filename=events.ndjson", ...CORS,
    });
    createReadStream(eventsPath).pipe(res);
    return;
  }

  const file = await resolveFile(urlPath);
  if (file) return sendFile(req, res, file);
  res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" }).end("Not Found");
}).listen(port, "0.0.0.0", () => {
  console.log(`github-minimal: serving ${root} on 0.0.0.0:${port}`);
});
