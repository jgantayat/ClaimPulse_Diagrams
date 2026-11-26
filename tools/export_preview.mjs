#!/usr/bin/env node
// Exports a static SVG preview from an Archify HTML diagram using the viewer's own
// export menu (the same output as Export → SVG light/dark in the browser).
//
// Usage: node tools/export_preview.mjs <diagram.html> <preview.svg> [light|dark]
//
// Needs Node 22+ (global WebSocket) and Google Chrome or Chromium; set CHROME to override the path.
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [input, output, theme = 'light'] = process.argv.slice(2);
if (!input || !output || !['light', 'dark'].includes(theme)) {
  console.error('Usage: node tools/export_preview.mjs <diagram.html> <preview.svg> [light|dark]');
  process.exit(2);
}

const chromePath = process.env.CHROME || ({
  darwin: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
}[process.platform] ?? 'google-chrome');

const profile = mkdtempSync(join(tmpdir(), 'claimpulse-export-'));
const chrome = spawn(chromePath, [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--window-size=1440,1000', 'about:blank',
], { stdio: ['ignore', 'ignore', 'pipe'] });

async function cleanup() {
  const exited = new Promise((r) => (chrome.exitCode !== null ? r() : chrome.once('exit', r)));
  chrome.kill();
  await exited;
  rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
}

const wsUrl = await new Promise((resolveUrl, reject) => {
  let buf = '';
  const timer = setTimeout(() => reject(new Error('Chrome did not start')), 20000);
  chrome.stderr.on('data', (chunk) => {
    buf += chunk;
    const m = buf.match(/DevTools listening on (ws:\/\/\S+)/);
    if (m) { clearTimeout(timer); resolveUrl(m[1]); }
  });
  chrome.on('exit', (code) => reject(new Error(`Chrome exited (${code})`)));
});

const port = new URL(wsUrl).port;
const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const page = targets.find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r, { once: true }));

let nextId = 1;
const pending = new Map();
const listeners = [];
ws.addEventListener('message', (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { ok, fail } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? fail(new Error(msg.error.message)) : ok(msg.result);
  } else if (msg.method) {
    listeners.forEach((fn) => fn(msg));
  }
});
const send = (method, params = {}) => new Promise((ok, fail) => {
  const id = nextId++;
  pending.set(id, { ok, fail });
  ws.send(JSON.stringify({ id, method, params }));
});

try {
  await send('Page.enable');
  const loaded = new Promise((r) => listeners.push((m) => m.method === 'Page.loadEventFired' && r()));
  await send('Page.navigate', { url: pathToFileURL(resolve(input)).href });
  await loaded;

  // Capture the blob the viewer hands to its download link instead of saving a file.
  const expression = `new Promise((resolve, reject) => {
    const original = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () {
      if (this.href.startsWith('blob:')) {
        HTMLAnchorElement.prototype.click = original;
        fetch(this.href).then((r) => r.text()).then(resolve, reject);
        return;
      }
      return original.call(this);
    };
    const button = document.querySelector('.export-menu button[data-format="svg-${theme}"]');
    if (!button) return reject(new Error('No svg-${theme} export button in this diagram'));
    button.click();
    setTimeout(() => reject(new Error('Export timed out')), 30000);
  })`;
  const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
  if (!result.value?.startsWith('<')) throw new Error('Export did not return SVG markup');
  writeFileSync(output, result.value);
  console.log(`${output} (${result.value.length} bytes)`);
} finally {
  ws.close();
  await cleanup();
}
