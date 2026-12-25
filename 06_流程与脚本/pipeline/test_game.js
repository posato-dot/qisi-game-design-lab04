// 自动化通关 + 教学机制验证 + 截图（Node 22 内置 WebSocket，CDP）。用法: node test_game.js <game.html> <outDir>
const { spawn } = require('child_process');
const fs = require('fs'); const path = require('path'); const os = require('os');
const PAGE = path.resolve(process.argv[2]); const OUT = path.resolve(process.argv[3] || '.');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9700 + Math.floor(Math.random() * 200);
const PROFILE = path.join(os.tmpdir(), 'wb_game_profile_' + Date.now());
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=' + PORT, '--user-data-dir=' + PROFILE,
    '--window-size=1100,820', '--hide-scrollbars', '--no-first-run', '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: 'ignore' });
  const cleanup = () => { try { chrome.kill(); } catch (e) {} try { fs.rmSync(PROFILE, { recursive: true, force: true }); } catch (e) {} };
  const errors = [];
  const results = [];
  const ok = (name, cond, detail) => { results.push({ name, pass: !!cond, detail }); console.log((cond ? 'PASS ' : 'FAIL ') + name + (detail ? ' :: ' + detail : '')); };
  try {
    for (let i = 0; i < 60; i++) { try { await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json(); break; } catch (e) { await sleep(200); } }
    const tgt = await (await fetch(`http://127.0.0.1:${PORT}/json/new?${encodeURIComponent('about:blank')}`, { method: 'PUT' })).json();
    const ws = new WebSocket(tgt.webSocketDebuggerUrl); let id = 0; const pend = new Map();
    ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') { errors.push((m.params.exceptionDetails.exception && m.params.exceptionDetails.exception.description || m.params.exceptionDetails.text || '').slice(0, 300)); } else if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') { errors.push(m.params.entry.text); } };
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    const send = (method, params = {}) => new Promise(res => { const i = ++id; pend.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
    const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result && r.result.exceptionDetails) errors.push('EVAL: ' + (r.result.exceptionDetails.exception && r.result.exceptionDetails.exception.description || r.result.exceptionDetails.text).slice(0, 200) + ' :: ' + expr.slice(0, 90)); return r.result && r.result.result ? r.result.result.value : undefined; };
    const shot = async (name) => { const r = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(OUT, name), Buffer.from(r.result.data, 'base64')); };
    const waitFor = async (expr, timeout = 2500, step = 100) => { const t0 = Date.now(); while (Date.now() - t0 < timeout) { if (await ev(expr)) return true; await sleep(step); } return false; };
    const key = async (code, down) => { await ev(`window.dispatchEvent(new KeyboardEvent(${down ? "'keydown'" : "'keyup'"}, {code:${JSON.stringify(code)}}))`); };
    const J = async s => JSON.parse(await ev(`JSON.stringify(${s})`));
    await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1100, height: 760, deviceScaleFactor: 1, mobile: false });
    await send('Page.navigate', { url: 'file:///' + PAGE.replace(/\\/g, '/') });
    await sleep(1400);

    // 0) 主菜单
    await shot('g2_00_menu.png');
    let s0 = await J(`({state:__game.state, btns:[!!document.querySelector('#btnAdventure'),!!document.querySelector('#btnRush')]})`);
    ok('menu', s0.state === 'menu' && s0.btns[0] && s0.btns[1], JSON.stringify(s0));
    await ev(`document.querySelector('#btnAdventure').click()`); await sleep(700);
    await shot('g2_01_start.png');
    ok('adventure start', (await ev('__game.state')) === 'playing' && (await ev('__game.L.idx')) === 0, await ev('__game.L.name'));

    // 1) 调参台：默认太低 → 调到刚好 → 确认
    await ev(`__game.teleport(__game.L.tuneX-4)`); await sleep(400);
    let b0 = await J(`({state:__game.state, idx:__game.tuneIdx, okDisabled:document.querySelector('#tuneOk').disabled, msg:document.querySelector('#tuneMsg').textContent.slice(0,30)})`);
    await shot('g2_02_bench_low.png');
    ok('bench opens (too low)', b0.state === 'bench' && b0.idx === 0 && b0.okDisabled === true, JSON.stringify(b0));
    await ev(`document.querySelector('#tunePlus').click()`); await sleep(150);
    await ev(`document.querySelector('#tunePlus').click()`); await sleep(200);
    let b1 = await J(`({idx:__game.tuneIdx, okDisabled:document.querySelector('#tuneOk').disabled, msg:document.querySelector('#tuneMsg').textContent.slice(0,34)})`);
    await shot('g2_03_bench_ok.png');
    ok('bench tuned to just right', b1.idx === 2 && b1.okDisabled === false, JSON.stringify(b1));
    await ev(`document.querySelector('#tuneOk').click()`); await sleep(350);
    ok('tune locked', (await ev('__game.state')) === 'playing' && (await ev('__game.L.tuned')) === true && (await ev('__game.tuneIdx')) === 2, await ev('__game.coachText'));

    // 2) 爬 128px 台阶：真实按住跳跃 + 右
    await ev(`__game.teleport(400)`); await sleep(150);
    await ev(`__game.keys.right=true; __game.jump(true);`); await sleep(640);
    await ev(`__game.keys.right=false; __game.jump(false);`); await sleep(350);
    let p1 = await J(`({x:Math.round(__game.P.x), y:Math.round(__game.P.y), g:__game.P.onGround})`);
    await shot('g2_04_block.png');
    ok('tuned jump climbs 128px block', p1.y <= 244 && p1.y >= 240 && p1.g, JSON.stringify(p1));

    // 3) 第 1 道闸门 Q05（答错→提示→答对）
    const openGate = async (gi) => {
      const gx = await ev(`__game.L.gates.filter(g=>!g.open)[${gi}].x`);
      await ev(`__game.teleport(${gx}-70)`); await sleep(120);
      await ev(`__game.keys.right=true`);
      const opened = await waitFor(`__game.state==='quiz'`, 1600, 80);
      await ev(`__game.keys.right=false`); await sleep(150);
      return opened;
    };
    const answerGate = async (withWrong) => {
      if (withWrong) {
        await ev(`(()=>{ const g=__game.quizGate; const w=[...document.querySelectorAll('#ov .opt')].find(b=>+b.dataset.i!==g.q.answer); w.click(); })()`); await sleep(220);
      }
      await ev(`__game.pickRight()`); await sleep(320);
      const st = await J(`({fb:document.querySelector('#fb').textContent.slice(0,22), hasNext:!!document.querySelector('#nextBtn')})`);
      if (!withWrong) await shot('g2_05_quiz_right.png');
      await ev(`__game.next()`); await sleep(350);
      return st;
    };
    ok('gate Q05 opens', await openGate(0), await ev('__game.state'));
    let q1 = await answerGate(true);
    ok('gate Q05 answered + feedback', q1.hasNext && q1.fb.length > 3, JSON.stringify(q1));

    // 4) 土狼时间：走出平台触发时停 → 放大特写 → 按跳成功
    await ev(`__game.teleport(__game.L.coyoteX-70)`); await sleep(120);
    await ev(`__game.keys.right=true`);
    const taughtCoyote = await waitFor(`__game.state==='teach_coyote'`, 1800, 60);
    await sleep(150); await ev(`__game.keys.right=false`);
    await shot('g2_06_coyote_teach.png');
    ok('coyote teach freeze triggers', taughtCoyote, JSON.stringify(await J(`({state:__game.state, x:Math.round(__game.P.x), y:Math.round(__game.P.y), coyote:__game.P.coyote})`)));
    await ev(`__game.coyoteJump()`); await sleep(260);
    await shot('g2_07_coyote_jump.png');
    await sleep(1900);
    let p2 = await J(`({x:Math.round(__game.P.x), y:Math.round(__game.P.y), g:__game.P.onGround, state:__game.state, taught:__game.taught.coyote, score:__game.score})`);
    ok('coyote jump lands across pit', p2.x > 1260 && p2.g && p2.taught === true, JSON.stringify(p2));

    // 5) 闸门 Q07
    ok('gate Q07 opens', await openGate(0), await ev('__game.state'));
    await answerGate(false);

    // 6) 跳跃缓冲：真实跳跃，落地前提前按跳
    await ev(`__game.teleport(1500)`); await sleep(150);
    await ev(`__game.keys.right=true; __game.jump(true);`); await sleep(500);
    await ev(`__game.jump(false)`); await sleep(100);
    await ev(`__game.jump(true)`); await sleep(140);
    await ev(`__game.jump(false)`);
    const buffered = await waitFor(`__game.taught.buffer===true`, 1500, 60);
    await ev(`__game.keys.right=false`); await sleep(120);
    await shot('g2_08_buffer.png');
    ok('jump buffer triggers auto jump', buffered, JSON.stringify(await J(`({taught:__game.taught.buffer, coach:__game.coachText, score:__game.score, x:Math.round(__game.P.x), y:Math.round(__game.P.y)})`)));

    // 7) 闸门 Q09
    ok('gate Q09 opens', await openGate(0), await ev('__game.state'));
    await answerGate(false);

    // 8) 即时反馈：吃第一颗星
    await ev(`__game.teleport(2000)`); await sleep(100);
    await ev(`__game.keys.right=true`); await sleep(900); await ev(`__game.keys.right=false`); await sleep(150);
    let fb0 = await J(`({taught:__game.taught.feedback, stars:document.querySelector('#starCount').textContent, coach:__game.coachText.slice(0,26)})`);
    await shot('g2_09_feedback.png');
    ok('instant feedback tutorial', fb0.taught === true, JSON.stringify(fb0));

    // 9) 闸门 Q11 + 过关
    ok('gate Q11 opens', await openGate(0), await ev('__game.state'));
    await answerGate(false);
    await ev(`__game.teleport(__game.L.finish-40)`); await ev(`__game.keys.right=true`);
    await waitFor(`__game.state==='levelclear'`, 1800, 80); await ev(`__game.keys.right=false`); await sleep(200);
    await shot('g2_10_levelclear.png');
    ok('level 1 clear', (await ev('__game.state')) === 'levelclear', await ev('document.querySelector(".qtitle").textContent'));
    await ev(`document.querySelector('#nextLv').click()`); await sleep(750);
    ok('enter level 2', (await ev('__game.levelIdx')) === 1 && (await ev('__game.state')) === 'playing', await ev('__game.L.name'));

    // 10) 第 2 关：连摔 2 次 → 心流调节
    await ev(`__game.forceHurt()`); await sleep(250); await ev(`__game.forceHurt()`); await sleep(400);
    let as0 = await J(`({assist:__game.L.assist, hearts:document.querySelector('#hearts').textContent, coach:__game.coachText.slice(0,30)})`);
    await shot('g2_11_assist.png');
    ok('flow adaptive assist', as0.assist === true && as0.hearts === '♥♥♥', JSON.stringify(as0));

    // 11) 第 2 关 4 道闸门 + 过关
    for (let k = 0; k < 4; k++) {
      const opened = await openGate(0);
      if (!opened) { ok('L2 gate ' + k + ' opens', false, await ev('__game.state')); break; }
      await answerGate(false);
    }
    await ev(`__game.teleport(__game.L.finish-40)`); await ev(`__game.keys.right=true`);
    await waitFor(`__game.state==='levelclear'`, 1800, 80); await ev(`__game.keys.right=false`); await sleep(200);
    ok('level 2 clear', (await ev('__game.state')) === 'levelclear', await ev('document.querySelector(".qtitle").textContent'));
    await ev(`document.querySelector('#nextLv').click()`); await sleep(750);
    ok('enter level 3', (await ev('__game.levelIdx')) === 2 && (await ev('__game.state')) === 'playing', await ev('__game.L.name'));

    // 12) 第 3 关：三枚徽章 + 4 道闸门 + 结局
    for (let b = 0; b < 3; b++) {
      const bd = await J(`__game.L.badges[${b}]`);
      await ev(`__game.teleport(${bd.x - 13}, ${bd.y - 17})`); await sleep(280);
      if (b === 0) await shot('g2_12_badge.png');
    }
    ok('three badges collected', (await ev('Object.keys(__game.badges).length')) === 3, JSON.stringify(await J('__game.badges')));
    for (let k = 0; k < 4; k++) {
      const opened = await openGate(0);
      if (!opened) { ok('L3 gate ' + k + ' opens', false, await ev('__game.state')); break; }
      await answerGate(false);
    }
    await ev(`__game.teleport(__game.L.finish-40)`); await ev(`__game.keys.right=true`);
    await waitFor(`__game.state==='levelclear'`, 1800, 80); await ev(`__game.keys.right=false`); await sleep(200);
    await ev(`document.querySelector('#nextLv').click()`); await sleep(500);
    await shot('g2_13_ending.png');
    let end0 = await J(`({state:__game.state, title:document.querySelector('.qtitle').textContent, weak:JSON.parse(localStorage.getItem('qisi_learner_v1')||'{}').perKP})`);
    ok('ending + learner profile saved', end0.state === 'ending' && end0.weak && Object.keys(end0.weak).length === 12, JSON.stringify({ title: end0.title, kps: Object.keys(end0.weak || {}).length }));

    // 13) 速答模式
    await ev(`document.querySelector('#toMenu').click()`); await sleep(450);
    await ev(`document.querySelector('#btnRush').click()`); await sleep(500);
    await shot('g2_14_rush.png');
    let r0 = await J(`({state:__game.state, total:__game.rush.order.length, q:__game.rush.order[0].id})`);
    ok('rush mode starts', r0.state === 'rush' && r0.total === 24, JSON.stringify(r0));
    for (let k = 0; k < 4; k++) {
      const ans = await ev(`__game.rush.order[__game.rush.i].answer`);
      await ev(`document.querySelector('#ov .opt[data-i="${ans}"]').click()`); await sleep(1080);
    }
    let r1 = await J(`({i:__game.rush.i, correct:__game.rush.correct, score:__game.score})`);
    ok('rush answers advance', r1.i >= 4 && r1.correct === 4, JSON.stringify(r1));
    await ev(`__game.finishRush()`); await sleep(350);
    await shot('g2_15_rush_end.png');
    let r2 = await J(`({state:__game.state, title:document.querySelector('.qtitle').textContent})`);
    ok('rush summary', r2.state === 'rushEnd' && /正确率/.test(r2.title), JSON.stringify(r2));

    // 14) 440px 移动端
    await send('Emulation.setDeviceMetricsOverride', { width: 440, height: 800, deviceScaleFactor: 1, mobile: true });
    await send('Page.navigate', { url: 'file:///' + PAGE.replace(/\\/g, '/') }); await sleep(1200);
    await shot('g2_16_440_menu.png');
    await ev(`document.querySelector('#btnAdventure').click()`); await sleep(700);
    const gx0 = await ev(`__game.L.gates[0].x`);
    await ev(`__game.teleport(${gx0}-40)`); await sleep(150);
    await ev(`__game.keys.right=true`); const mq = await waitFor(`__game.state==='quiz'`, 1500, 80); await ev(`__game.keys.right=false`); await sleep(200);
    await shot('g2_17_440_quiz.png');
    let m0 = await J(`({iw:innerWidth, sw:document.documentElement.scrollWidth, cw:Math.round(document.querySelector('canvas').getBoundingClientRect().width), btn:Math.round(document.querySelector('#btnJ').getBoundingClientRect().width), state:__game.state, quiz:${mq}})`);
    ok('440px layout & quiz', m0.iw === 440 && m0.sw === 440 && m0.state === 'quiz' && m0.btn >= 44, JSON.stringify(m0));

    console.log('ERRORS(' + errors.length + '):', JSON.stringify(errors.slice(0, 8)));
    console.log('SUMMARY pass=' + results.filter(r => r.pass).length + ' fail=' + results.filter(r => !r.pass).length);
    fs.writeFileSync(path.join(OUT, 'test_game_report.json'), JSON.stringify({ results, errors, at: new Date().toISOString() }, null, 2), 'utf8');
    if (results.some(r => !r.pass) || errors.length) process.exitCode = 1;
  } catch (e) { console.error('TEST_ERR', e && e.stack || e); process.exitCode = 1; }
  finally { cleanup(); }
})();
