import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright';

const report = 'https://snyk.io/test/github/cfireborn/decision-ledger/main?targetFile=package.json';
const bandit = execFileSync('bandit', ['-r', 'decision_ledger'], { encoding: 'utf8' });
await mkdir('.capture', { recursive: true });
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1100, height: 680 } });
  const response = await page.goto(report, { waitUntil: 'domcontentloaded' });
  assert.ok(response?.ok(), 'Snyk did not return a public test report.');
  await page.getByRole('heading', { name: 'No known vulnerabilities found', exact: true }).waitFor();
  await page.waitForLoadState('load');
  await page.getByRole('img', { name: 'Spinner', exact: true }).waitFor({ state: 'hidden' });
  await page.screenshot({ path: '.capture/snyk-results.png', clip: { x: 0, y: 0, width: 1100, height: 640 } });

  await page.setViewportSize({ width: 1360, height: 900 });
  await page.setContent(`<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
    body { margin: 0; padding: 58px 70px; background: #122720; color: #e8ede5;
      font: 26px/1.55 ui-monospace, Menlo, monospace; }
    h1 { color: #a9d9b6; font: 650 31px system-ui; margin: 0 0 24px; }
    pre { font: inherit; white-space: pre-wrap; margin: 0; }
    #command { background: #213c32; padding: 20px 24px; border-radius: 12px; margin-bottom: 30px; }
  </style></head><body><h1>Bandit · Python source scan</h1>
  <pre id="command">$ bandit -r decision_ledger</pre><pre id="summary"></pre></body></html>`);
  const summary = bandit.match(/Test results:\s*(.+)\s+Code scanned:\s*(Total lines of code: \d+)/);
  assert.ok(summary, 'Bandit did not return the expected summary.');
  await page.locator('#summary').evaluate((el, text) => { el.textContent = text; },
    `Test results\n${summary[1]}\n\nCode scanned\n${summary[2]}`);
  await page.screenshot({ path: '.capture/bandit-results.png' });
} finally {
  await browser.close();
}

for (const name of ['snyk-results', 'bandit-results']) {
  execFileSync('ffmpeg', [
    '-v', 'error', '-y', '-loop', '1', '-framerate', '24', '-i', `.capture/${name}.png`,
    '-t', '2', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuv420p', `.capture/${name}.webm`,
  ]);
}
console.log('Captured Snyk’s public npm report and Bandit’s local Python scan.');
