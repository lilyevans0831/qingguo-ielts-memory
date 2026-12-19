#!/bin/bash
# 记忆检验小游戏 · 本地站点启动器
# 用法：macOS 双击本文件，或在终端执行 ./start.command [端口]
# 关闭终端窗口 / 按 Ctrl+C 即停止服务。

cd "$(dirname "$0")" || exit 1
PORT="${1:-8765}"
URL="http://127.0.0.1:${PORT}/"

if lsof -ti tcp:"$PORT" >/dev/null 2>&1; then
  echo "端口 ${PORT} 已有服务在运行，直接打开浏览器：${URL}"
  open "$URL"
  exit 0
fi

echo "=================================================="
echo "  记忆检验小游戏 · 本地站点已启动"
echo "  访问地址：${URL}"
echo "  关闭此终端窗口，或按 Ctrl+C，即可停止服务"
echo "=================================================="

python3 server.py "$PORT" &
SRV=$!
trap 'kill "$SRV" 2>/dev/null || true' EXIT INT TERM
sleep 1
open "$URL"
wait "$SRV"
