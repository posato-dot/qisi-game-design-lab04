// 模拟一次真实闯关（薄弱点 KP3 / KP8 首次答错），把游戏内学习档案导出为 JSON，供 build.py --learner 使用（加分 C 学习闭环）。
// 用法: node make_learner.js <game.html> <out.json>
const { spawn } = require('child_process');
const fs = require('fs'); const path = require('path'); const os = require('os');
const PAGE = path.resolve(process.argv[2]); const OUT = path.resolve(process.argv[3]);
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9780 + Math.floor(Math.random() * 150);
const PROFILE = path.join(os.tmpdir(), 'wb_learner_profile_' + Date.now());
const WEAK = ['KP3', 'KP8'];
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=' + PORT, '--user-data-dir=' + PROFILE,
    '--window-size=1000,800', '--hide-scrollbars', '--no-first-run', '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: 'ignore' });
  const cleanup = () => { try { chrome.kill(); } catch (e) {} try { fs.rmSync(PROFILE, { recursive: true, force: true }); } catch (e) {} };
  try {
    for (let i = 0; i < 60; i++) { try { await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); break; } catch (e) { await sleep(200); } }
    const tgt = await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' })).json();
    const ws = new WebSocket(tgt.webSocketDebuggerUrl); let id = 0; const pend = new Map();
    ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    const send = (method, params = {}) => new Promise(res => { const i = ++id; pend.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
    const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }); return r.result && r.result.result ? r.result.result.value : undefined; };
    const waitFor = async (cond, timeout, step) => { const t0 = Date.now(); while (Date.now() - t0 < timeout) { if (await ev(cond)) return true; await sleep(step || 80); } return false; };
    await send('Page.enable'); await send('Runtime.enable');
    await send('Page.navigate', { url: 'file:///' + PAGE.replace(/\\/g, '/') });
    await waitFor(`!!window.__game`, 8000, 150);
    await ev(`document.querySelector('#btnAdventure').click()`); await sleep(700);
    // 调参台调到刚好
    await ev(`__game.teleport(__game.L.tuneX-4)`); await sleep(350);
    await ev(`document.querySelector('#tunePlus').click()`); await sleep(120);
    await ev(`document.querySelector('#tunePlus').click()`); await sleep(150);
    await ev(`document.querySelector('#tuneOk').click()`); await sleep(250);
    const wrongLog = [];
    for (let lv = 0; lv < 3; lv++) {
      for (let guard = 0; guard < 10; guard++) {
        const left = await ev(`__game.L.gates.filter(g=>!g.open).length`);
        if (!left) break;
        const gx = await ev(`__game.L.gates.filter(g=>!g.open)[0].x`);
        await ev(`__game.teleport(${gx}-70)`); await sleep(100);
        await ev(`__game.keys.right=true`);
        const opened = await waitFor(`__game.state==='quiz'`, 1800, 60);
        await ev(`__game.keys.right=false`); await sleep(120);
        if (!opened) { console.log('gate not opened lv', lv); break; }
        const kp = await ev(`__game.quizGate.q.kp.id`);
        const qid = await ev(`__game.quizGate.q.id`);
        if (WEAK.includes(kp)) {
          await ev(`(()=>{ const g=__game.quizGate; const w=[...document.querySelectorAll('#ov .opt')].find(b=>+b.dataset.i!==g.q.answer); w.click(); })()`);
          await sleep(200); wrongLog.push(qid + ':' + kp);
        }
        await ev(`__game.pickRight()`); await sleep(280);
        await ev(`__game.next()`); await sleep(320);
      }
      await ev(`__game.teleport(__game.L.finish-40)`); await ev(`__game.keys.right=true`);
      await waitFor(`__game.state==='levelclear'`, 2000, 80); await ev(`__game.keys.right=false`); await sleep(180);
      await ev(`document.querySelector('#nextLv').click()`); await sleep(700);
    }
    await sleep(400);
    const raw = await ev(`localStorage.getItem('qisi_learner_v1')`);
    const prof = JSON.parse(raw);
    prof.exportedFrom = '横板2D知识闯关.html（模拟闯关：KP3/KP8 首次答错后重选）';
    prof.exportedAt = new Date().toISOString().slice(0, 19);
    fs.mkdirSync(path.dirname(OUT), { recursive: true });
    fs.writeFileSync(OUT, JSON.stringify(prof, null, 2), 'utf8');
    console.log('LEARNER OK wrongFirst=' + JSON.stringify(wrongLog));
    console.log('perKP=' + JSON.stringify(prof.perKP));
  } catch (e) { console.error('LEARNER_ERR', e && e.stack || e); process.exitCode = 1; }
  finally { cleanup(); }
})();
