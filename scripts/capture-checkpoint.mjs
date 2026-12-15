import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright';

const checkpoint = '01M9XJ35XNDA9AAZGXQCGT6EWV';
const args = ['checkpoint', 'explain', checkpoint, '--repo', 'gh/cfireborn/decision-ledger'];
const output = execFileSync('entire', args, { encoding: 'utf8' });
const lines = output.split('\n');
const heading = lines.find((line) => line.includes('Checkpoint ' + checkpoint));
const commit = lines.find((line) => /commits\s+afd0cb8\b/.test(line));
const prompt = lines.find((line) => line.startsWith('[User]') && line.includes('OPS-028'));
assert.ok(heading && commit && prompt, 'The expected published decision checkpoint was not returned.');
const excerpt = prompt.split('Baseline be6bec0')[1]?.split(' A link to the issue')[0];
assert.ok(excerpt, 'The checkpoint excerpt was not returned.');

await mkdir('.capture', { recursive: true });
const frame = '.capture/entire-checkpoint.png';
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  await page.setContent(`<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 57px 68px; background: #122720; color: #e8ede5;
      font: 23px/1.55 ui-monospace, Menlo, monospace; }
    header { color: #a9d9b6; font: 650 29px/1.2 system-ui; margin-bottom: 35px; }
    pre { font: inherit; margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
    #command { padding: 22px 24px; background: #213c32; border-radius: 12px; color: #f5faf4; }
    #metadata { margin-top: 34px; color: #a9d9b6; }
    h1 { margin: 42px 0 12px; font: 650 25px/1.2 system-ui; }
  </style></head><body><header>Entire CLI · published checkpoint</header>
  <pre id="command"></pre><pre id="metadata"></pre>
  <h1>Scoped transcript excerpt</h1><pre id="excerpt"></pre></body></html>`);
  await page.locator('#command').evaluate((el, text) => { el.textContent = text; }, '$ entire ' + args.join(' '));
  await page.locator('#metadata').evaluate((el, text) => { el.textContent = text; }, heading.trim() + '\n' + commit.trim());
  await page.locator('#excerpt').evaluate((el, text) => { el.textContent = text; }, '[User] … Baseline be6bec0' + excerpt);
  await page.screenshot({ path: frame });
} finally {
  await browser.close();
}

execFileSync('ffmpeg', [
  '-v', 'error', '-y', '-loop', '1', '-framerate', '24', '-i', frame,
  '-t', '2', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuv420p', '.capture/entire-checkpoint.webm',
]);
console.log('Captured the actual published Entire checkpoint and its scoped decision excerpt.');
