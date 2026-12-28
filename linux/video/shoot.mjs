// SPDX-License-Identifier: AGPL-3.0-or-later
// Draws every state of a video with page.html in one headless Chrome and saves a picture of each.
//   node shoot.mjs <states.json> <folder> [picture numbers ...]
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const [, , statesFile, out, ...only] = process.argv, states = JSON.parse(fs.readFileSync(statesFile, 'utf8'));
fs.mkdirSync(out, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms)), profile = fs.mkdtempSync(path.join(path.dirname(statesFile), 'chrome-'));
const chrome = spawn('google-chrome', ['--headless=new', '--hide-scrollbars', '--window-size=1280,720', '--disable-component-update', '--disable-background-networking', '--no-first-run',
  '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
try {
  let port; for (let i = 0; i < 300 && !port; i++) { await sleep(100); try { port = fs.readFileSync(profile + '/DevToolsActivePort', 'utf8').split('\n')[0]; } catch { } }
  const tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === 'page');
  const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => { ws.onopen = r; });
  let k = 0; const waiting = {}; ws.onmessage = e => { const m = JSON.parse(e.data); waiting[m.id]?.(m); delete waiting[m.id]; };
  const cmd = (method, params = {}) => new Promise((ok, bad) => { waiting[++k] = m => m.error ? bad(new Error(JSON.stringify(m.error))) : ok(m.result); ws.send(JSON.stringify({ id: k, method, params })); });
  const run = async expression => { const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || 'error'); return r.result.value; };
  await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
  await cmd('Page.navigate', { url: pathToFileURL(path.join(import.meta.dirname, 'page.html')).href });
  for (let i = 0; i < 100 && !(await run('typeof draw === "function" && document.fonts.ready.then(() => true)').catch(() => false)); i++) await sleep(100);
  let bad = 0;
  for (const i of only.length ? only.map(Number) : states.keys()) {
    try { await run(`draw(${JSON.stringify(states[i])})`); } catch (e) { bad++; console.error(`picture ${i}: ${e.message.split('\n')[0]}`); }
    const r = await cmd('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(path.join(out, `p${String(i).padStart(4, '0')}.png`), Buffer.from(r.data, 'base64'));
  }
  ws.close(); process.exitCode = bad ? 1 : 0;
} finally { chrome.kill(); await sleep(400); fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); }
