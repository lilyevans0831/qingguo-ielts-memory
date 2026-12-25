/* 青果雅思 · 进度诊断脚本
   用法：在「你操作到160的那台设备」上，用平时用的浏览器打开线上网址：
   https://qingguo-ielts-memory.lilyevans020831.workers.dev/
   然后 Cmd+Option+J（手机用电脑远程调试）打开控制台，把本文件全部内容粘贴进去回车。
   会弹出一个对比框，请截图发回。 */
(async () => {
  const KEY = "memory_check_v1";
  let local = {};
  try { const raw = localStorage.getItem(KEY); local = raw ? JSON.parse(raw) : {}; } catch (e) {}
  const ls = local.status || {};
  const lNo = Object.values(ls).filter(v => v === "no").length;
  const lOk = Object.values(ls).filter(v => v === "ok").length;
  const lFam = Object.values(ls).filter(v => v === "familiar").length;
  const lTs = local.updatedAt || 0;
  const undoLen = (local.undo || []).length;
  const undoHeads = (local.undo || []).slice(-8).map(u => {
    if (u == null) return "null";
    if (typeof u === "object") return JSON.stringify(u).slice(0, 60);
    return String(u).slice(0, 60);
  });

  let cloud = {}, cErr = "";
  try {
    const r = await fetch("https://qingguo-sync.lilyevans020831.workers.dev/api/state?token=qingguo-ielts-state-v1&diag=" + Date.now(), { cache: "no-store" });
    cloud = await r.json();
  } catch (e) { cErr = String(e); }
  const cs = cloud.status || {};
  const cNo = Object.values(cs).filter(v => v === "no").length;
  const cTs = cloud.updatedAt || 0;

  const onlyLocal = Object.keys(ls).filter(k => ls[k] === "no" && !(k in cs));
  const onlyCloud = Object.keys(cs).filter(k => cs[k] === "no" && !(k in ls));
  const conflict = Object.keys(ls).filter(k => (k in cs) && ls[k] !== cs[k]);

  const fmt = t => t ? new Date(t).toLocaleString("zh-CN") : "无";
  const msg =
    "网址: " + location.href + "\n\n" +
    "【本机】待复习(no): " + lNo + "   ok: " + lOk + "   熟悉: " + lFam + "\n" +
    "本机更新时间: " + fmt(lTs) + "\n" +
    "撤销栈长度: " + undoLen + "\n\n" +
    "【云端】待复习(no): " + cNo + "\n" +
    "云端更新时间: " + fmt(cTs) + "\n\n" +
    "本机独有的 no（云端没有）: " + onlyLocal.length + " 条\n" +
    "  " + onlyLocal.slice(0, 30).join(", ") + "\n" +
    "云端独有的 no（本机没有）: " + onlyCloud.length + " 条\n" +
    "两边状态不一致的: " + conflict.length + " 条\n" +
    "  " + conflict.slice(0, 30).join(", ") + "\n\n" +
    "撤销栈最近内容（可能含被冲掉的操作）:\n" +
    "  " + (undoHeads.join("\n  ") || "（空）") +
    (cErr ? "\n\n云端读取失败: " + cErr : "");

  console.log("=== 诊断数据 ===", { local, cloud, onlyLocal, onlyCloud, conflict });
  alert(msg);
})();
