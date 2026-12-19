#!/usr/bin/env python3
"""拉取 GitHub 近期新星仓库 + README 媒体，生成 feed 页用的 data.js。

数据源只有一个：GitHub 官方 search API（token 走 gh auth token，没有也能匿名跑）。
用法：python3 ingest.py
"""

import base64
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import date, timedelta

OUT = "data.js"
ZH = "titles_zh.json"      # 中文一句话标题（人工/AI 维护，采集不冲掉）
CAP = "capability_zh.json"  # 能力卡：{input 真实例子输入, output 真实产出}（同上模式）
IMGDIR = "img"             # 产出图本地缓存：浏览时不再受 GitHub CDN 网速影响
SEEN = "seen.json"         # 喂过的仓库：永不再推（用户已浏览）
NOMEDIA = "nomedia.json"   # 确认无演示媒体的仓库：跳过且不再拉 README
MCACHE = "media_cache.json"  # README 拉取失败时沿用上次的演示媒体
BLOCKED = "blocked.json"   # 屏蔽名单：渗透/越狱等攻击性工具，永不收录
STARLOG = "starlog.json"   # 每日 star 快照：用两天差值算趋势（star 增速）
PER_PAGE = 30        # feed 里放多少个仓库
CANDIDATES = 100     # 候选池大小：按趋势/star 序只挑有演示媒体的，凑满 PER_PAGE 为止
DAYS = 30            # 「新」窗口：最近 N 天创建
MIN_STARS = 100      # 热度门槛：star 超过 100（用户口径）
UA = "newgithub-feed/0.1"


def load_layer(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def load_list(path) -> list:
    return load_layer(path, [])


def cache_image(url: str, full_name: str) -> str:
    """把能力卡的产出图下载到本地 img/ 并压到 1280 宽，返回相对路径；失败返回原 URL。"""
    import hashlib
    os.makedirs(IMGDIR, exist_ok=True)
    base = url.split("?")[0].rstrip("/").split("/")[-1] or "img"
    # URL 指纹入文件名：同一仓库两个 play.gif 也不会互相覆盖
    fp = hashlib.md5(url.encode()).hexdigest()[:8]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", f"{full_name.replace('/', '__')}__{fp}__{base}")[-140:]
    path = os.path.join(IMGDIR, name)
    if not os.path.exists(path):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                with open(path, "wb") as f:
                    f.write(resp.read())
        except Exception:
            return url  # 下载失败不硬撑，页面继续热链原图
    # 大图压到 1280 宽的 jpeg（gif 跳过以免丢动画）；sips 是 macOS 自带
    if os.path.exists(path) and os.path.getsize(path) > 300_000 \
            and not name.lower().endswith(".gif"):
        jpg = os.path.splitext(path)[0] + ".jpg"
        try:
            subprocess.run(["sips", "-Z", "1280", "-s", "format", "jpeg",
                            path, "--out", jpg], check=True, capture_output=True)
            if jpg != path:  # 源文件本身就是 .jpg 时 sips 是原地缩放，别把文件删了
                os.remove(path)
            path = jpg
        except Exception:
            pass
    return path


def get_token() -> str:
    """token 优先级：环境变量 GITHUB_TOKEN > gh auth token > 匿名。"""
    import os
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if tok:
        return tok
    try:
        tok = subprocess.run(["gh", "auth", "token"], capture_output=True,
                             text=True, timeout=10).stdout.strip()
        return tok
    except Exception:
        return ""


def api(url: str, token: str, raw: bool = False):
    """GET 一个 GitHub API 地址，raw=True 时返回文本（README 用）。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
    })
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
        return body if raw else json.loads(body)


# ---- README 媒体提取 ------------------------------------------------------

BAD_URL = re.compile(r"logo|icon|badge|shields\.io|img\.shields|travis|circleci|codecov|coveralls", re.I)
IMG_MD = re.compile(r"!\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)[^)]*\)")
IMG_HTML = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)
VID_HTML = re.compile(r"<video[^>]+src=[\"']([^\"']+)[\"']", re.I)
YT = re.compile(r"(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{11})")
BILI = re.compile(r"bilibili\.com/video/(BV\w+|av\d+)", re.I)
EXT_IMG = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".apng")
EXT_VID = (".mp4", ".mov", ".webm", ".m4v")


def absolutize(url: str, full_name: str, branch: str) -> str:
    """README 里的相对路径 → raw.githubusercontent.com 绝对路径。"""
    url = url.strip().strip("<>").replace("&amp;", "&")
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("http"):
        return url
    path = url.lstrip("./")
    return f"https://raw.githubusercontent.com/{full_name}/{branch}/{path}"


def pick_media_list(readme: str, full_name: str, branch: str, max_items: int = 4):
    """从 README 里挑出一组演示媒体（按演示价值排序，最多 max_items 个）。

    返回 [{"type": "image"|"video", "src": ...}, ...] 或 None。
    策略：跳过徽章/logo/svg；优先 GitHub 托管的 user-attachments 截图和视频，
    这样第二张之后往往是真实效果截图，而不是横幅。
    """
    cands = []  # (type, src, priority)

    for m in VID_HTML.finditer(readme):
        src = absolutize(m.group(1), full_name, branch)
        if BAD_URL.search(src):
            continue
        cands.append(("video", src, 0 if "user-attachments" in src else 1))

    for m in IMG_MD.finditer(readme):
        src = absolutize(m.group(1), full_name, branch)
        low = src.lower()
        if BAD_URL.search(src) or low.endswith(".svg"):
            continue
        if "user-attachments" in src:
            prio = 0
        elif low.endswith(EXT_VID):
            prio = 0
        elif low.endswith(EXT_IMG):
            prio = 1
        else:
            continue  # 裸链接且不是已知媒体后缀，别赌
        cands.append(("video" if low.endswith(EXT_VID) and "user-attachments" not in src else "image", src, prio))

    for m in IMG_HTML.finditer(readme):
        src = absolutize(m.group(1), full_name, branch)
        low = src.lower()
        if BAD_URL.search(src) or low.endswith(".svg") or not low.endswith(EXT_IMG):
            continue
        cands.append(("image", src, 1))

    # 按演示价值排序，去重，截断
    seen, picked = set(), []
    for typ, src, prio in sorted(cands, key=lambda c: c[2]):
        if src in seen:
            continue
        seen.add(src)
        picked.append({"type": typ, "src": src, "_prio": prio})
        if len(picked) >= max_items:
            break
    if picked:
        return picked

    m = YT.search(readme)
    if m:
        return [{"type": "youtube", "src": m.group(1)}]
    m = BILI.search(readme)
    if m:
        return [{"type": "bilibili", "src": m.group(1)}]
    return None


# ---- 主流程 ---------------------------------------------------------------

def fetch_readme(full: str, token: str):
    """拉 README，失败重试一次；都失败返回 None。"""
    for k in range(2):
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{full}/readme",
                headers={"User-Agent": UA, "Authorization": f"Bearer {token}",
                         "Accept": "application/vnd.github.raw+json"})
            body = urllib.request.urlopen(req, timeout=30).read()
            return body.decode("utf-8", "ignore")
        except Exception:
            if k == 0:
                import time
                time.sleep(2)
    return None


def main():
    token = get_token()
    zh_map = load_layer(ZH, {})
    cap_map = load_layer(CAP, {})
    seen = set(load_list(SEEN))
    nomedia = set(load_list(NOMEDIA))
    blocked = set(load_list(BLOCKED))
    starlog = load_layer(STARLOG, {})
    mcache = load_layer(MCACHE, {})
    mode = "token" if token else "匿名（限流 60 次/小时，够跑一次）"
    print(f"认证：{mode} · 中文标题库：{len(zh_map)} 条 · 能力卡库：{len(cap_map)} 条 · "
          f"已喂过 {len(seen)} · 无图黑名单 {len(nomedia)}")

    since = (date.today() - timedelta(days=DAYS)).isoformat()
    today_iso = date.today().isoformat()
    q = f"created:>{since} stars:>{MIN_STARS}"
    url = (f"https://api.github.com/search/repositories?q={urllib.parse.quote(q)}"
           f"&sort=stars&order=desc&per_page={CANDIDATES}")
    items = []
    for page in range(1, 4):  # 池子被吃穿时翻页捞深处的未喂仓库
        res = api(url + f"&page={page}", token)
        page_items = res.get("items", [])
        items.extend(page_items)
        if len(page_items) < 100:
            break

    # 趋势打分：相对上次快照的「日增 star」；有增速的趋势盘排最前，新面孔按绝对 star 排
    for it in items:
        full = it["full_name"]
        stars = it.get("stargazers_count", 0)
        prev = starlog.get(full)
        gain_per_day = 0.0
        if prev and prev.get("date") and prev["date"] < today_iso:
            days = max(1, (date.fromisoformat(today_iso) - date.fromisoformat(prev["date"])).days)
            gain_per_day = max(0, stars - prev.get("stars", 0)) / days
        it["_score"] = gain_per_day
        starlog[full] = {"date": today_iso, "stars": stars}
    items.sort(key=lambda it: (it["_score"], it.get("stargazers_count", 0)), reverse=True)
    trending = sum(1 for it in items if it["_score"] > 0)
    print(f"搜索「{q}」→ 候选 {len(items)} 个，其中 {trending} 个有趋势数据（趋势盘优先）")

    repos = []
    skipped = 0
    skip_seen = 0
    fed = []
    for it in items:
        if len(repos) >= PER_PAGE:
            break
        full = it["full_name"]
        if full in seen:
            skip_seen += 1
            continue
        if full in nomedia:
            continue
        if full in blocked:
            continue
        branch = it.get("default_branch") or "main"
        text = fetch_readme(full, token)
        media_list = pick_media_list(text, full, branch) if text else None
        reused = False
        if not media_list and full in mcache:
            # README 抖动时沿用上次的演示媒体，不让好仓库被网络挤出去
            cached = mcache[full]
            media_list = ([{"type": cached["media"]["type"], "src": cached["media"]["src"]}]
                          if cached.get("media") else []) + \
                         [{"type": g["type"], "src": g["src"]} for g in cached.get("gallery") or []]
            reused = True
        if not media_list:
            nomedia.add(full)
            skipped += 1
            print(f"  – {full} ⭐{it['stargazers_count']} 无演示媒体，跳过")
            continue
        media = {k: v for k, v in media_list[0].items() if k != "_prio"}
        gallery = [{k: v for k, v in m.items() if k != "_prio"}
                   for m in media_list if m["type"] == "image"]
        mcache[full] = {"media": media, "gallery": gallery}
        fed.append(full)

        lic = (it.get("license") or {}).get("spdx_id")
        zh = zh_map.get(full, "")
        cap = cap_map.get(full)
        if cap:
            # 能力例子支持多组（{examples: [...]}），也兼容旧的单例子结构
            exs = cap.get("examples") or ([cap] if cap.get("img") else [])
            for ex in exs:
                if ex.get("img", "").startswith("http"):
                    ex["img"] = cache_image(ex["img"], full)  # 本地缓存后指向 img/ 相对路径
        repos.append({
            "name": it["name"],
            "full_name": full,
            "url": it["html_url"],
            "desc": (it.get("description") or "").strip(),
            "stars": it["stargazers_count"],
            "lang": it.get("language") or "",
            "license": lic if lic and lic != "NOASSERTION" else "",
            "topics": (it.get("topics") or [])[:4],
            "pushed_at": (it.get("pushed_at") or "")[:10],
            "created_at": (it.get("created_at") or "")[:10],
            "media": media,
            "gallery": gallery,       # 效果实例图组（仅图片，供卡片内翻页）
            "title_zh": zh,           # 空则页面回退显示英文 desc
            "cap": cap,               # {input, output} 例子，缺则页面不显示能力块
        })
        print(f"  ✓ {full} ⭐{it['stargazers_count']} zh={'有' if zh else '缺'} 能力卡={'有' if cap else '缺'} 图x{len(gallery)}")

    # 状态落盘：喂过的不再推、确认无图的不再查、媒体缓存供网络抖动时兜底、
    # star 快照保留 10 天（算趋势用）
    seen.update(fed)
    json.dump(sorted(seen), open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(sorted(nomedia), open(NOMEDIA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(mcache, open(MCACHE, "w", encoding="utf-8"), ensure_ascii=False)
    cutoff = (date.today() - timedelta(days=10)).isoformat()
    starlog = {k: v for k, v in starlog.items() if v.get("date", "") >= cutoff}
    json.dump(starlog, open(STARLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n入 feed {len(repos)} 个，无图跳过 {skipped} 个，已看跳过 {skip_seen} 个，已喂过总数 {len(seen)}")
    missing = sum(1 for r in repos if not r["title_zh"])
    if missing:
        print(f"\n提示：{missing} 个仓库还没有中文标题，往 {ZH} 里补（full_name → 中文一句话）。")
    missing_c = sum(1 for r in repos if not r["cap"])
    if missing_c:
        print(f"提示：{missing_c} 个仓库还没有能力例子，往 {CAP} 里补（env + examples）。")

    data = {"generated_at": date.today().isoformat(), "query": q, "repos": repos}
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(f"window.DATA = {payload};\n")
    print(f"\n完成：{len(repos)} 个仓库写入 {OUT}，双击 feed.html 开刷。")


if __name__ == "__main__":
    sys.exit(main())
