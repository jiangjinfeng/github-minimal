#!/usr/bin/env python3
"""digest.py —— 每日精选「中心化分发」发布器。

从 data.js 取当日项目，生成三样公开产物（全部落在 docs/digest/）：
  index.html          今日精选页（覆盖写，lab-skin 浅色风格，GitHub Pages 托管）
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
    return f'''<article class="card">
  <div class="row1">
    <a class="repo" href="{esc(it["url"])}">{esc(it["full_name"])}</a>
    <span class="pill cat">{esc(it["cat"])}</span>
    <span class="pill star">★ {it["stars"]:,}</span>
  </div>
  <h2>{esc(it["title"])}</h2>
  {imgblk}
  {outblk}
  <div class="meta">环境：{esc(it.get("env") or "—")} · <a href="{esc(it["url"])}">打开仓库 ↗</a></div>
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
  :root {{ --bg:#fff; --warm:#faf8f4; --warm2:#f2eee6; --line:#eae4d9; --line2:#ece7dd;
    --ink:#172554; --ink2:#475569; --muted:#64748b; --cobalt:#1d4ed8; --soft:#eff6ff;
    --ease:cubic-bezier(.34,1.4,.64,1); }}
  * {{ box-sizing:border-box; margin:0; padding:0 }}
  body {{ background:var(--bg); color:var(--ink);
    font:15px/1.7 "Yuanti SC","STYuanti","YouYuan","PingFang SC","HarmonyOS Sans SC","Microsoft YaHei",system-ui,sans-serif;
    font-variant-numeric: tabular-nums; -webkit-font-smoothing:antialiased }}
  .wrap {{ max-width:760px; margin:0 auto; padding:34px 22px 60px }}
  header {{ border-bottom:1px solid var(--line); padding-bottom:18px; margin-bottom:26px }}
  h1 {{ font-size:24px; font-weight:800; letter-spacing:.3px }}
  h1 span {{ color:var(--cobalt) }}
  .sub {{ color:var(--muted); font-size:13.5px; margin-top:6px }}
  .date {{ font-size:12.5px; color:var(--muted); margin-top:14px; font-variant-numeric:tabular-nums }}
  .card {{ background:var(--warm); border:1px solid var(--line); border-radius:14px;
    padding:16px 18px; margin-bottom:18px }}
  .row1 {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap }}
  .repo {{ font-family:ui-monospace,Menlo,monospace; font-size:12.5px; color:var(--ink2);
    text-decoration:none }}
  .repo:hover {{ color:var(--cobalt) }}
  .pill {{ font-size:11.5px; font-weight:700; padding:2px 10px; border-radius:999px }}
  .cat {{ background:var(--soft); color:var(--cobalt) }}
  .star {{ background:#fff; border:1px solid var(--line); color:var(--ink) }}
  h2 {{ font-size:17.5px; font-weight:800; line-height:1.5; margin:8px 0 0 }}
  .io {{ margin-top:10px; font-size:14px; line-height:1.7; color:var(--ink2) }}
  .io .lab {{ font-weight:800; color:var(--cobalt); margin-right:8px; font-size:12.5px }}
  .shot {{ margin:12px 0 2px; border-radius:10px; overflow:hidden;
    border:1px solid var(--line); background:#fff }}
  .shot img {{ display:block; width:100% }}
  footer {{ margin-top:30px; padding-top:16px; border-top:1px solid var(--line);
    font-size:12px; color:var(--muted) }}
  footer a {{ color:var(--cobalt); text-decoration:none }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>GitHub 极简版 <span>· 每日精选</span></h1>
    <div class="sub">不看代码细节，只看能力：{len(items)} 个热门好用的新项目——它解决什么问题、真实效果如何，10 秒判断要不要用。</div>
    <div class="date">{today} · 由 AI Agent 自动整理 · <a href="{SITE}feed.xml">RSS 订阅</a></div>
  </header>
{cards}
  <footer>
    每天一批，看过的不再推 · 生成管线与口径开源在
    <a href="{REPO_URL}">GitHub @jiangjinfeng/github-minimal</a>
    · 江老师的实验室 · 不讲原理，只教做事
  </footer>
</div>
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
