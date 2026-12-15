import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright';

const url = process.env.DEMO_URL || 'http://127.0.0.1:8765';
const mode = process.argv[2] || 'project-demo';
assert.ok(['project-demo', '03-build-memory', 'design-only', 'add-support', 'empty-memory', 'after-restart'].includes(mode), 'Unknown demo recording mode.');
const empty = mode === 'empty-memory';
await mkdir('.capture', { recursive: true });
await mkdir('media/videos', { recursive: true });

const browser = await chromium.launch({ headless: true });
const viewport = { width: 1360, height: 900 };
const context = await browser.newContext({ viewport, recordVideo: { dir: '.capture', size: viewport } });
const page = await context.newPage();
const video = page.video();
const webm = '.capture/' + mode + '.webm';
const started = performance.now();
const failures = [];
page.on('pageerror', (error) => failures.push(error.message));

try {
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.getByText(empty ? 'Cognee memory empty' : 'Cognee memory ready', { exact: true }).waitFor();
  await page.getByRole('heading', { name: 'Why did we build it this way?' }).waitFor();
  if (mode === 'after-restart') await page.getByText('2 indexed', { exact: true }).waitFor();
  await page.waitForTimeout(850);
  if (mode === 'add-support') {
    await page.getByText('1 indexed', { exact: true }).waitFor();
    const ingestion = page.waitForResponse((response) => response.url().endsWith('/api/ingest'), { timeout: 240_000 });
    await page.locator('input[value="OPS-208"]').check();
    await page.getByRole('button', { name: 'Index selected sources' }).click();
    assert.equal((await ingestion).status(), 200);
    await page.getByText('2 indexed', { exact: true }).waitFor();
    console.log('Support source indexed at about ' + ((performance.now() - started) / 1000).toFixed(1) + 's.');
    await page.waitForTimeout(900);
  }
  await page.getByRole('button', { name: 'New conversation' }).click();
  const building = mode === '03-build-memory';
  const designOnly = mode === 'design-only';
  if (building) await page.getByRole('button', { name: 'Ask how Decision Ledger was built' }).click();

  const ask = page.waitForResponse((response) => response.url().endsWith('/api/ask'), { timeout: 120_000 });
  const askStarted = performance.now();
  await page.getByRole('button', { name: /Ask memory/ }).click();
  const response = await ask;
  assert.equal(response.status(), 200);
  assert.deepEqual(Object.keys(response.request().postDataJSON()), ['question']);
  const payload = await response.json();
  if (empty) {
    assert.equal(payload.state, 'no_evidence');
    assert.deepEqual(payload.claims, []);
    assert.deepEqual(payload.sources, []);
    await page.getByText('No supporting passage in memory. Load a source and try again.').waitFor();
  } else {
    assert.equal(payload.state, 'ready', payload.message);
    const expected = building ? 'BUILD-001' : designOnly ? 'DEC-014' : 'OPS-208';
    const sourceIds = payload.sources.map((source) => source.id);
    assert.ok(sourceIds.includes(expected), 'Expected graph source was absent.');
    const claims = payload.claims.map((claim) => claim.quote).join(' ');
    if (building) assert.match(claims, /01M9XJ35XNDA9AAZGXQCGT6EWV/);
    else if (designOnly) {
      assert.deepEqual(sourceIds, ['DEC-014']);
      assert.equal(payload.reconsideration_known, false);
      await page.getByText('Reconsideration condition unknown in the recalled sources.').waitFor();
    } else {
      assert.ok(sourceIds.includes('DEC-014'));
      assert.match(claims, /3 seconds/);
      assert.equal(payload.reconsideration_known, true);
    }

    await page.getByText('Evidence checked against Cognee.').waitFor();
    const recallMs = Math.round(performance.now() - askStarted);
    if (mode === 'after-restart') {
      assert.deepEqual(sourceIds.toSorted(), ['DEC-014', 'OPS-208']);
      const rejected = await context.request.post(url + '/api/ingest', { data: { source_ids: ['UNLISTED-001'] } });
      assert.equal(rejected.status(), 422);
      await writeFile('.capture/after-restart.json', JSON.stringify({ recallMs, sourceIds, rejectedSourceStatus: rejected.status() }));
      console.log('Recovered both citations in ' + (recallMs / 1000).toFixed(1) + 's. Unlisted source rejected with HTTP 422.');
    }
    await page.waitForTimeout(950);
    await page.getByRole('button', { name: expected, exact: true }).last().click();
    await page.locator('#source-' + expected + '[open]').waitFor();
  }
  assert.deepEqual(failures, []);
  await page.screenshot({ path: '.capture/' + mode + '.png' });
  await page.waitForTimeout(2200);
  await context.close();
  await video.saveAs(webm);
} finally {
  await browser.close();
}
if (mode === 'project-demo' || mode === '03-build-memory') {
  execFileSync('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y', '-i', webm,
    '-vf', 'fps=7,scale=1100:-1:flags=lanczos,split[v][p];[p]palettegen=max_colors=112[pal];[v][pal]paletteuse=dither=bayer:bayer_scale=3',
    '-loop', '0', 'media/videos/' + mode + '.gif',
  ]);
}
console.log('Captured ' + mode + ' from live Cognee recall.');
