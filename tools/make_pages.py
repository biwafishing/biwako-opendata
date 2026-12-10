"""検索エンジン向けの文字ページ(水温・水位・放流量)と sitemap.xml を最新データから作る。
JavaScriptなしで今の値が読めるようにして、「琵琶湖 水温」などの検索で見つけてもらうためのもの。"""
import csv, html, json, re, sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://biwafishing.github.io/biwako-opendata/"
e = html.escape
SRC = (ROOT / "index.html").read_text(encoding="utf-8")


def clim(name):
    try:
        return json.loads(re.search(r"const %s=(\{.*?\});" % name, SRC, re.S).group(1))["r10"]
    except Exception as ex:
        print(name, "skipped:", ex, file=sys.stderr)
        return {}


CLIM, LCLIM = clim("CLIM"), clim("LCLIM")


def clim_at(c, when):  # サイトの climAt と同じ補間
    i = (date(2000, int(when[5:7]), int(when[8:10])) - date(2000, 1, 1)).days
    g = min(i / 5, 72.999); k = int(g); f = g - k
    return c["m"][k] * (1 - f) + c["m"][k + 1] * f, c["s"][k] * (1 - f) + c["s"][k + 1] * f


def load():
    rows = defaultdict(list)  # (place, kind) -> [(time, value)]
    with (ROOT / "data/observations.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for k in ("temp", "level", "flow"):
                if r.get(k):
                    rows[(r["place"], k)].append((r["time"], float(r[k])))
    for v in rows.values():
        v.sort()
    return rows


def judge(dv, s):
    if dv is None:
        return ""
    if abs(dv) < s * 0.5:
        return "平年並み"
    return "平年より高め" if dv > 0 else "平年より低め"


def md(t):
    return "%d月%d日" % (int(t[5:7]), int(t[8:10]))


def hm(t):
    return "%d月%d日 %d時%s" % (int(t[5:7]), int(t[8:10]), int(t[11:13]), ("" if t[14:16] == "00" else t[14:16] + "分"))


def daily(series, days):
    by = defaultdict(list)
    for t, v in series:
        by[t[:10]].append(v)
    ks = sorted(by)[-days:]
    return [(k, sum(by[k]) / len(by[k]), min(by[k]), max(by[k])) for k in ks]


CSS = """body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;background:#f6f8fa;color:#1f2328;line-height:1.7}
main{max-width:720px;margin:0 auto;padding:16px}h1{font-size:22px;margin:8px 0}h2{font-size:18px;margin:24px 0 8px}
.big{font-size:40px;font-weight:700}.card{background:#fff;border:1px solid #dde3ea;border-radius:12px;padding:12px 16px;margin:12px 0}
table{border-collapse:collapse;width:100%;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 8px;text-align:right}th:first-child,td:first-child{text-align:left}
.hi{color:#d1242f}.lo{color:#1f6feb}.sub{color:#57606a;font-size:14px}nav a{margin-right:12px}a.btn{display:inline-block;background:#1f6feb;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-weight:700}"""

PAGES = [("suion/", "琵琶湖の水温"), ("suii/", "琵琶湖の水位"), ("houryu/", "瀬田川洗堰の放流量")]


def page(path, title, desc, body, when):
    nav = " ".join(f'<a href="{BASE}{p}">{e(t)}</a>' for p, t in PAGES if p != path)
    ld = json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc,
                     "url": BASE + path, "dateModified": when + ":00+09:00", "isPartOf": {"@type": "WebSite", "name": "琵琶湖観測データ", "url": BASE}}, ensure_ascii=False)
    out = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}|琵琶湖観測データ</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE}{path}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="琵琶湖観測データ">
<meta property="og:title" content="{e(title)}|琵琶湖観測データ">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE}{path}">
<meta property="og:image" content="{BASE}share.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{BASE}apple-touch-icon.png">
<script type="application/ld+json">{ld}</script>
<style>{CSS}</style>
<script async src="https://gc.zgo.at/count.js" data-goatcounter="https://biwafishing.goatcounter.com/count"></script>
</head><body><main>
<p class="sub"><a href="{BASE}">琵琶湖観測データ</a> &gt; {e(title)}</p>
{body}
<p style="margin:24px 0"><a class="btn" href="{BASE}">地図とグラフで見る(琵琶湖観測データ)</a></p>
<nav class="sub">ほかのページ: {nav}</nav>
<p class="sub">{e(hm(when))}更新。国土交通省「川の防災情報」「水文水質データベース」、琵琶湖河川事務所の公開データを自動で集めて表示しています。表示は目安で、正確性・即時性は保証しません。安全に関わる判断は公式の情報で行ってください。</p>
</main></body></html>
"""
    d = ROOT / path
    d.mkdir(exist_ok=True)
    (d / "index.html").write_text(out, encoding="utf-8")


def temp_page(R):
    P = [("雄琴沖", "雄琴沖(南湖・大津市)"), ("安曇川沖", "安曇川沖(北湖西岸・高島市)"), ("唐橋(瀬田川)", "唐橋(瀬田川・大津市)")]
    cur, rows, when = [], [], ""
    for p, lab in P:
        s = R.get((p, "temp"))
        if not s:
            continue
        t, v = s[-1]; when = max(when, t)
        dv = sd = None
        if p in CLIM:
            m_, sd = clim_at(CLIM[p], t); dv = v - m_
        cur.append((lab, t, v, dv, sd))
        rows.append((lab, daily(s, 7)))
    if not cur:
        return None
    lead = cur[0]
    cards = "".join(
        f'<div class="card"><div>{e(lab)}</div><div class="big {"hi" if dv and dv > 0 and judge(dv, sd) != "平年並み" else "lo" if dv and judge(dv, sd) == "平年より低め" else ""}">{v:.1f}℃</div>'
        f'<div class="sub">{e(hm(t))}の値{"。平年(直近10年)より%+.1f℃、%s" % (dv, judge(dv, sd)) if dv is not None else ""}</div></div>'
        for lab, t, v, dv, sd in cur)
    tbl = ""
    for lab, ds in rows:
        tbl += f"<h2>{e(lab)} 直近7日の水温</h2><table><tr><th>日付</th><th>平均</th><th>最低</th><th>最高</th></tr>" + "".join(
            f"<tr><td>{md(k)}</td><td>{a:.1f}℃</td><td>{lo:.1f}℃</td><td>{hi:.1f}℃</td></tr>" for k, a, lo, hi in reversed(ds)) + "</table>"
    desc = "琵琶湖の今日の水温。" + "、".join("%s %.1f℃" % (lab.split("(")[0], v) for lab, t, v, dv, sd in cur) + "(%s)。平年との比較と直近7日の推移も。30分ごとに自動更新。" % hm(when)
    body = f"""<h1>琵琶湖の水温(今日・リアルタイム)</h1>
<p>{e(hm(when))}の琵琶湖の水温は、{e(lead[0].split("(")[0])}で{lead[2]:.1f}℃です。</p>
{cards}{tbl}
<h2>観測地点について</h2><p>雄琴沖は南湖、安曇川沖は北湖の西岸、唐橋は琵琶湖から流れ出る瀬田川の観測所です。国土交通省の観測所の水温を30分ごとに集めています。平年は、それぞれの地点の直近10年(2015〜2024年)の同じ時期の平均です。</p>"""
    page("suion/", "琵琶湖の水温", desc, body, when)
    return when


def level_page(R):
    s = R.get(("琵琶湖(平均)", "level"))
    if not s:
        return None
    t, v = s[-1]
    dv = sd = None
    c = LCLIM.get("琵琶湖(平均)")
    if c:
        m_, sd = clim_at(c, t); dv = v - m_
    ds = daily(s, 14)
    others = "".join(f"<tr><td>{e(p)}</td><td>{round(R[(p, 'level')][-1][1] * 100):+d}cm</td></tr>" for p in ("雄琴沖", "鳥居川") if (p, "level") in R)
    desc = "琵琶湖の今日の水位は%+dcm(%s)%s。直近14日の推移と平年との比較。30分ごとに自動更新。" % (round(v * 100), hm(t), "、平年より%+dcm" % round(dv * 100) if dv is not None else "")
    body = f"""<h1>琵琶湖の水位(今日・リアルタイム)</h1>
<p>{e(hm(t))}の琵琶湖の水位は<b>{round(v * 100):+d}cm</b>です{("。平年(直近10年)と比べて%+dcm、%sです" % (round(dv * 100), judge(dv, sd))) if dv is not None else ""}。</p>
<div class="card"><div>琵琶湖の水位(5か所の平均)</div><div class="big {"hi" if dv is not None and judge(dv, sd) == "平年より高め" else "lo" if dv is not None and judge(dv, sd) == "平年より低め" else ""}">{round(v * 100):+d}cm</div><div class="sub">{e(hm(t))}の値</div></div>
<h2>直近14日の水位(日平均)</h2><table><tr><th>日付</th><th>平均</th><th>最低</th><th>最高</th></tr>{"".join(f"<tr><td>{md(k)}</td><td>{round(a * 100):+d}cm</td><td>{round(lo * 100):+d}cm</td><td>{round(hi * 100):+d}cm</td></tr>" for k, a, lo, hi in reversed(ds))}</table>
<h2>ほかの観測所の今の水位</h2><table><tr><th>観測所</th><th>水位</th></tr>{others}</table>
<h2>琵琶湖の水位について</h2><p>琵琶湖の水位は、片山・彦根・大溝・堅田・三保ヶ崎の5か所の観測所の平均で表します。0mは鳥居川観測所の基準の高さ(東京湾の平均海面から84.371m)です。マイナスは基準より低いことを表します。平年は、直近10年(2015〜2024年)の同じ時期の平均です。</p>"""
    page("suii/", "琵琶湖の水位", desc, body, t)
    return t


def flow_page(R):
    s = R.get(("瀬田川洗堰", "flow"))
    if not s:
        return None
    t, v = s[-1]
    by = {}
    for tt, vv in s:
        by[tt[:10]] = vv
    ks = sorted(by)[-14:]
    desc = "瀬田川洗堰の今日の放流量は%.0f m³/s(%s発表)。琵琶湖から瀬田川へ流す水の量と、直近14日の推移。" % (v, md(t))
    body = f"""<h1>瀬田川洗堰の放流量(今日)</h1>
<p>{e(md(t))}の瀬田川洗堰の放流量は<b>{v:.0f} m³/s</b>(毎秒{v:.0f}トン)です。</p>
<div class="card"><div>瀬田川洗堰の放流量</div><div class="big">{v:.0f} m³/s</div><div class="sub">{e(hm(t))}の値(琵琶湖河川事務所の発表)</div></div>
<h2>直近14日の放流量</h2><table><tr><th>日付</th><th>放流量</th></tr>{"".join(f"<tr><td>{md(k)}</td><td>{by[k]:.0f} m³/s</td></tr>" for k in reversed(ks))}</table>
<h2>瀬田川洗堰について</h2><p>瀬田川洗堰は、琵琶湖から流れ出る唯一の川である瀬田川にある堰で、琵琶湖の水位と下流の流量を調整しています。放流量が増えると、瀬田川や南湖の流れが強くなります。値は琵琶湖河川事務所が毎朝発表するものを集めています。</p>"""
    page("houryu/", "瀬田川洗堰の放流量", desc, body, t)
    return t


def main():
    R = load()
    lm = {"": None}
    for path, fn in (("suion/", temp_page), ("suii/", level_page), ("houryu/", flow_page)):
        try:
            lm[path] = fn(R)
        except Exception as ex:
            print(path, "skipped:", ex, file=sys.stderr)
    now = max([x for x in lm.values() if x] or [datetime.now().strftime("%Y-%m-%dT%H:%M")])
    lm[""] = now
    urls = "".join(f"<url><loc>{BASE}{p}</loc><lastmod>{(w or now)[:16]}:00+09:00</lastmod></url>\n" for p, w in lm.items() if w or p == "")
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n", encoding="utf-8")
    print("pages", {k: v for k, v in lm.items()})


main()
