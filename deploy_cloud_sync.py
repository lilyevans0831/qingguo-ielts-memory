#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青果雅思 · 进度云同步一键部署（Cloudflare API，无需浏览器）
用 API Token 自动完成：建 KV → 上传 Worker（含绑定）→ 部署 → 验证。

用法：
    CF_TOKEN=你的token python3 deploy_cloud_sync.py

Token 权限（Cloudflare → 我的个人资料 → API 令牌 → 创建令牌 → 自定义）：
    Account : Workers KV      → Edit
    Account : Workers Scripts → Edit
"""
import os, sys, json, urllib.request, urllib.error, uuid

ACCOUNT_ID = "c86e66cf00401043279928111b98ec6a"   # 你的 Cloudflare 账号 ID（从 dash URL 读到的）
KV_NAME    = "qingguo-state"
WORKER     = "qingguo-sync"
API        = "https://api.cloudflare.com/client/v4"

TOKEN = os.environ.get("CF_TOKEN", "").strip()
if not TOKEN:
    print("错误：请先设置环境变量 CF_TOKEN=你的token")
    sys.exit(1)

def api(method, path, *, body=None, raw=None, ctype=None):
    url = API + path
    headers = {"Authorization": "Bearer " + TOKEN, "Accept": "application/json"}
    data = None
    if raw is not None:
        data = raw
        headers["Content-Type"] = ctype or "application/octet-stream"
    elif body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(txt)
        except Exception:
            return e.code, {"success": False, "errors": [{"message": txt[:400]}]}
    except Exception as e:
        return 0, {"success": False, "errors": [{"message": str(e)}]}

def ok(cond, label, resp=None):
    print(("  ✓ " if cond else "  ✗ ") + label)
    if not cond and resp:
        for err in (resp.get("errors") or []):
            print("      " + str(err.get("message", err)))
    return cond

# 0. 验证 Token
print("[0/5] 验证 Token 与账号…")
code, r = api("GET", "/accounts/" + ACCOUNT_ID)
if not ok(code == 200 and r.get("success"), "Token 有效、账号可访问", r):
    print("\n可能原因：Token 权限不足，或账号 ID 不对。")
    sys.exit(1)

# 1. 找已有 KV，没有就创建
print("\n[1/5] 准备 KV namespace（" + KV_NAME + "）…")
code, r = api("GET", "/accounts/" + ACCOUNT_ID + "/storage/kv/namespaces")
ns_id = None
if code == 200 and r.get("success"):
    for ns in (r.get("result") or []):
        if ns.get("title") == KV_NAME:
            ns_id = ns.get("id")
            break
if ns_id:
    print("  ✓ 已存在，复用 namespace：" + ns_id)
else:
    code, r = api("POST", "/accounts/" + ACCOUNT_ID + "/storage/kv/namespaces",
                  body={"title": KV_NAME})
    if not ok(code == 200 and r.get("success"), "创建 KV namespace", r):
        sys.exit(1)
    ns_id = r["result"]["id"]
    print("      namespace id：" + ns_id)

# 2. 上传 Worker 代码（multipart，含 KV 绑定）
print("\n[2/5] 上传 Worker 代码（" + WORKER + "）…")
worker_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "worker-api.js")
with open(worker_path, "r", encoding="utf-8") as f:
    worker_code = f.read()
metadata = {
    "main_module": "worker.js",
    "bindings": [
        {"type": "kv_namespace", "name": "STATE", "namespace_id": ns_id}
    ],
    "compatibility_date": "2026-01-01",
}
boundary = "----qingguo" + uuid.uuid4().hex
parts = []
def add_field(name, value, filename=None, ctype=None):
    s = "--" + boundary + "\r\n"
    s += 'Content-Disposition: form-data; name="' + name + '"'
    if filename:
        s += '; filename="' + filename + '"'
    s += "\r\n"
    if ctype:
        s += "Content-Type: " + ctype + "\r\n"
    s += "\r\n"
    parts.append(s.encode("utf-8"))
    parts.append(value if isinstance(value, bytes) else value.encode("utf-8"))
    parts.append(b"\r\n")
add_field("metadata", json.dumps(metadata), ctype="application/json")
# ES module 格式：字段名必须与 main_module 一致，且 content-type 必须是 application/javascript+module
add_field("worker.js", worker_code, filename="worker.js", ctype="application/javascript+module")
parts.append(("--" + boundary + "--\r\n").encode("utf-8"))
body = b"".join(parts)
code, r = api("PUT", "/accounts/" + ACCOUNT_ID + "/workers/scripts/" + WORKER,
              raw=body, ctype="multipart/form-data; boundary=" + boundary)
if not ok(code in (200, 201) and r.get("success"), "上传 Worker 代码 + 绑定 KV（STATE）", r):
    sys.exit(1)

# 3. 启用 workers.dev 路由（通过 API 隐式创建的 Worker 默认 enabled=false，必须显式打开，否则 1042）
print("\n[3/5] 启用 workers.dev 路由…")
code, r = api("GET", "/accounts/" + ACCOUNT_ID + "/workers/workers")
wid = None
if code == 200 and r.get("success"):
    rs = r.get("result") or []
    if isinstance(rs, dict):
        rs = rs.get("items") or []
    for w in rs:
        if w.get("name") == WORKER:
            wid = w.get("id")
            break
if wid:
    code, r = api("PATCH", "/accounts/" + ACCOUNT_ID + "/workers/workers/" + wid,
                  body={"subdomain": {"enabled": True, "previews_enabled": True}})
    ok(code == 200 and r.get("success"), "启用 workers.dev 子域名路由", r)
else:
    print("  ! 未找到 worker id，跳过（若接口 1042 请手动在 Dashboard 开启 workers.dev）")

# 4. 验证接口
print("\n[4/5] 验证接口返回进度数据…")
import time
url = "https://" + WORKER + ".lilyevans020831.workers.dev/api/state?token=qingguo-ielts-state-v1"
data = None
for attempt in range(10):
    try:
        # 带 User-Agent 避开 workers.dev 的 Browser Integrity Check（1010）
        req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                  "User-Agent": "Mozilla/5.0 qingguo-sync/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data and "status" in data:
            break
    except Exception as e:
        if attempt == 9:
            print("  ✗ 接口暂时不可用：" + str(e))
        data = None
    time.sleep(4)
if data and isinstance(data, dict) and "status" in data:
    n = len(data.get("status") or {})
    ok(n >= 100, "接口返回 " + str(n) + " 条进度记录")
else:
    print("  ! 接口还没生效，稍后再试（部署通常几十秒内完成）")

print("\n[5/5] 完成")
print("  游戏网址：https://qingguo-ielts-memory.lilyevans020831.workers.dev/")
print("  同步接口：https://" + WORKER + ".lilyevans020831.workers.dev/api/state")
print("  以后桌面答题、手机打开同一网址，进度会自动云同步。")
