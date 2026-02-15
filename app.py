#!/usr/bin/env python3
"""
FeedcheckMatsuco —  (Web公開版)
Flask + バックグラウンドキャッシュで高速配信。

仕組み:
1. ビルド時に build_cache.py がHTMLを事前生成 → cache.html
2. サーバー起動時に cache.html を読み込み → 即座に配信可能
3. バックグラウンドで30分ごとに自動更新
4. 更新に失敗しても古いキャッシュを表示し続ける

ローカル:   python app.py
Render.com: gunicorn app:app
"""

import threading
import time
import os
import html as html_module
from datetime import datetime, timezone, timedelta
from flask import Flask, Response

import fetch_feed

# ---------- 設定 ----------
JST = timezone(timedelta(hours=9))
CACHE_INTERVAL = 6 * 60 * 60  # 6時間ごとに自動更新
PORT = int(os.environ.get("PORT", 8000))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(BASE_DIR, "cache.html")

# ---------- Flask アプリ ----------
app = Flask(__name__)

# キャッシュ（HTMLをメモリに保持）
_cache = {
    "html": None,
    "last_updated": None,
    "updating": False,
}
_lock = threading.Lock()


# ---------- 起動時にキャッシュファイルを読み込み ----------
def load_cache_from_file():
    """ビルド時に生成された cache.html を読み込む"""
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            html = f.read()
        if html.strip():
            with _lock:
                _cache["html"] = html
                _cache["last_updated"] = datetime.now(JST)
            print(f"✅ cache.html を読み込みました（{len(html)//1024} KB）")
            return True
    print("⚠️ cache.html が見つかりません。バックグラウンドで生成します。")
    return False


# ---------- HTML生成 ----------
def build_html_from_items(all_items):
    """アイテムリストからHTMLを生成する（build_cache.py からも呼ばれる）"""

    all_items.sort(
        key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )

    now_jst = datetime.now(JST)
    date_str = now_jst.strftime("%Y年%-m月%-d日")
    day_names = ["月", "火", "水", "木", "金", "土", "日"]
    day_str = day_names[now_jst.weekday()]
    time_str = now_jst.strftime("%-H:%M")
    hour = now_jst.hour

    if hour < 11:
        greeting = "おはよう、Matsuco\U0001F44B\U0001F3FB"
    elif hour < 17:
        greeting = "こんにちは、Matsuco\U0001F44B\U0001F3FB"
    else:
        greeting = "こんばんは、Matsuco\U0001F44B\U0001F3FB"

    sekki, kou_name, kou_reading, seasonal_desc = fetch_feed.get_seasonal_message()

    source_counts = {}
    for item in all_items:
        sk = item["source_key"]
        source_counts[sk] = source_counts.get(sk, 0) + 1

    cards_html = ""
    for idx, item in enumerate(all_items):
        src = fetch_feed.SOURCES.get(item["source_key"], {})
        is_en = item.get("original_lang") == "en"
        sc = fetch_feed.SOURCE_COLORS.get(
            item["source_key"], {"text": "#888", "bg": "#F8F8F8", "badge_bg": "#EEE"}
        )
        src_text = sc["text"]
        src_bg = sc["bg"]
        src_badge_bg = sc["badge_bg"]

        if is_en and item.get("title_ja"):
            display_title = item["title_ja"]
            original_line = f'<p class="original-text">原文: {html_module.escape(item.get("title_en", ""))}</p>'
        else:
            display_title = item["title"]
            original_line = ""

        display_summary = (
            item.get("summary_ja", item["summary"]) if is_en else item["summary"]
        )

        title_escaped = html_module.escape(display_title)
        summary_escaped = html_module.escape(display_summary)
        link = html_module.escape(item.get("link", "#"))
        badge_name = src.get("name", "")
        platform = src.get("platform", "")
        time_ago_str = item.get("time_ago", "")

        lang_badge = ""
        if is_en:
            lang_badge = '<span class="lang-badge">翻訳</span>'

        image_url = item.get("image", "")
        image_html = ""
        if image_url:
            image_escaped = html_module.escape(image_url)
            image_html = f'<div class="card-image"><img src="{image_escaped}" alt="" loading="lazy" onerror="this.parentElement.style.display=\'none\'"></div>'

        cards_html += f"""
        <a href="{link}" target="_blank" rel="noopener" class="card" data-source="{item['source_key']}" style="background: {src_bg}">
            {image_html}
            <div class="card-content">
                <div class="card-header">
                    <span class="source-badge" style="color: {src_text}; background: {src_badge_bg}">{badge_name}</span>
                    <span class="meta">{platform}　{time_ago_str}</span>
                </div>
                <h3 class="card-title">{title_escaped}</h3>
                {original_line}
                {"<p class='card-summary'>" + summary_escaped + "</p>" if summary_escaped else ""}
                <div class="card-footer">
                    {lang_badge}
                    <span class="read-more">つづきを読む →</span>
                </div>
            </div>
        </a>
        """

    filter_buttons = (
        '<button class="filter-btn active" data-filter="all">ぜんぶ</button>'
    )
    seen_source_names = set()
    for sk, src in fetch_feed.SOURCES.items():
        count = source_counts.get(sk, 0)
        if count > 0 and src["name"] not in seen_source_names:
            seen_source_names.add(src["name"])
            sc = fetch_feed.SOURCE_COLORS.get(
                sk, {"text": "#888", "bg": "#F8F8F8", "badge_bg": "#EEE"}
            )
            total = sum(
                source_counts.get(k, 0)
                for k, s in fetch_feed.SOURCES.items()
                if s["name"] == src["name"]
            )
            filter_buttons += f'<button class="filter-btn" data-filter="{sk}" data-color="{sc["badge_bg"]}" data-text="{sc["text"]}" style="background: {sc["badge_bg"]}; color: {sc["text"]}">{src["name"]} <span style="opacity:0.6;font-size:10px">{total}</span></button>'

    en_count = sum(1 for i in all_items if i.get("original_lang") == "en")
    updated_str = now_jst.strftime("%-H:%M")

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FeedcheckMatsuco — {date_str}</title>
<meta property="og:title" content="FeedcheckMatsuco ">
<meta property="og:description" content="落合陽一、Karpathy、Hard Fork、Dario Amodei ほか、厳選された情報源からの最新コンテンツを日本語で。">
<meta name="description" content="Matsucoの毎朝のニュースフィード。テクノロジー、AI、文化の最新情報を厳選してお届け。">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🐌</text></svg>">
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+JP:wght@300;400;500;600;700&family=Zen+Maru+Gothic:wght@400;500;700&display=swap');

* {{ margin: 0; padding: 0; box-sizing: border-box; }}

body {{
    font-family: "Zen Maru Gothic", "Noto Serif JP", "Hiragino Kaku Gothic ProN", sans-serif;
    background: #FFFFFF;
    color: #3A3A3A;
    line-height: 1.8;
    letter-spacing: 0.03em;
}}

.container {{
    max-width: 640px;
    margin: 0 auto;
    padding: 52px 28px 80px;
}}

.header {{ margin-bottom: 32px; }}

.greeting {{
    font-size: 26px;
    font-weight: 700;
    color: #2A2A2A;
    line-height: 1.4;
    margin-bottom: 6px;
    font-family: "Noto Serif JP", serif;
}}

.header .date {{
    font-size: 13px;
    color: #999;
    letter-spacing: 0.08em;
}}

.loading-note {{
    font-size: 11px;
    color: #BBB;
    margin-top: 4px;
}}

.season-card {{
    background: linear-gradient(135deg, #fafaf5 0%, #f5f0e8 100%);
    border-radius: 14px;
    padding: 20px 24px;
    margin-bottom: 32px;
    border: 1px solid #ece6d8;
}}

.season-sekki {{ font-size: 11px; color: #A08060; letter-spacing: 0.1em; margin-bottom: 4px; }}
.season-kou {{ font-size: 18px; font-weight: 600; color: #5A4A3A; font-family: "Noto Serif JP", serif; margin-bottom: 2px; }}
.season-reading {{ font-size: 12px; color: #B0A090; margin-bottom: 8px; }}
.season-desc {{ font-size: 13px; line-height: 1.7; color: #7A6A5A; }}

.stats {{ display: flex; gap: 20px; margin-bottom: 20px; font-size: 12px; color: #AAA; }}

.filters {{ display: flex; gap: 8px; margin-bottom: 36px; flex-wrap: wrap; }}

.filter-btn {{
    padding: 5px 14px; border: none; border-radius: 20px;
    background: #F5F5F5; color: #777; font-family: inherit;
    font-size: 12px; letter-spacing: 0.04em; cursor: pointer; transition: all 0.2s;
}}
.filter-btn.active {{ background: #3A3A3A !important; color: #FFF !important; }}
.filter-btn:hover:not(.active) {{ opacity: 0.8; }}

.feed {{ display: flex; flex-direction: column; gap: 0px; }}

.card {{
    display: flex; text-decoration: none; color: inherit;
    padding: 18px 20px; margin-bottom: 12px; border-radius: 12px;
    border: none; transition: transform 0.12s, box-shadow 0.12s;
    gap: 16px; align-items: flex-start;
}}
.card:hover {{ transform: translateY(-2px); box-shadow: 0 4px 16px rgba(0,0,0,0.06); }}

.card-image {{ flex-shrink: 0; width: 100px; height: 72px; border-radius: 8px; overflow: hidden; background: rgba(0,0,0,0.04); }}
.card-image img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}

.card-content {{ flex: 1; min-width: 0; }}
.card-header {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; gap: 12px; }}

.source-badge {{ font-size: 10px; font-weight: 600; letter-spacing: 0.06em; padding: 2px 10px; border-radius: 12px; display: inline-block; white-space: nowrap; }}
.meta {{ font-size: 11px; color: #BBB; white-space: nowrap; }}

.card-title {{ font-size: 15px; font-weight: 500; line-height: 1.6; margin-bottom: 4px; color: #2A2A2A; font-family: "Noto Serif JP", serif; }}
.card-summary {{ font-size: 13px; line-height: 1.7; color: #888; margin-bottom: 6px; }}
.original-text {{ font-size: 11px; color: #BBB; margin-bottom: 4px; line-height: 1.4; }}
.card-footer {{ display: flex; align-items: center; gap: 10px; }}
.lang-badge {{ display: inline-block; padding: 1px 7px; border-radius: 10px; font-size: 10px; color: #4A7FA5; background: #EDF4F8; letter-spacing: 0.04em; }}
.read-more {{ font-size: 12px; color: #BBB; margin-left: auto; }}

.footer {{ margin-top: 56px; padding-top: 24px; text-align: center; font-size: 11px; color: #CCC; }}
.footer-dots {{ letter-spacing: 0.4em; margin-bottom: 12px; color: #DDD; }}

@media (max-width: 600px) {{
    .container {{ padding: 36px 18px 60px; }}
    .greeting {{ font-size: 22px; }}
    .card {{ padding: 14px 16px; margin-bottom: 10px; flex-direction: column; gap: 10px; }}
    .card-image {{ width: 100%; height: 160px; }}
    .card-title {{ font-size: 15px; }}
    .season-card {{ padding: 16px 18px; }}
    .season-kou {{ font-size: 16px; }}
}}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <div class="greeting">{greeting}</div>
        <div class="date">{date_str}（{day_str}）　{time_str} 取得</div>
        <div class="loading-note">6時間ごとに自動更新されます（最終更新: {updated_str}）</div>
    </div>

    <div class="season-card">
        <div class="season-sekki">{sekki}</div>
        <div class="season-kou">{kou_name}</div>
        <div class="season-reading">{kou_reading}</div>
        <div class="season-desc">{seasonal_desc}</div>
    </div>

    <div class="stats">
        <span>{len(all_items)}件</span>
        <span>{len([sk for sk in source_counts if source_counts[sk] > 0])}つの情報源</span>
        {"<span>" + str(en_count) + "件を翻訳</span>" if en_count > 0 else ""}
    </div>

    <div class="filters" id="filters">
        {filter_buttons}
    </div>

    <div class="feed" id="feed">
        {cards_html}
    </div>

    <div class="footer">
        <div class="footer-dots">· · ·</div>
        <p>FeedcheckMatsuco — 🐌</p>
    </div>
</div>

<script>
const sourceGroups = {{}};
document.querySelectorAll('.filter-btn[data-filter]').forEach(btn => {{
    const f = btn.dataset.filter;
    if (f !== 'all') {{ if (!sourceGroups[f]) sourceGroups[f] = [f]; }}
}});
sourceGroups['ochiai_note'] = ['ochiai_note', 'ochiai_yt'];
sourceGroups['ochiai_yt'] = ['ochiai_note', 'ochiai_yt'];

document.getElementById('filters').addEventListener('click', e => {{
    const btn = e.target.closest('.filter-btn');
    if (!btn) return;
    const filter = btn.dataset.filter;
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const matchKeys = sourceGroups[filter] || [filter];
    document.querySelectorAll('.card').forEach(card => {{
        card.style.display = (filter === 'all' || matchKeys.includes(card.dataset.source)) ? '' : 'none';
    }});
}});
</script>
</body>
</html>"""


def fetch_all_items():
    """全ソースからアイテムを取得する"""
    all_items = []
    for key, source in fetch_feed.SOURCES.items():
        try:
            if source["type"] == "rss":
                items = fetch_feed.fetch_rss(key, source)
                all_items.extend(items)
            elif source["type"] == "youtube_search":
                items = fetch_feed.search_youtube(key, source)
                all_items.extend(items)
            elif key == "every":
                items = fetch_feed.scrape_every()
                all_items.extend(items)
            elif key == "moltbook":
                items = fetch_feed.scrape_moltbook()
                all_items.extend(items)
            elif key == "amodei":
                items = fetch_feed.scrape_amodei()
                all_items.extend(items)
            elif key == "tedchiang":
                items = fetch_feed.scrape_tedchiang()
                all_items.extend(items)
            time.sleep(0.3)
        except Exception as e:
            print(f"⚠️ {key} の取得でエラー（スキップ）: {e}")

    print(f"📊 合計 {len(all_items)} 件のアイテムを取得")
    return all_items


def update_cache():
    """キャッシュされたHTMLを更新する（失敗しても古いキャッシュを維持）"""
    with _lock:
        if _cache["updating"]:
            return
        _cache["updating"] = True

    try:
        now = datetime.now(JST)
        print(f"\n{'='*50}")
        print(f"🔄 フィード更新開始 — {now.strftime('%Y-%m-%d %H:%M:%S')} JST")
        print(f"{'='*50}")

        all_items = fetch_all_items()

        if not all_items:
            print("⚠️ アイテムが0件。古いキャッシュを維持します。")
            with _lock:
                _cache["updating"] = False
            return

        fetch_feed.translate_items(all_items)
        new_html = build_html_from_items(all_items)

        # メモリキャッシュ更新
        with _lock:
            _cache["html"] = new_html
            _cache["last_updated"] = now
            _cache["updating"] = False

        # ファイルキャッシュも更新（次回再起動時用）
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                f.write(new_html)
        except Exception:
            pass  # ファイル書き込み失敗は無視

        print(f"✅ キャッシュ更新完了 — {len(all_items)} 件")
    except Exception as e:
        print(f"❌ キャッシュ更新エラー（古いキャッシュを維持）: {e}")
        with _lock:
            _cache["updating"] = False


def background_updater():
    """バックグラウンドで定期的にフィードを更新するスレッド"""
    # 初回はすでにキャッシュがあれば少し待ってから更新
    if _cache["html"]:
        time.sleep(60)  # キャッシュがあれば1分後に初回更新
    else:
        time.sleep(5)  # キャッシュがなければ5秒後にすぐ更新

    while True:
        update_cache()
        time.sleep(CACHE_INTERVAL)


# ---------- ルーティング ----------
@app.route("/")
def index():
    """メインページ — キャッシュがあれば即座に返す"""
    if _cache["html"]:
        return Response(
            _cache["html"],
            content_type="text/html; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    # キャッシュがない場合のみローディング表示
    loading_html = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FeedcheckMatsuco — 準備中</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+JP:wght@400;600&family=Zen+Maru+Gothic:wght@400;500&display=swap');
body { font-family: "Zen Maru Gothic", sans-serif; background: #fff; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
.loader { text-align: center; }
.loader h1 { font-family: "Noto Serif JP", serif; font-size: 24px; color: #2A2A2A; margin-bottom: 16px; }
.loader p { color: #999; font-size: 14px; margin-bottom: 8px; }
.dots::after { content: ''; animation: dots 1.5s steps(4) infinite; }
@keyframes dots { 0% { content: ''; } 25% { content: '.'; } 50% { content: '..'; } 75% { content: '...'; } }
</style>
<meta http-equiv="refresh" content="10">
</head><body>
<div class="loader">
<h1>🐌 FeedcheckMatsuco</h1>
<p>初回のデータを準備しています<span class="dots"></span></p>
<p style="font-size:12px;color:#ccc">まもなく表示されます</p>
</div></body></html>"""
    return Response(loading_html, content_type="text/html; charset=utf-8")


@app.route("/refresh")
def refresh():
    """手動で更新をトリガー"""
    threading.Thread(target=update_cache, daemon=True).start()
    return Response(
        '{"status":"updating"}',
        content_type="application/json",
    )


@app.route("/health")
def health():
    """ヘルスチェック用"""
    has_cache = "yes" if _cache["html"] else "no"
    last = _cache["last_updated"].isoformat() if _cache["last_updated"] else "never"
    return Response(
        f'{{"status":"ok","cache":"{has_cache}","last_updated":"{last}"}}',
        content_type="application/json",
    )


# ---------- 起動時処理 ----------
# 1. まずキャッシュファイルを読み込み（ビルド時に生成済み）
load_cache_from_file()

# 2. バックグラウンド更新スレッドを開始
updater_thread = threading.Thread(target=background_updater, daemon=True)
updater_thread.start()

if __name__ == "__main__":
    print()
    print("  ┌──────────────────────────────────────────┐")
    print("  │                                          │")
    print("  │    FeedcheckMatsuco — 🐌 　　　　　　　     │")
    print("  │                                          │")
    print(f"  │   http://localhost:{PORT}                  │")
    print("  │                                          │")
    print("  │   6時間ごとに自動更新します               │")
    print("  │   終了: Ctrl + C                         │")
    print("  │                                          │")
    print("  └──────────────────────────────────────────┘")
    print()

    app.run(host="0.0.0.0", port=PORT, debug=False)
