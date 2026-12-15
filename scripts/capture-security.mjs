import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir, readFile } from 'node:fs/promises';
import { chromium } from 'playwright';

const { before, after, snykVersion, scorecardRevision, nativeTarget } = JSON.parse(await readFile('docs/demo/security-results.json', 'utf8'));
for (const summary of [before, after]) {
  assert.ok(Number.isFinite(summary.score) && summary.score >= 0 && summary.score <= 10);
  for (const result of [summary.code, summary.python, summary.npm]) {
    assert.ok(Number.isInteger(result.issues) && result.issues >= 0);
  }
  assert.ok(summary.python.dependencies > 0 && summary.npm.dependencies > 0);
}
const rows = [
  ['Application code', 'Snyk Code · Python, JavaScript and Rust', before.code.issues, after.code.issues],
  ['Python dependencies', `requirements.txt · ${after.python.dependencies} dependencies on rescan`, before.python.issues, after.python.issues],
  ['npm tooling', `package-lock.json · ${after.npm.dependencies} development dependencies`, before.npm.issues, after.npm.issues],
  ['Native Rust dependencies', `Cargo SBOM · ${after.native.dependencies} dependencies · ${nativeTarget}`, '—', after.native.issues],
  ['App Security Score', 'Pinned scoring rules applied to all four scans', before.score.toFixed(1) + '/10', after.score.toFixed(1) + '/10'],
];
assert.ok(after.native.dependencies > 0 && Number.isInteger(after.native.issues) && after.native.issues >= 0);
const remaining = after.code.issues + after.python.issues + after.npm.issues + after.native.issues;
const status = remaining ? `${remaining} findings remain` : 'Zero findings across the scanned code and dependencies';
const footnote = `Distinct findings · Snyk CLI ${snykVersion} · app-security-score ${scorecardRevision.slice(0, 7)}`;

await mkdir('.capture', { recursive: true });
await mkdir('media', { recursive: true });
const frame = 'media/snyk-scan.png';
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1220, height: 900 } });
  await page.setContent(`<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 58px 68px; background: #122720; color: #e8ede5; font: 25px/1.45 system-ui; }
    header { color: #a9d9b6; font-weight: 650; }
    h1 { font: 700 52px/1.12 system-ui; margin: 12px 0 26px; letter-spacing: -1.5px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { text-align: left; padding: 14px 0; border-bottom: 1px solid #426257; }
    thead th { color: #a9d9b6; font-size: 21px; }
    tbody th { width: 66%; font-size: 25px; font-weight: 650; }
    td { width: 17%; font: 30px ui-monospace, Menlo, monospace; }
    small { display: block; color: #baccc2; font-size: 19px; font-weight: 400; }
    #status { color: #a9d9b6; font-weight: 650; margin: 25px 0 8px; }
    #footnote { color: #baccc2; font-size: 19px; margin: 0; }
  </style></head><body><header>Decision Ledger · Authenticated Snyk CLI results</header>
  <h1>Security scan and rescan</h1>
  <table><thead><tr><th scope="col">Scope</th><th scope="col">Before</th><th scope="col">After</th></tr></thead>
  <tbody></tbody></table><p id="status"></p><p id="footnote"></p></body></html>`);
  await page.evaluate(({ rows, status, footnote }) => {
    for (const [name, scope, before, after] of rows) {
      const row = document.querySelector('tbody').insertRow();
      const label = document.createElement('th');
      const detail = document.createElement('small');
      label.scope = 'row';
      label.textContent = name;
      detail.textContent = scope;
      label.append(detail);
      row.append(label);
      row.insertCell().textContent = before;
      row.insertCell().textContent = after;
    }
    document.querySelector('#status').textContent = status;
    document.querySelector('#footnote').textContent = footnote;
  }, { rows, status, footnote });
  await page.screenshot({ path: frame });
} finally {
  await browser.close();
}

execFileSync('ffmpeg', [
  '-v', 'error', '-y', '-loop', '1', '-framerate', '24', '-i', frame,
  '-t', '2', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuv420p', '.capture/snyk-results.webm',
]);
console.log(JSON.stringify({ before, after, frame }));
