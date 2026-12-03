// Browser regression checks for the fixed chat shell. Requires the local FastAPI server.
const { chromium } = require('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');

(async () => {
  const browser = await chromium.launch({ headless: true, channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://127.0.0.1:8000');
    await page.getByRole('heading', { name: 'What would you like to understand today?' }).waitFor();
    await page.evaluate(() => document.fonts.ready);
    const bounds = () => page.evaluate(() => ({
      header: document.querySelector('.topbar').getBoundingClientRect().top,
      composer: document.querySelector('.composer-area').getBoundingClientRect().top,
      pageHeight: document.documentElement.scrollHeight,
      pageWidth: document.documentElement.scrollWidth,
      height: innerHeight,
      width: innerWidth,
      pageScroll: scrollY,
      chatScroll: document.querySelector('.conversation-scroll').scrollTop,
      font: getComputedStyle(document.body).fontFamily,
    }));
    assert.match((await bounds()).font, /Inter/);
    fs.mkdirSync('tmp/ui-redesign', { recursive: true });
    await page.screenshot({ path: 'tmp/ui-redesign/light.png' });

    for (let i = 0; i < 8; i++) {
      await page.getByLabel('Ask an intellectual property question').fill(`What are the latest patent fees? Scroll test ${i + 1}.`);
      await page.getByRole('button', { name: 'Send question', exact: true }).click();
      await page.locator('.turn').nth(i).getByText('This question is outside the checked POC coverage.', { exact: true }).waitFor();
    }
    const before = await bounds();
    await page.getByRole('region', { name: 'Conversation', exact: true }).hover();
    await page.mouse.wheel(0, -1600);
    await page.getByRole('button', { name: 'Latest message', exact: true }).waitFor();
    const after = await bounds();
    assert.equal(after.header, before.header);
    assert.equal(after.composer, before.composer);
    assert.equal(after.pageScroll, 0);
    assert.ok(after.pageHeight <= after.height + 1);
    assert.ok(after.chatScroll < before.chatScroll);
    const alignment = await page.locator('.user-message').last().evaluate(element => {
      const bubble = element.querySelector('.user-bubble').getBoundingClientRect();
      return Math.abs(element.getBoundingClientRect().right - bubble.right);
    });
    assert.ok(alignment < 2, 'User messages must align to the right');

    // A delayed real response proves incoming data does not override a reader's scroll position.
    await page.route('**/api/chat', async route => {
      const response = await route.fetch();
      await new Promise(resolve => setTimeout(resolve, 1200));
      await route.fulfill({ response });
    });
    await page.getByLabel('Ask an intellectual property question').fill('What are the latest patent fees? Delayed-response test.');
    await page.getByRole('button', { name: 'Send question', exact: true }).click();
    await page.getByRole('region', { name: 'Conversation', exact: true }).hover();
    await page.mouse.wheel(0, -1400);
    await page.getByRole('button', { name: 'Latest message', exact: true }).waitFor();
    const reading = (await bounds()).chatScroll;
    await page.locator('.turn').nth(8).getByText('This question is outside the checked POC coverage.', { exact: true }).waitFor();
    assert.ok(Math.abs((await bounds()).chatScroll - reading) < 2, 'Incoming answer moved the reader');
    await page.unroute('**/api/chat');

    await page.getByRole('button', { name: 'Switch to dark theme', exact: true }).click();
    await page.reload();
    await page.getByRole('button', { name: 'Switch to light theme', exact: true }).waitFor();
    await page.screenshot({ path: 'tmp/ui-redesign/dark.png' });
    await page.setViewportSize({ width: 390, height: 844 });
    const mobile = await bounds();
    assert.ok(mobile.pageHeight <= mobile.height + 1);
    assert.ok(mobile.pageWidth <= mobile.width);
    await page.getByRole('button', { name: 'Open navigation', exact: true }).click();
    await page.getByRole('button', { name: 'Sources & coverage', exact: true }).click();
    await page.getByRole('heading', { name: 'Sources & coverage', exact: true }).waitFor();
    await page.getByText('Connection configuration', { exact: true }).click();
    assert.ok((await bounds()).pageHeight <= mobile.height + 1);
    await page.keyboard.press('Escape');
    await page.locator('.information-sheet').waitFor({ state: 'hidden' });
    await page.screenshot({ path: 'tmp/ui-redesign/mobile.png' });
    assert.deepEqual(errors, []);
    console.log('Passed: locked shell, long chat, right-aligned messages, preserved reading position, Inter, theme persistence and mobile navigation.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
