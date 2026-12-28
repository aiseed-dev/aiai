// SPDX-License-Identifier: AGPL-3.0-or-later
// Draws the frames of a 3D video, several Chromes side by side.
//   node shoot3d.mjs <movie.json> <folder> <how many Chromes> [second second ...]    (only those seconds, as s*.jpg)
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const [, , file, out, many, ...only] = process.argv, movie = JSON.parse(fs.readFileSync(file, 'utf8')), FPS = 30;
fs.mkdirSync(out, { recursive: true });
const frames = only.length ? only.map(s => Math.round(s * FPS)) : [...Array(Math.round(movie.total * FPS)).keys()], sleep = ms => new Promise(r => setTimeout(r, ms));
let next = 0;
async function worker() {
  const profile = fs.mkdtempSync(path.join(path.dirname(file), 'chrome-'));
  const chrome = spawn('google-chrome', ['--headless=new', '--hide-scrollbars', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--window-size=1280,720', '--allow-file-access-from-files', '--disable-component-update',
    '--disable-background-networking', '--no-first-run', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
  try {
    let port; for (let i = 0; i < 300 && !port; i++) { await sleep(100); try { port = fs.readFileSync(profile + '/DevToolsActivePort', 'utf8').split('\n')[0]; } catch { } }
    const ws = new WebSocket((await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === 'page').webSocketDebuggerUrl); await new Promise(r => { ws.onopen = r; });
    let k = 0; const waiting = {}; ws.onmessage = e => { const m = JSON.parse(e.data); waiting[m.id]?.(m); delete waiting[m.id]; };
    const cmd = (method, params = {}) => new Promise((ok, bad) => { waiting[++k] = m => m.error ? bad(new Error(JSON.stringify(m.error))) : ok(m.result); ws.send(JSON.stringify({ id: k, method, params })); });
    const run = async expression => { const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
    await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
    await cmd('Page.navigate', { url: pathToFileURL(path.join(import.meta.dirname, 'scene.html')).href });
    for (let i = 0; i < 150 && !(await run('document.readyState === "complete"').catch(() => false)); i++) await sleep(100);
    await run(`window.MOVIE = ${JSON.stringify(movie)}; typeof FRAME === "function" && typeof READY !== "undefined" || (() => { throw new Error("scene.js did not load") })()`);
    while (next < frames.length) {
      const i = frames[next++]; await run(`FRAME(${i / FPS})`);
      const r = await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 94 }); fs.writeFileSync(path.join(out, `${only.length ? 's' : 'f'}${String(i).padStart(5, '0')}.jpg`), Buffer.from(r.data, 'base64'));
    }
    ws.close();
  } finally { chrome.kill(); await sleep(400); fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); }
}
const t0 = Date.now(), done = await Promise.allSettled(Array.from({ length: Math.min(+many, frames.length) }, worker));
for (const d of done) if (d.reason) { console.error(String(d.reason.stack || d.reason).slice(0, 900)); process.exitCode = 1; }
console.log(frames.length, 'frames', ((Date.now() - t0) / 1000).toFixed(1), 's');
