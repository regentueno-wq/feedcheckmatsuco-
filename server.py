#!/usr/bin/env python3
"""
Matsuco Daily Feed — ローカルWebサーバー
ブラウザでアクセスするたびに最新情報を取得して表示します。

使い方:
    python server.py

ブラウザで http://localhost:8000 を開くだけ！
更新したいときはページをリロード（⌘R / F5）すればOK。
終了するときは Ctrl+C。
"""

import http.server
import socketserver
import io
import sys
import webbrowser
import threading
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))

# fetch_feed.py のモジュールをインポート
import fetch_feed

PORT = 8000


class FeedHandler(http.server.BaseHTTPRequestHandler):
    """リクエストごとにフィードを取得してHTMLを返すハンドラー"""

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.serve_feed()
        elif self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def serve_feed(self):
        """フィードを取得してHTMLをレスポンスとして返す"""
        print(f"\n{'='*50}")
        print(f"🌐 ブラウザからアクセスがありました")
        print(f"⏰ {datetime.now(JST).strftime('%Y-%m-%d %H:%M:%S')} JST")
        print(f"{'='*50}")

        try:
            # データ取得
            all_items = []
            for key, source in fetch_feed.SOURCES.items():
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
                import time
                time.sleep(0.3)

            print(f"\n📊 合計 {len(all_items)} 件のアイテムを取得")

            # 翻訳
            fetch_feed.translate_items(all_items)

            # HTMLを文字列として生成（ファイルに書くのではなく）
            html_content = generate_html_string(all_items)

            # レスポンス返却
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
            self.wfile.write(html_content.encode("utf-8"))

            print(f"\n✅ {len(all_items)}件のフィードを配信しました")

        except Exception as e:
            print(f"\n❌ エラーが発生しました: {e}")
            self.send_response(500)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            error_html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>エラー</title></head>
<body style="font-family:sans-serif;padding:40px;text-align:center">
<h1>😥 データの取得中にエラーが発生しました</h1>
<p style="color:#888">{str(e)}</p>
<p><a href="/" style="color:#4A7FA5">もう一度試す →</a></p>
</body></html>"""
            self.wfile.write(error_html.encode("utf-8"))

    def log_message(self, format, *args):
        """デフォルトのアクセスログを抑制（独自ログを使うため）"""
        pass


def generate_html_string(all_items):
    """fetch_feed.generate_htmlと同じHTMLを文字列として返す"""
    import html as html_module

    all_items.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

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
        sc = fetch_feed.SOURCE_COLORS.get(item["source_key"], {"text": "#888", "bg": "#F8F8F8", "badge_bg": "#EEE"})
        src_text = sc["text"]
        src_bg = sc["bg"]
        src_badge_bg = sc["badge_bg"]

        if is_en and item.get("title_ja"):
            display_title = item["title_ja"]
            original_line = f'<p class="original-text">原文: {html_module.escape(item.get("title_en", ""))}</p>'
        else:
            display_title = item["title"]
            original_line = ""

        display_summary = item.get("summary_ja", item["summary"]) if is_en else item["summary"]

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

    filter_buttons = '<button class="filter-btn active" data-filter="all">ぜんぶ</button>'
    seen_source_names = set()
    for sk, src in fetch_feed.SOURCES.items():
        count = source_counts.get(sk, 0)
        if count > 0 and src["name"] not in seen_source_names:
            seen_source_names.add(src["name"])
            sc = fetch_feed.SOURCE_COLORS.get(sk, {"text": "#888", "bg": "#F8F8F8", "badge_bg": "#EEE"})
            total = sum(source_counts.get(k, 0) for k, s in fetch_feed.SOURCES.items() if s["name"] == src["name"])
            filter_buttons += f'<button class="filter-btn" data-filter="{sk}" data-color="{sc["badge_bg"]}" data-text="{sc["text"]}" style="background: {sc["badge_bg"]}; color: {sc["text"]}">{src["name"]} <span style="opacity:0.6;font-size:10px">{total}</span></button>'

    en_count = sum(1 for i in all_items if i.get("original_lang") == "en")

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>けさの手帖 — {date_str}</title>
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
        <div class="loading-note">ページを更新すると最新情報を取得します</div>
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
        <p>けさの手帖 — 静かにあつめています</p>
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


def main():
    print()
    print("  ┌──────────────────────────────────────────┐")
    print("  │                                          │")
    print("  │   けさの手帖 — Matsuco Daily Feed 🌿     │")
    print("  │                                          │")
    print(f"  │   http://localhost:{PORT}                  │")
    print("  │                                          │")
    print("  │   ブラウザで開いてください               │")
    print("  │   更新するたびに最新情報を取得します     │")
    print("  │   終了: Ctrl + C                         │")
    print("  │                                          │")
    print("  └──────────────────────────────────────────┘")
    print()

    # 自動でブラウザを開く
    def open_browser():
        import time
        time.sleep(1)
        webbrowser.open(f"http://localhost:{PORT}")

    threading.Thread(target=open_browser, daemon=True).start()

    with socketserver.TCPServer(("", PORT), FeedHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\n👋 サーバーを終了しました。またね、Matsuco！")
            httpd.server_close()


if __name__ == "__main__":
    main()
