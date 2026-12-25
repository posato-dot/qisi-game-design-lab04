// 用本机 Chrome（无头 CDP）录制 video.html 为视频文件。仅用 Node 内置模块，无任何第三方依赖。
// 用法: node record.js <page.html> <outDir> [timeoutSeconds]
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const os = require('os');

const PAGE = path.resolve(process.argv[2]);
const OUT = path.resolve(process.argv[3] || '.');
const TIMEOUT = (parseInt(process.argv[4], 10) || 260) * 1000;
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9400 + Math.floor(Math.random() * 300);
const PROFILE = path.join(os.tmpdir(), 'wb_video_profile_' + Date.now());

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const args = [
    '--headless=new', '--remote-debugging-port=' + PORT, '--user-data-dir=' + PROFILE,
    '--window-size=1280,720', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check',
    '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
    '--allow-file-access-from-files', 'about:blank'
  ];
  const chrome = spawn(CHROME, args, { stdio: 'ignore' });
  const cleanup = () => { try { chrome.kill(); } catch (e) {} try { fs.rmSync(PROFILE, { recursive: true, force: true }); } catch (e) {} };
  try {
    let ver = null;
    for (let i = 0; i < 60; i++) {
      try { ver = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); break; } catch (e) { await sleep(250); }
    }
    if (!ver) throw new Error('Chrome 调试端口未就绪');
    const url = 'file:///' + PAGE.replace(/\\/g, '/') + '?record=1';
    const target = await (await fetch(`http://127.0.0.1:${PORT}/json/new?${encodeURIComponent('about:blank')}`, { method: 'PUT' })).json();
    const ws = new WebSocket(target.webSocketDebuggerUrl);
    let id = 0; const pending = new Map();
    ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: OUT });
    await send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: OUT }).catch(() => {});
    await send('Page.navigate', { url });
    const t0 = Date.now();
    let status = null;
    while (Date.now() - t0 < TIMEOUT) {
      await sleep(2000);
      const r = await send('Runtime.evaluate', { expression: 'JSON.stringify(window.__rec||null)', returnByValue: true });
      try { status = JSON.parse(r.result.result.value); } catch (e) {}
      if (status && status.done) break;
    }
    const last = JSON.stringify(status);
    fs.writeFileSync(path.join(OUT, 'record_status.json'), last, 'utf8');
    console.log('REC_STATUS ' + last);
  } catch (e) {
    console.error('REC_ERROR ' + (e && e.stack || e));
    process.exitCode = 1;
  } finally {
    cleanup();
  }
})();
