#!/usr/bin/env python3
"""digest.py —— 每日精选「中心化分发」发布器。

从 data.js 取当日项目，生成三样公开产物（全部落在 docs/digest/）：
  index.html          今日精选页（覆盖写，lab-skin v2.2 水彩天青晴光，GitHub Pages 托管）
  YYYY-MM-DD.html     按日存档（内容同 index）
  feed.xml            RSS 2.0 订阅源
  social.md           视频号/公众号/X 文案草稿（对接已有内容管线）

图片：优先用 media_cache.json 里的原始 http URL（公开可访问）；
本机缓存路径 img/... 不会出现在公开页里。
"""

import html
import json
import os
import re
from datetime import date, datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(BASE, "docs", "digest")
SITE = "https://jiangjinfeng.github.io/github-minimal/digest/"
REPO_URL = "https://github.com/jiangjinfeng/github-minimal"
CATS = {
    "app": "软件工具", "agent": "AI Agent", "model": "AI 模型",
    "os": "操作系统", "game": "游戏", "learn": "学习", "sec": "安全",
}
# 与 feed.html 同款线性图标（全站零 Emoji）
STAR = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l2.9 6.3 6.9.8-5.1 4.7 1.4 6.8L12 17.2 5.9 20.6l1.4-6.8L2.2 9.1l6.9-.8z"/></svg>'
ARROW = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg>'


def load(path, default):
    try:
        with open(os.path.join(BASE, path), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def esc(s):
    return html.escape(s or "", quote=True)


def raw_img(full_name, ex, mcache):
    """公开页图片：优先 media_cache 里的原始 http URL（图片上方说明已验证过配对）。"""
    img = ex.get("img") or ""
    if img.startswith("http"):
        return img
    mc = (mcache.get(full_name) or {})
    if ex is mc.get("_last_ex_ref"):  # 占位，不使用
        return ""
    return ""  # 本地缓存路径不公开，公开页该例走纯文字


def collect():
    data = json.loads(re.sub(r"^window\.DATA = |;\s*$", "",
                             open(os.path.join(BASE, "data.js"), encoding="utf-8").read()))
    items = []
    for r in data["repos"]:
        cap = r.get("cap") or {}
        exs = cap.get("examples") or []
        # 公开页演示图：用仓库的原始 http 演示图（README 官方截图/动图）；
        # 例子文本（输入→产出）保留，图仅作项目演示，不冒充该输入的专属产出
        gurls = [g["src"] for g in (r.get("gallery") or [])
                 if str(g.get("src", "")).startswith("http")]
        first_img = gurls[0] if gurls else ""
        items.append({
            "full_name": r["full_name"],
            "url": r["url"],
            "title": r.get("title_zh") or r.get("desc") or r["name"],
            "stars": r["stars"],
            "cat": CATS.get((cap or {}).get("cat"), ""),
            "env": (cap or {}).get("env", ""),
            "ex": exs[0] if exs else None,
            "img": first_img,
        })
    return items


def card_html(it):
    ex = it["ex"] or {}
    img = f'<img src="{esc(it["img"])}" alt="{esc(it["title"])} 项目演示" loading="lazy">' if it["img"] else ""
    imgblk = f'<div class="shot">{img}</div>' if img else ""
    outblk = f'<div class="io"><span class="lab">产出</span>{esc(ex["output"])}</div>' if ex.get("output") else ""
    owner, _, name = it["full_name"].partition("/")
    cat = f'<span class="pill cat">{esc(it["cat"])}</span>' if it["cat"] else ""
    # 名称行顺序与 feed 一致：仓库名 → 金色 star 徽章 → 功能分类
    return f'''<article class="card" data-slug="{esc(it["full_name"])}">
  <div class="row1">
    <a class="repo" href="{esc(it["url"])}">{esc(owner)}/<b>{esc(name)}</b></a>
    <span class="starbadge">{STAR}{it["stars"]:,}</span>
    {cat}
  </div>
  <h2>{esc(it["title"])}</h2>
  {imgblk}
  {outblk}
  <div class="meta">环境：{esc(it.get("env") or "—")} · <a href="{esc(it["url"])}">打开仓库{ARROW}</a></div>
</article>'''


def page_html(today, items):
    cards = "\n".join(card_html(it) for it in items)
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GitHub 极简版 · 每日精选 {today}</title>
<style>
  /* 江老师的实验室皮肤 v2.2（水彩天青晴光）· 规范见 ~/.agents/skills/lab-skin */
  :root {{ --bg:#fff; --surface:#fff; --surface2:#e8f1ff; --surface2-hover:#dbeafe;
    --card-shadow:0 3px 14px rgba(37,99,235,.055);
    --line-strong:rgba(23,37,84,.15); --line:rgba(23,37,84,.13); --line-card:rgba(37,99,235,.12); --line-soft:rgba(23,37,84,.07);
    --ink:#172554; --ink2:#475569; --muted:#64748b; --cobalt:#1d4ed8; --cobalt-soft:#eff6ff; --amber:#f59e0b;
    --ease:cubic-bezier(.34,1.4,.64,1);
    --fs-title:24px; --fs-head:16px; --fs-body:14px; --fs-meta:12px; --r-lg:14px; --r-md:10px; --r-pill:999px; }}
  * {{ box-sizing:border-box; margin:0; padding:0 }}
  body {{ background:var(--bg); color:var(--ink);
    font:var(--fs-body)/1.7 "Yuanti SC","STYuanti","YouYuan","PingFang SC","HarmonyOS Sans SC","Microsoft YaHei",system-ui,sans-serif;
    font-variant-numeric:tabular-nums; -webkit-font-smoothing:antialiased }}
  /* 右上角极轻水彩天青光晕 */
  body::before {{ content:""; position:fixed; top:-300px; right:-260px; z-index:-1;
    width:820px; height:820px; border-radius:50%; pointer-events:none;
    background: radial-gradient(closest-side, rgba(59,130,246,.085), rgba(59,130,246,0)); }}
  .wrap {{ max-width:760px; margin:0 auto; padding:32px 22px 60px }}
  /* 统一左对齐两栏页头：左标题+副标题+日期，右操作钮（窄屏折单行、按钮不拉宽） */
  header {{ display:grid; grid-template-columns:minmax(0,1fr) auto; gap:16px; align-items:start;
    border-bottom:1.5px solid var(--line-strong); padding-bottom:18px; margin-bottom:26px }}
  h1 {{ font-size:var(--fs-title); font-weight:800; line-height:1.22; letter-spacing:.3px }}
  h1 span {{ color:var(--cobalt) }}
  .sub {{ color:var(--ink2); font-size:var(--fs-body); font-weight:600; line-height:1.6; margin-top:8px }}
  .date {{ font-size:var(--fs-meta); font-weight:600; color:var(--muted); margin-top:6px }}
  .btn {{ display:inline-flex; align-items:center; gap:6px; height:40px; padding:0 16px; border-radius:var(--r-md);
    background:var(--surface2); color:var(--ink); font-size:var(--fs-body); font-weight:800;
    text-decoration:none; white-space:nowrap; justify-self:start }}
  .btn:hover {{ background:var(--surface2-hover) }}
  .ico {{ fill:none; stroke:currentColor; stroke-width:1.75; stroke-linecap:round; stroke-linejoin:round }}
  .btn .ico {{ width:15px; height:15px }}
  /* 100% 纯白浮卡 + 轻盈蓝调空气投影 */
  .card {{ background:var(--surface); border:1px solid var(--line-card); border-radius:var(--r-lg);
    box-shadow:var(--card-shadow); padding:18px 20px 14px; margin-bottom:22px }}
  .row1 {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap }}
  .repo {{ font-family:ui-monospace,"SF Mono",Menlo,monospace; font-size:var(--fs-body); color:var(--ink2); text-decoration:none }}
  .repo b {{ color:var(--ink); font-weight:600 }}
  .repo:hover {{ color:var(--cobalt) }}
  .starbadge {{ display:inline-flex; align-items:center; gap:5px; padding:3px 12px; border-radius:var(--r-pill);
    background:rgba(245,158,11,.1); border:1px solid rgba(245,158,11,.3);
    color:var(--ink); font-size:var(--fs-head); font-weight:800 }}
  .starbadge svg {{ color:var(--amber) }}
  .pill {{ font-size:var(--fs-meta); font-weight:700; padding:2px 10px; border-radius:var(--r-pill) }}
  .cat {{ background:var(--cobalt-soft); border:1px solid #bfdbfe; color:var(--cobalt) }}
  h2 {{ font-size:var(--fs-head); font-weight:800; line-height:1.5; margin:8px 0 0 }}
  .shot {{ margin:14px 0 2px; border-radius:var(--r-md); overflow:hidden; border:1px solid var(--line-card); background:var(--surface2) }}
  .shot img {{ display:block; width:100% }}
  .io {{ margin-top:12px; font-size:var(--fs-body); line-height:1.7; color:var(--ink2); font-weight:600 }}
  .io .lab {{ font-weight:800; color:var(--cobalt); margin-right:8px; font-size:var(--fs-meta) }}
  .meta {{ margin-top:12px; padding-top:10px; border-top:1px solid var(--line-soft);
    display:flex; align-items:center; gap:6px; flex-wrap:wrap;
    font-size:var(--fs-meta); font-weight:600; color:var(--muted) }}
  .meta a {{ display:inline-flex; align-items:center; gap:5px; color:var(--cobalt); font-weight:700; text-decoration:none }}
  .meta a:hover {{ text-decoration:underline }}
  .meta .ico {{ width:13px; height:13px }}
  /* 5A 极简轻页脚 */
  footer {{ margin-top:30px; padding-top:16px; border-top:1px solid var(--line); text-align:center;
    font-size:var(--fs-meta); font-weight:600; color:var(--muted); line-height:1.8 }}
  footer .brand {{ color:var(--ink2) }}
  footer a {{ color:var(--cobalt); font-weight:700; text-decoration:none }}
  footer a:hover {{ text-decoration:underline }}
  @media (max-width:640px) {{
    header {{ grid-template-columns:minmax(0,1fr) }}
    .wrap {{ padding:22px 14px 48px }}
    .card {{ padding:16px 14px 12px }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>GitHub 极简版 <span>· 每日精选</span></h1>
      <div class="sub">不看代码细节，只看能力：{len(items)} 个热门好用的新项目——它解决什么问题、真实效果如何，10 秒判断要不要用。</div>
      <div class="date">{today} · 由 AI Agent 自动整理</div>
    </div>
    <a class="btn" href="{SITE}feed.xml">RSS 订阅{ARROW}</a>
  </header>
{cards}
  <footer>
    <div class="brand">江老师的实验室 · 不讲原理，只教做事 · GitHub <a href="https://github.com/jiangjinfeng" target="_blank" rel="noopener">@jiangjinfeng</a></div>
    <div>每天一批，看过的不再推 · 生成管线与口径开源在 <a href="{REPO_URL}">GitHub @jiangjinfeng/github-minimal</a></div>
  </footer>
</div>
<script>
(() => {{
  const uid = localStorage.ghminUid || (localStorage.ghminUid = crypto.randomUUID());
  const sid = sessionStorage.ghminSid || (sessionStorage.ghminSid = crypto.randomUUID());
  const send = o => {{ try {{ navigator.sendBeacon("/collect", new Blob([JSON.stringify({{ v: uid, s: sid, p: location.pathname, ...o }})], {{ type: "application/json" }})); }} catch {{}} }};
  send({{ t: "pv" }});
  const seen = new Set(JSON.parse(sessionStorage.ghminImp || "[]"));
  const io = new IntersectionObserver(es => es.forEach(en => {{
    if (!en.isIntersecting) return;
    const s = en.target.dataset.slug; io.unobserve(en.target);
    if (s && !seen.has(s)) {{ seen.add(s); sessionStorage.ghminImp = JSON.stringify([...seen]); send({{ t: "imp", card: s }}); }}
  }}), {{ threshold: 0.5 }});
  document.querySelectorAll(".card[data-slug]").forEach(c => io.observe(c));
}})();
</script>
</body>
</html>'''


def rss_xml(today, items, dt):
    items_xml = []
    for it in items:
        ex = it["ex"] or {}
        desc_parts = []
        if ex.get("input"):
            desc_parts.append(f"输入：{ex['input']}")
        if ex.get("output"):
            desc_parts.append(f"产出：{ex['output']}")
        if it.get("env"):
            desc_parts.append(f"环境：{it['env']}")
        desc = " ｜ ".join(html.escape(p) for p in desc_parts)
        items_xml.append(f"""<item>
<title>{html.escape(it['title'])}</title>
<link>{html.escape(it['url'])}</link>
<guid isPermaLink="false">{html.escape(it['full_name'])}-{today}</guid>
<description>{desc}</description>
<pubDate>{dt}</pubDate>
<category>{html.escape(it['cat'])}</category>
</item>""")
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>GitHub 极简版 · 每日精选</title>
<link>{SITE}</link>
<description>热门好用的 GitHub 新项目：解决什么问题、真实效果如何，10 秒判断要不要用。</description>
<language>zh-CN</language>
<lastBuildDate>{dt}</lastBuildDate>
{chr(10).join(items_xml)}
</channel>
</rss>'''


def social_md(today, items):
    top = items[:5]
    lines = [f"# 每日精选文案草稿（{today}）", "",
             "## 视频号/公众号短文案", "",
             "今天又筛出一批热门好用的 GitHub 新项目，每张卡 10 秒看懂：", ""]
    for i, it in enumerate(top, 1):
        ex = it["ex"] or {}
        give = ex.get("input", "")
        take = ex.get("output", "")
        if give or take:
            lines.append(f"{i}. **{it['full_name']}**｜给它：{give or '—'} → 得到：{take or '—'}")
    lines += ["", "完整精选页：", "", "## X（英文向）", "",
              "Sorted today's freshest GitHub projects — each card answers: what does it solve, what does it actually produce, hand it to your agent. 15 picks, zero fluff."]
    return "\n".join(lines) + "\n"


def main():
    today = date.today().isoformat()
    dt = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
    items = collect()
    if not items:
        print("data.js 为空或缺失，先跑 ingest.py")
        return 1
    os.makedirs(OUTDIR, exist_ok=True)

    page = page_html(today, items)
    for name in ("index.html", f"{today}.html"):
        with open(os.path.join(OUTDIR, name), "w", encoding="utf-8") as f:
            f.write(page)
    with open(os.path.join(OUTDIR, "feed.xml"), "w", encoding="utf-8") as f:
        f.write(rss_xml(today, items, dt))
    with open(os.path.join(OUTDIR, "social.md"), "w", encoding="utf-8") as f:
        f.write(social_md(today, items))

    print(f"digest 生成完成：{len(items)} 个项目 → {OUTDIR}/（index.html · {today}.html · feed.xml · social.md）")
    print(f"公开地址（开 Pages 后）：{SITE}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
