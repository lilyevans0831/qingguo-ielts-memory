#!/bin/bash
# 记忆检验小游戏 · 启动器
#
# 默认：直接打开线上网址（与手机云同步，推荐）
#   双击本文件即可，不会启动本地服务。
#
# 可选：需要离线临时使用时，在终端执行：
#   ./start.command local
#   会启动本地服务 http://127.0.0.1:8765/ 并打开浏览器。
#   注意：本地服务读的是电脑本地的旧进度文件，不与云端同步。

cd "$(dirname "$0")" || exit 1

ONLINE_URL="https://qingguo-ielts-memory.lilyevans020831.workers.dev/"

if [ "$1" = "local" ]; then
  PORT="${2:-8765}"
  LOCAL_URL="http://127.0.0.1:${PORT}/"
  echo "=================================================="
  echo "  记忆检验小游戏 · 本地离线模式（不与云端同步）"
  echo "  访问地址：${LOCAL_URL}"
  echo "  按 Ctrl+C 或关闭终端窗口即停止服务"
  echo "=================================================="
  if lsof -ti tcp:"$PORT" >/dev/null 2>&1; then
    echo "端口 ${PORT} 已有服务在运行，直接打开浏览器：${LOCAL_URL}"
    open "$LOCAL_URL"
    exit 0
  fi
  python3 server.py "$PORT" &
  SRV=$!
  trap 'kill "$SRV" 2>/dev/null || true' EXIT INT TERM
  sleep 1
  open "$LOCAL_URL"
  wait "$SRV"
  exit 0
fi

echo "=================================================="
echo "  记忆检验小游戏 · 正在打开线上网址（自动云同步）"
echo "  ${ONLINE_URL}"
echo "=================================================="
open "$ONLINE_URL"
