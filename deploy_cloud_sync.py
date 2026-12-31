#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青果雅思 · 进度云同步一键部署（wrangler，D1 版）
2027-01-01：进度已从 KV qingguo-state 迁到 D1 lydia-study（键 qingguo:state），
不再占用账号级 KV 每日写入额度。部署配置见同目录 wrangler.toml。

用法：
    python3 deploy_cloud_sync.py
    （若未登录过 Cloudflare，先运行 npx wrangler login）
"""
import os, sys, json, time, urllib.request, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WORKER = "qingguo-sync"
URL = "https://" + WORKER + ".lilyevans020831.workers.dev/api/state?token=qingguo-ielts-state-v1"

# wrangler 需要直连 Cloudflare API，去掉本机代理环境变量
env = dict(os.environ)
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
    env.pop(k, None)

print("[1/2] 用 wrangler 部署 " + WORKER + "（绑定 D1 lydia-study）…", flush=True)
r = subprocess.run(["npx", "--yes", "wrangler", "deploy"], cwd=HERE, env=env)
if r.returncode != 0:
    print("✗ 部署失败，请检查 wrangler 登录状态")
    sys.exit(r.returncode)

print("\n[2/2] 验证接口返回进度数据…", flush=True)
data = None
for attempt in range(10):
    try:
        # 带 User-Agent 避开 workers.dev 的 Browser Integrity Check（1010）
        req = urllib.request.Request(URL, headers={
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 qingguo-sync/1.0",
            "X-State-Token": "qingguo-ielts-state-v1",
        })
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data and "status" in data:
            break
    except Exception as e:
        if attempt == 9:
            print("  ! 接口暂时不可用：" + str(e))
        data = None
    time.sleep(3)

if data and isinstance(data, dict) and "status" in data:
    print("  ✓ 接口返回 " + str(len(data.get("status") or {})) + " 条进度记录")
else:
    print("  ! 接口还没生效，稍后再试（部署通常几十秒内完成）")

print("\n完成")
print("  游戏网址：https://qingguo-ielts-memory.lilyevans020831.workers.dev/")
print("  同步接口：https://" + WORKER + ".lilyevans020831.workers.dev/api/state")
