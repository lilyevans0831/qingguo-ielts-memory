#!/usr/bin/env python3
"""记忆检验小游戏 · 本地服务
- 提供 site/ 静态文件
- 提供 GET/POST /api/state，把进度保存到 data/state.json
所有浏览器 / Chrome 账号访问同一个 127.0.0.1 端口即可共用同一份进度。
"""
import json
import os
import sys
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

BASE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(BASE, "site")
DATA = os.path.join(BASE, "data", "state.json")
LOCK = threading.Lock()
MAX_BODY = 8 * 1024 * 1024


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SITE, **kwargs)

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        # 本地调试用：让浏览器不要缓存页面/接口，改完立即生效
        try:
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
        except Exception:
            pass
        super().end_headers()

    def _send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/api/state":
            with LOCK:
                try:
                    with open(DATA, "rb") as f:
                        raw = f.read()
                except FileNotFoundError:
                    self._send_json(404, {"error": "no state"})
                    return
                except Exception as e:
                    self._send_json(500, {"error": str(e)})
                    return
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
            return
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/api/state":
            self._send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._send_json(413, {"error": "bad size"})
            return
        raw = self.rfile.read(length)
        try:
            obj = json.loads(raw.decode("utf-8"))
            if not isinstance(obj, dict) or "status" not in obj:
                raise ValueError("invalid state")
        except Exception:
            self._send_json(400, {"error": "invalid json"})
            return
        with LOCK:
            existing = None
            try:
                with open(DATA, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except Exception:
                existing = None
            old_status = (existing or {}).get("status") if existing else {}
            old_edits = (existing or {}).get("edits") if existing else {}
            old_streak = (existing or {}).get("streak") if existing else {}
            new_status = obj.get("status") or {}
            new_edits = obj.get("edits") or {}
            new_streak = obj.get("streak") or {}
            new_ts = obj.get("updatedAt") or 0
            old_ts = (existing or {}).get("updatedAt") or 0
            if not isinstance(old_status, dict): old_status = {}
            if not isinstance(old_edits, dict): old_edits = {}
            if not isinstance(old_streak, dict): old_streak = {}
            if not isinstance(new_status, dict): new_status = {}
            if not isinstance(new_edits, dict): new_edits = {}
            if not isinstance(new_streak, dict): new_streak = {}
            # 合并而不是覆盖：任何一方独有的记录都保留，冲突按时间戳较新者优先
            # streak 记录「连续记得几遍」，与 status 用同一套合并规则，避免多浏览器同步时丢失熟悉进度
            if new_ts >= old_ts:
                ms = dict(old_status); ms.update(new_status)
                me = dict(old_edits); me.update(new_edits)
                mk = dict(old_streak); mk.update(new_streak)
            else:
                ms = dict(new_status); ms.update(old_status)
                me = dict(new_edits); me.update(old_edits)
                mk = dict(new_streak); mk.update(old_streak)
            obj["status"] = ms
            obj["edits"] = me
            obj["streak"] = mk
            obj["updatedAt"] = max(old_ts, new_ts)
            payload = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            # 覆盖前留一份最近的非空好数据
            if existing and old_status:
                try:
                    with open(os.path.join(os.path.dirname(DATA), "state.lastgood.json"), "w", encoding="utf-8") as bf:
                        json.dump(existing, bf, ensure_ascii=False)
                except Exception:
                    pass
            os.makedirs(os.path.dirname(DATA), exist_ok=True)
            tmp = DATA + ".tmp"
            with open(tmp, "wb") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, DATA)
        self._send_json(200, {"ok": True})


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("记忆检验小游戏 · 本地服务已启动")
    print("访问地址：http://127.0.0.1:%d/" % port)
    print("数据文件：%s" % DATA)
    print("关闭此终端窗口，或按 Ctrl+C，即可停止服务")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
