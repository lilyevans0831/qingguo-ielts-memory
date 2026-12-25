/* 青果雅思 · 电脑端强制恢复 + 诊断（v2）
 *
 * 重要：请在【你日常用的那个浏览器】里操作，不是在 WorkBuddy 面板里。
 * 步骤：
 *   1. 用电脑 Chrome/Safari 打开线上网址：
 *      https://qingguo-ielts-memory.lilyevans020831.workers.dev/
 *   2. 按 Cmd + Option + J（Mac）打开控制台
 *   3. 把本文件全部内容粘贴进去，回车
 *   4. 会先弹出对比信息，然后自动刷新，刷新后再弹出恢复结果
 *
 * 注意：这会以云端（手机）为准覆盖当前浏览器的旧进度。
 */
(async function () {
  const API = "https://qingguo-sync.lilyevans020831.workers.dev/api/state?token=qingguo-ielts-state-v1";
  const KEY = "memory_check_v1";
  const FLAG = "qingguo_restored_v2";

  function stat(obj) {
    const s = (obj && obj.status) || {};
    const keys = Object.keys(s);
    const fam = keys.filter(function (k) { return s[k] === "familiar"; }).length;
    return { n: keys.length, fam: fam, ts: (obj && obj.updatedAt) || 0 };
  }

  // 刷新后的确认提示
  if (sessionStorage.getItem(FLAG) === "1") {
    sessionStorage.removeItem(FLAG);
    let cur = {};
    try { cur = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
    const c = stat(cur);
    alert("恢复完成！\n当前页面进度：" + c.n + " 条，熟悉 " + c.fam + " 条\n时间：" + new Date(c.ts).toLocaleString());
    return;
  }

  const lines = [];
  lines.push("当前网址：" + location.href);

  let local = {};
  try { local = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
  const l = stat(local);
  lines.push("本机旧进度：" + l.n + " 条，熟悉 " + l.fam + " 条，时间 " + new Date(l.ts).toLocaleString());

  let d;
  try {
    const r = await fetch(API, { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    d = await r.json();
  } catch (e) {
    const msg = "拉取云端失败：" + e.message + "\n\n请把这段发给助手。";
    console.error(msg); alert(msg); return;
  }
  const c = stat(d);
  lines.push("云端最新：" + c.n + " 条，熟悉 " + c.fam + " 条，时间 " + new Date(c.ts).toLocaleString());

  if (!c.n) { alert("云端没有数据，停止操作。"); return; }

  // 无条件用云端覆盖本机（不做时间戳比较，不合并）
  localStorage.setItem(KEY, JSON.stringify({
    status: d.status || {},
    streak: d.streak || {},
    settings: d.settings || { count: "all" },
    queue: d.queue || [],
    cursor: d.cursor || 0,
    session: d.session || { ok: 0, no: 0, fam: 0 },
    active: false,
    retryMode: !!d.retryMode,
    undo: d.undo || [],
    edits: d.edits || {},
    updatedAt: d.updatedAt || Date.now()
  }));
  sessionStorage.setItem(FLAG, "1");
  lines.push("");
  lines.push("已用云端数据覆盖本机，即将刷新…");
  const text = lines.join("\n");
  console.log(text);
  alert(text);
  location.reload();
})();
