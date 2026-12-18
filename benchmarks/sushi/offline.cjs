const { chromium } = require('../../.local-test/browser/node_modules/playwright-core');
const { pathToFileURL } = require('node:url');
const fs = require('node:fs/promises');
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ offline: true, viewport: {width: 1440, height: 980} });
    const errors = [], external = [];
    const url = pathToFileURL(process.argv[2]).href;
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    await page.route('**/*', route => {
      const u = route.request().url();
      if (u === url || u.startsWith('data:')) return route.continue();
      external.push(u);
      return route.abort();
    });
    await page.goto(url);
    await page.waitForTimeout(1200);
    const tables = await page.locator('table').evaluateAll(nodes =>
      nodes.map(t => Array.from(t.rows, r => Array.from(r.cells, c => c.innerText.trim()))));
    await fs.writeFile('.local-test/rendered.json', JSON.stringify({
      errors, external, tables, body: await page.locator('body').innerText()
    }, null, 2));
    await page.screenshot({path: '.local-test/report.png', fullPage: true});
    await page.locator('#matrixTable tr[data-cat]').first().click({timeout:3000});
    await page.locator('#monthlyChart .bar').first().click({timeout:3000});
    console.log(await page.locator('#filterInfo').innerText());
    if (await page.locator('#matrixTable tr.is-dim').count() !== 15 ||
        !await page.locator('#matrixTable .is-active-month').count()) errors.push('Highlight failed');
    await page.locator('#resetFilter').click({timeout:3000});
    if (await page.locator('#filterInfo').innerText() !== 'Bez filtru') errors.push('Reset failed');
    console.log({errors, external, tableRows: tables.map(t => t.length)});
    if (errors.length || external.length) process.exitCode = 1;
  } finally { await browser.close(); }
})();
