@echo off
chcp 65001 >nul 2>&1
REM ============================================================
REM  けさの手帖 — Matsuco Daily Feed
REM  ダブルクリックで起動できるランチャー（Windows用）
REM ============================================================

cd /d "%~dp0"

cls
echo.
echo   ╔══════════════════════════════════════════╗
echo   ║                                          ║
echo   ║   けさの手帖 を起動しています...          ║
echo   ║                                          ║
echo   ╚══════════════════════════════════════════╝
echo.

REM Python があるか確認
python --version >nul 2>&1
if errorlevel 1 (
    echo   Python が見つかりません。
    echo.
    echo   Python をインストールしてください:
    echo   https://www.python.org/downloads/
    echo.
    echo   ※インストール時に「Add Python to PATH」に
    echo   　チェックを入れてください。
    echo.
    pause
    exit /b 1
)

REM 初回チェック: 必要なライブラリが入っているか
python -c "import feedparser, requests, bs4, deep_translator" >nul 2>&1
if errorlevel 1 (
    echo   初回セットアップ中...
    echo   （必要なライブラリをインストールしています）
    echo.
    pip install -r requirements.txt
    echo.
    echo   セットアップ完了！
    echo.
)

echo   サーバーを起動します...
echo   ブラウザが自動で開きます。
echo.
echo   ────────────────────────────────────────
echo   　終了するには：このウィンドウを閉じる
echo   　　　　　または Ctrl + C
echo   ────────────────────────────────────────
echo.

python server.py
pause
