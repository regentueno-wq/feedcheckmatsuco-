#!/usr/bin/env python3
"""
ビルド時にHTMLを事前生成するスクリプト。
Render.comのビルドステップで実行され、初回アクセス時に
「読み込み中」を表示させないようにする。
"""

import os
import sys
import time
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache.html")

def main():
    print(f"\n{'='*50}")
    print(f"🔨 ビルド時キャッシュ生成")
    print(f"⏰ {datetime.now(JST).strftime('%Y-%m-%d %H:%M:%S')} JST")
    print(f"{'='*50}\n")

    import fetch_feed

    all_items = []
    failed = []
    for key, source in fetch_feed.SOURCES.items():
        try:
            print(f"  📡 {key} を取得中...")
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
            print(f"     ✅ {key}: {len(items) if 'items' in dir() else 0} 件")
            time.sleep(0.3)
        except Exception as e:
            print(f"     ⚠️ {key} の取得に失敗（スキップ）: {e}")
            failed.append(key)

    print(f"\n📊 合計 {len(all_items)} 件取得（{len(failed)} 件失敗）")

    if all_items:
        print("🌐 翻訳中...")
        fetch_feed.translate_items(all_items)

    # app.py の build_html を使ってHTML生成
    from app import build_html_from_items
    html = build_html_from_items(all_items)

    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = os.path.getsize(CACHE_FILE) / 1024
    print(f"\n✅ キャッシュ生成完了: cache.html ({size_kb:.1f} KB)")
    print(f"   {len(all_items)} 件のアイテム")
    if failed:
        print(f"   ⚠️ 失敗したソース: {', '.join(failed)}")

if __name__ == "__main__":
    main()
