// 验证 MP4：读元数据 + 指定秒抽帧截图。用法: node verify_video.js <mp4> <outDir> [t1,t2...]
const { spawn } = require('child_process'); const fs = require('fs'); const path = require('path'); const os = require('os');
const MP4 = path.resolve(process.argv[2]); const OUT = path.resolve(process.argv[3] || '.'); const TIMES = (process.argv[4] || '3,30').split(',');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'; const PORT = 9950 + Math.floor(Math.random() * 40);
const PROFILE = path.join(os.tmpdir(), 'wb_verify_' + Date.now()); const sleep = ms => new Promise(r => setTimeout(r, ms));
const PAGE = 'file:///' + path.join(__dirname, 'verify_video.html').replace(/\\/g, '/') + '?src=' + encodeURIComponent('file:///' + MP4.replace(/\\/g, '/'));
(async () => {
  const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=' + PORT, '--user-data-dir=' + PROFILE, '--window-size=1280,720', '--hide-scrollbars', '--allow-file-access-from-files', '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: 'ignore' });
  try {
    for (let i = 0; i < 60; i++) { try { await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); break; } catch (e) { await sleep(200); } }
    const tgt = await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' })).json();
    const ws = new WebSocket(tgt.webSocketDebuggerUrl); let id = 0; const pend = new Map();
    ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    const send = (method, params = {}) => new Promise(res => { const i = ++id; pend.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
    const ev = async (expression, awaitPromise) => { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: !!awaitPromise }); return r.result && r.result.result ? r.result.result.value : r; };
    await send('Page.enable'); await send('Runtime.enable'); await send('Page.navigate', { url: PAGE });
    for (let i = 0; i < 40; i++) { await sleep(300); const v = await ev('JSON.stringify(window.__v||{})'); if (v && v.indexOf('"ready":true') >= 0) { console.log('META', v); break; } if (i === 39) console.log('META_TIMEOUT', v); }
    for (const t of TIMES) {
      await ev(`window.seek(${t})`, true); await sleep(400);
      const d = await ev(`document.getElementById('c').toDataURL('image/png')`);
      const f = path.join(OUT, `mp4_frame_${String(t).padStart(3, '0')}s.png`); fs.writeFileSync(f, Buffer.from(String(d).split(',')[1], 'base64')); console.log('frame', f);
    }
  } catch (e) { console.error('ERR', e); } finally { try { chrome.kill(); } catch (e) {} try { fs.rmSync(PROFILE, { recursive: true, force: true }); } catch (e) {} }
})();
