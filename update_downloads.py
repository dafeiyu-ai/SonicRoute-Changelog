#!/usr/bin/env python3
"""每两天拉一次 SonicRoute 各版本下载量，更新 README 数字与 Top 10 SVG 表。

只用标准库。数据来源：GitHub API 公开 releases（kunkunkunQoQ/SonicRoute）。
上一快照存在 downloads.json，涨幅与之对比；没有则涨幅显示 —。
用法：python3 update_downloads.py（在仓库根目录运行）
"""
import json
import os
import re
import urllib.request
from datetime import datetime, timezone, timedelta

REPO = "kunkunkunQoQ/SonicRoute"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
ROOT = os.path.dirname(os.path.abspath(__file__))
README = os.path.join(ROOT, "README.md")
SVG = os.path.join(ROOT, "downloads-top10.svg")
SNAP = os.path.join(ROOT, "downloads.json")
CST = timezone(timedelta(hours=8))


def fetch_releases():
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def render_svg(top10, total, prev):
    W, ROW, HEAD, PAD = 780, 36, 38, 16
    H = PAD * 2 + HEAD + ROW * 10
    mx = top10[0][1]
    cols = [("排名", 16), ("版本", 72), ("发布日期", 166), ("下载量", 274),
            ("占比", 364), ("涨幅", 436), ("下载量分布", 508)]
    rank_c = {1: "#F5B301", 2: "#9AA5B1", 3: "#CD7F32"}
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Helvetica, Arial, Noto Sans CJK SC, sans-serif">']
    s.append('<defs><linearGradient id="bar" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#2563EB"/><stop offset="1" stop-color="#60A5FA"/></linearGradient></defs>')
    s.append(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="10" fill="#ffffff" stroke="#e5e7eb"/>')
    y = PAD
    s.append(f'<rect x="1" y="{y}" width="{W-2}" height="{HEAD}" fill="#f8fafc"/>')
    s.append(f'<line x1="1" y1="{y+HEAD}" x2="{W-1}" y2="{y+HEAD}" stroke="#e5e7eb"/>')
    for name, x in cols:
        s.append(f'<text x="{x}" y="{y+24}" font-size="13" font-weight="600" fill="#64748b">{name}</text>')
    for i, (tag, dl, date) in enumerate(top10):
        ry = y + HEAD + i * ROW
        if tag == "v2.00":
            s.append(f'<rect x="1" y="{ry}" width="{W-2}" height="{ROW}" fill="#eff6ff"/>')
        elif i % 2 == 1:
            s.append(f'<rect x="1" y="{ry}" width="{W-2}" height="{ROW}" fill="#f8fafc"/>')
        if i < 9:
            s.append(f'<line x1="16" y1="{ry+ROW}" x2="{W-16}" y2="{ry+ROW}" stroke="#f1f5f9"/>')
        rank = i + 1
        cy = ry + ROW // 2
        if rank in rank_c:
            s.append(f'<circle cx="34" cy="{cy}" r="11" fill="{rank_c[rank]}"/>')
            s.append(f'<text x="34" y="{cy+4}" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{rank}</text>')
        else:
            s.append(f'<text x="34" y="{cy+4}" font-size="13" fill="#475569" text-anchor="middle">{rank}</text>')
        s.append(f'<text x="72" y="{cy+5}" font-size="13" font-weight="700" fill="#1e293b">{tag}</text>')
        s.append(f'<text x="166" y="{cy+5}" font-size="13" fill="#475569">{date}</text>')
        s.append(f'<text x="348" y="{cy+5}" font-size="13" font-weight="600" fill="#1e293b" text-anchor="end">{dl}</text>')
        s.append(f'<text x="420" y="{cy+5}" font-size="13" fill="#475569" text-anchor="end">{dl/total*100:.1f}%</text>')
        d = dl - prev.get(tag, dl) if prev else 0
        if prev and d > 0:
            s.append(f'<polygon points="470,{cy+1} 475,{cy-6} 480,{cy+1}" fill="#16a34a"/>')
            s.append(f'<text x="492" y="{cy+5}" font-size="13" font-weight="600" fill="#16a34a" text-anchor="end">+{d}</text>')
        else:
            s.append(f'<text x="492" y="{cy+5}" font-size="13" fill="#94a3b8" text-anchor="end">—</text>')
        bw = max(int(dl / mx * 240), 16)
        s.append(f'<rect x="508" y="{ry+10}" width="240" height="16" rx="8" fill="#eef2f7"/>')
        s.append(f'<rect x="508" y="{ry+10}" width="{bw}" height="16" rx="8" fill="url(#bar)"/>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


def replace_once(s, pattern, repl, what):
    s2, n = re.subn(pattern, repl, s, count=1)
    if n != 1:
        print(f"WARN: {what} 未匹配到，跳过")
    return s2


def main():
    rels = fetch_releases()
    data = {}
    for r in rels:
        data[r["tag_name"]] = {
            "downloads": sum(a.get("download_count", 0) for a in r.get("assets", [])),
            "date": r["published_at"][:10],
        }
    total = sum(v["downloads"] for v in data.values())
    top10 = sorted(((t, v["downloads"], v["date"]) for t, v in data.items()),
                   key=lambda x: -x[1])[:10]
    top3 = sum(d for _, d, _ in top10[:3])
    top10sum = sum(d for _, d, _ in top10)
    now = datetime.now(CST).strftime("%Y-%m-%d %H:%M")

    prev, prev_time = {}, None
    if os.path.exists(SNAP):
        snap = json.load(open(SNAP))
        prev = {t: v["downloads"] for t, v in snap.get("versions", {}).items()}
        prev_time = snap.get("snapshot_time")

    if prev and prev == {t: v["downloads"] for t, v in data.items()}:
        print("no changes since last snapshot; nothing to update")
        return

    os.makedirs(os.path.dirname(SVG), exist_ok=True)
    open(SVG, "w").write(render_svg(top10, total, prev))

    s = open(README).read()
    latest = max(data.items(), key=lambda kv: kv[1]["date"])[0]
    s = replace_once(s, r"%E6%80%BB%E4%B8%8B%E8%BD%BD%E9%87%8F-\d+%20%E6%AC%A1",
                     f"%E6%80%BB%E4%B8%8B%E8%BD%BD%E9%87%8F-{total}%20%E6%AC%A1", "徽章总下载量")
    s = replace_once(s, r"%E6%94%B6%E5%BD%95%E7%89%88%E6%9C%AC-\d+%20%E4%B8%AA",
                     f"%E6%94%B6%E5%BD%95%E7%89%88%E6%9C%AC-{len(data)}%20%E4%B8%AA", "徽章收录版本")
    s = replace_once(s, r"(%E6%9C%80%E6%96%B0%E7%89%88%E6%9C%AC-).+?(-[0-9A-Fa-f]{6})",
                     f"\\g<1>{latest.replace('-', '--')}\\g<2>", "徽章最新版本")
    s = replace_once(s, r"\*\*总下载量：\d+ 次\*\*（\d+ 个版本合计）",
                     f"**总下载量：{total} 次**（{len(data)} 个版本合计）", "总下载量行")
    s = replace_once(s, r"统计时间 \d{4}-\d{2}-\d{2} \d{2}:\d{2}", f"统计时间 {now}", "统计时间")
    s = replace_once(s, r"前三名合计 \*\*\d+ 次\*\*，占总下载量的 \*\*[\d.]+%\*\*；前十名合计 \*\*\d+ 次\*\*，占总下载量的 \*\*[\d.]+%\*\*。",
                     f"前三名合计 **{top3} 次**，占总下载量的 **{top3/total*100:.1f}%**；前十名合计 **{top10sum} 次**，占总下载量的 **{top10sum/total*100:.1f}%**。", "合计行")
    if prev_time:
        s = replace_once(s, r"涨幅为与上一快照（[^）]+）相比的变化。",
                         f"涨幅为与上一快照（{prev_time}）相比的变化。", "涨幅脚注")
    changed_chapters = []
    for tag, v in data.items():
        pat = re.compile(r"(## " + re.escape(tag) + r"(?![\w-]).*?下载量：\*\*)\d+(\s*次\*\*)", re.S)
        s2, n = pat.subn(lambda m: m.group(1) + str(v["downloads"]) + m.group(2), s, count=1)
        if n == 1:
            changed_chapters.append(tag)
        s = s2
    open(README, "w").write(s)

    json.dump({"snapshot_time": now, "versions": data}, open(SNAP, "w"),
              ensure_ascii=False, indent=2)
    print(f"total={total} versions={len(data)} latest={latest}")
    print(f"top3={top3} ({top3/total*100:.1f}%) top10={top10sum} ({top10sum/total*100:.1f}%)")
    print(f"chapters updated: {len(changed_chapters)}; new tags without chapter: "
          f"{[t for t in data if t not in changed_chapters]}")


if __name__ == "__main__":
    main()
