#!/bin/bash
# ============================================================
#  けさの手帖 — Matsuco Daily Feed
#  ダブルクリックで起動できるランチャー（Mac用）
# ============================================================

# このファイルのあるフォルダに移動
cd "$(dirname "$0")"

clear
echo ""
echo "  ╔══════════════════════════════════════════╗"
echo "  ║                                          ║"
echo "  ║   🌿 けさの手帖 を起動しています...      ║"
echo "  ║                                          ║"
echo "  ╚══════════════════════════════════════════╝"
echo ""

# Python があるか確認
if ! command -v python3 &> /dev/null; then
    echo "  ❌ Python3 が見つかりません。"
    echo ""
    echo "  Python をインストールしてください:"
    echo "  https://www.python.org/downloads/"
    echo ""
    echo "  何かキーを押すと閉じます..."
    read -n 1
    exit 1
fi

# 初回チェック: 必要なライブラリが入っているか
python3 -c "import feedparser, requests, bs4, deep_translator" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "  📦 初回セットアップ中..."
    echo "  （必要なライブラリをインストールしています）"
    echo ""
    pip3 install -r requirements.txt --break-system-packages 2>/dev/null || pip3 install -r requirements.txt
    echo ""
    echo "  ✅ セットアップ完了！"
    echo ""
fi

echo "  🚀 サーバーを起動します..."
echo "  　 ブラウザが自動で開きます。"
echo ""
echo "  ────────────────────────────────────────"
echo "  　終了するには：このウィンドウを閉じる"
echo "  　　　　　または Ctrl + C"
echo "  ────────────────────────────────────────"
echo ""

python3 server.py
