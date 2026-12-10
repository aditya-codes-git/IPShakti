// Isolated UI proof. All API/auth calls are intercepted; no live account,
// provider quota, database or legal-answer verification is exercised here.
// npm install --prefix tmp/ui-proof --no-save playwright
// npm --prefix frontend run build && node frontend/tests/workspace-browser.mjs
import { chromium } from '../../tmp/ui-proof/node_modules/playwright/index.mjs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const output = new URL('../../planning/ui-review/', import.meta.url);
await mkdir(output, { recursive: true });
const dist = fileURLToPath(new URL('../dist/', import.meta.url));
const server = createServer(async (request, response) => {
  const path = resolve(dist, '.' + decodeURIComponent(new URL(request.url, 'http://localhost').pathname));
  if (path !== resolve(dist) && !path.startsWith(resolve(dist) + sep)) return response.writeHead(403).end();
  try {
    const file = extname(path) ? path : resolve(dist, 'index.html');
    const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.png': 'image/png' };
    response.setHeader('Content-Type', mime[extname(file)] || 'application/octet-stream');
    response.end(await readFile(file));
  } catch { response.writeHead(404).end(); }
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch({ headless: true, executablePath: process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' });
const checks = [], errors = [], submissions = [];
const chatId = '11111111-1111-4111-8111-111111111111';
const facts = { intended_use: 'food', formulation_basis: 'unknown', therapeutic_claims: 'no' };
const chats = [
  { id: chatId, title: 'Gulkand labelling research', title_status: 'ready', updated_at: '2026-12-10T09:00:00Z' },
  { id: '22222222-2222-4222-8222-222222222222', title: 'Herbal tea claims', title_status: 'ready', updated_at: '2026-12-09T09:00:00Z' },
];
const evidence = [
  { id: 'recipe', title: 'FSSAI · Ayurveda Aahara recipe list', locator: 'Gulkand · recipe entry', text: 'A recipe entry describes ingredients and preparation. An individual formulation still needs comparison with the entry.', url: 'https://example.test/recipe-list.pdf', version: 'UI fixture · illustrative source', jurisdiction: 'India', checked_on: '2026-12-10' },
  { id: 'labels', title: 'FSSAI · Ayurveda Aahara Regulations', locator: 'Labelling provisions', text: 'The label must not claim to prevent, treat or cure a human disease.', url: 'https://example.test/regulations.pdf', version: 'UI fixture · illustrative source', jurisdiction: 'India', checked_on: '2026-12-10' },
];
const answer = { status: 'answered', message: 'Source-backed orientation for your selected jurisdiction.', jurisdiction: 'India', classification: { category: 'Not yet classified', rationale: '', missing_fields: [] }, facts_used: facts, language: 'en', claims: [
  { text: 'Start by comparing your ingredients and preparation with the official recipe entry. A listed name alone does not establish that your individual product qualifies.', evidence_ids: ['recipe'], supporting_quote: evidence[0].text },
  { text: 'Check the applicable labelling requirements before printing your packaging. Food labels must not claim that the product prevents, treats or cures a human disease.', evidence_ids: ['labels'], supporting_quote: evidence[1].text },
], coverage: [
  { id: 'recipe-check', title: 'Start with the recipe match', status: 'supported_points', note: '', claim_indices: [0], evidence_ids: ['recipe'] },
  { id: 'label-check', title: 'Before you print', status: 'supported_points', note: '', claim_indices: [1], evidence_ids: ['labels'] },
], evidence, limitations: ['UI test fixture; no product approval is represented.'], next_steps: [], request_id: 'fixture-answer', evidence_status: 'supported', disclaimer: 'Information, not legal advice.', corpus_release: 'ui-fixture' };
const sources = ['FSSAI', 'IP India', 'WIPO', 'Ministry of Ayush', 'National Biodiversity Authority'].map((authority, i) => ({ id: String(i), authority, title: `${authority} · official source`, topic: 'food', version: 'UI fixture', url: `https://example.test/document-${i}.pdf` }));
sources.push({ ...sources[0], id: 'duplicate-snapshot' }); // Counts must deduplicate.
const user = { id: '33333333-3333-4333-8333-333333333333', email: 'demo@example.test', aud: 'authenticated', role: 'authenticated', app_metadata: {}, user_metadata: { full_name: 'Research Demo', preferences: {} }, created_at: '2026-01-01T00:00:00Z' };
const payload = Buffer.from(JSON.stringify({ sub: user.id, exp: Math.floor(Date.now()/1000) + 86400 })).toString('base64url');
const session = { access_token: `eyJhbGciOiJIUzI1NiJ9.${payload}.fixture`, refresh_token: 'fixture-only', expires_at: Math.floor(Date.now()/1000) + 86400, expires_in: 86400, token_type: 'bearer', user };
async function setup(width, height, reducedMotion = 'reduce') {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion });
  await context.addInitScript(session => localStorage.setItem('sb-ui-fixture-auth-token', JSON.stringify(session)), session);
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    const json = body => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });
    if (url.hostname === 'ui-fixture.supabase.co') return json(user);
    if (url.origin !== base) return route.abort();
    if (!url.pathname.startsWith('/api/')) return route.continue();
    if (url.pathname === '/api/auth/config') return json({ url: 'https://ui-fixture.supabase.co', publishable_key: 'fixture-only' });
    if (url.pathname === '/api/health') return json({ database_configured: true, generation_configured: true, embedding_pinned: true, features: { voice_input: true, tts: true, label_review: true } });
    if (url.pathname === '/api/knowledge/access') return json({ enabled: true, admin: false, legal_reviewer: false });
    if (url.pathname === '/api/sources') return json({ sources, indexed_passages: 42 });
    if (url.pathname === '/api/conversations' && route.request().method() === 'GET') return json({ conversations: chats.filter(c => c.title.toLowerCase().includes((url.searchParams.get('q') || '').toLowerCase())), has_more: false });
    if (url.pathname === '/api/conversations' && route.request().method() === 'POST') return json({ ...chats[0], id: route.request().postDataJSON().conversation_id });
    if (/\/api\/conversations\/[^/]+\/turns$/.test(url.pathname)) {
      const body = route.request().postDataJSON(); submissions.push(body);
      if (body.question.includes('Which category') && !body.clarification_reply) return json({ ...answer, request_id: body.id, status: 'clarification', message: 'A few details will help me answer your question.', claims: [], evidence: [], coverage: [], facts_used: { intended_use: 'unknown', formulation_basis: 'unknown', therapeutic_claims: 'unknown' }, clarification_questions: [
        { id: 'use', question: 'How do you plan to use your product?', options: ['As food', 'As medicine'] },
        { id: 'claims', question: 'Will you make disease-related claims?', options: ['Yes', 'No'] },
      ] });
      return json({ ...answer, request_id: body.id });
    }
    if (/\/api\/conversations\/[^/]+$/.test(url.pathname)) return json({ ...chats[0], turns: [{ id: 'fixture-turn', question: 'I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?', facts, jurisdiction: 'India', language: 'en', answer, status: 'complete', recent: false }] });
    return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: `Unmocked UI test route: ${url.pathname}` }) });
  });
  return { context, page };
}
async function screenshot(page, name) { await page.screenshot({ path: fileURLToPath(new URL(name, output)), fullPage: false }); }
async function fits(page, name) {
  const bounds = await page.evaluate(() => ({ width: innerWidth, doc: document.documentElement.scrollWidth, send: document.querySelector('[aria-label="Send question"]')?.getBoundingClientRect().toJSON(), height: innerHeight }));
  assert.ok(bounds.doc <= bounds.width, `${name}: horizontal overflow`);
  assert.ok(bounds.send && bounds.send.right <= bounds.width && bounds.send.bottom <= bounds.height, `${name}: send button clipped`);
  for (const label of ['Review a product label', 'Record a voice question', 'Automatic spoken voice replies: off']) assert.ok(await page.getByRole('button', { name: label, exact: true }).isVisible(), `${name}: missing ${label}`);
  checks.push(`${name}: no horizontal overflow; send/voice/upload visible`);
}
try {
  const desktop = await setup(1440, 900), page = desktop.page;
  await page.goto(base); await page.getByRole('heading', { name: 'What are you developing?' }).waitFor();
  await page.getByText('5 documents · 42 passages', { exact: true }).waitFor();
  assert.equal(await page.locator('#question').count(), 1);
  assert.ok(await page.locator('.composer').evaluate(el => el.getBoundingClientRect().top < 500));
  checks.push('Home: composer in hero; source metrics deduplicate snapshots and use API data');
  await fits(page, 'Desktop home'); await screenshot(page, 'desktop-home.png');
  await page.getByRole('button', { name: 'Collapse sidebar', exact: true }).hover(); await page.waitForTimeout(400);
  assert.equal(await page.getByRole('tooltip').count(), 0, 'Collapse sidebar must not show a tooltip bubble');
  await page.getByRole('button', { name: 'Collapse sidebar', exact: true }).click(); await page.waitForTimeout(400);
  assert.ok(await page.locator('.sidebar').evaluate(el => Math.abs(el.getBoundingClientRect().width - 64) < 2));
  await page.getByRole('button', { name: 'Expand sidebar', exact: true }).hover(); await page.waitForTimeout(400);
  assert.equal(await page.getByRole('tooltip').count(), 0, 'Expand sidebar must not show a tooltip bubble');
  await page.getByRole('button', { name: 'Expand sidebar', exact: true }).click();
  await page.locator('.research-recent').getByRole('button', { name: /Gulkand/ }).click();
  await page.getByRole('heading', { name: 'Start with the recipe match' }).waitFor(); await page.locator('.evidence-passages').waitFor();
  await fits(page, 'Desktop chat'); await screenshot(page, 'desktop-chat.png');
  await page.getByRole('button', { name: 'Close evidence rail', exact: true }).click();
  await page.getByRole('button', { name: 'Show evidence', exact: true }).click();
  await page.locator('.evidence-passages button').nth(1).click();
  await page.getByRole('button', { name: 'Read source details', exact: true }).click(); await page.getByRole('dialog').waitFor();
  assert.ok(await page.getByRole('dialog').getByText(evidence[1].text, { exact: true }).isVisible());
  await page.keyboard.press('Escape'); await page.getByRole('button', { name: 'Switch to dark theme', exact: true }).click();
  await screenshot(page, 'desktop-chat-dark.png');
  checks.push('Desktop: collapsed 64px rail, saved chat restore, evidence selection/hide/show, exact source drawer, dark mode');
  await page.getByRole('button', { name: 'Review a product label', exact: true }).click(); await page.getByRole('dialog').waitFor(); await page.keyboard.press('Escape');
  await page.locator('.sidebar').getByRole('button', { name: 'Open account menu', exact: true }).click();
  await page.getByRole('menuitem', { name: 'Account settings' }).click(); await page.getByRole('dialog').waitFor(); await page.keyboard.press('Escape');
  checks.push('Existing label upload and account-settings dialogs open from their original controls');
  await desktop.context.close();

  const mobile = await setup(390, 844);
  await mobile.page.goto(base); await mobile.page.getByRole('heading', { name: 'What are you developing?' }).waitFor();
  await fits(mobile.page, 'Mobile home'); await screenshot(mobile.page, 'mobile-home.png');
  await mobile.page.getByRole('button', { name: 'Open navigation', exact: true }).click(); await mobile.page.getByRole('button', { name: 'Close navigation', exact: true }).click();
  await mobile.page.goto(`${base}/?chat=${chatId}`); await mobile.page.getByRole('heading', { name: 'Start with the recipe match' }).waitFor();
  await mobile.page.locator('.mobile-source-bar').waitFor(); await fits(mobile.page, 'Mobile chat'); await screenshot(mobile.page, 'mobile-chat.png');
  await mobile.page.locator('.mobile-source-bar').click(); await mobile.page.locator('.mobile-evidence-sheet').waitFor(); await screenshot(mobile.page, 'mobile-evidence.png');
  await mobile.page.keyboard.press('Escape'); await mobile.page.getByRole('combobox', { name: 'Answer language' }).click(); await mobile.page.getByRole('option', { name: 'हिन्दी', exact: true }).click();
  checks.push('Mobile: navigation drawer, source bottom sheet, language selector');
  for (const width of [320, 768, 1024]) { await mobile.page.setViewportSize({ width, height: 844 }); await mobile.page.waitForTimeout(200); await screenshot(mobile.page, `width-${width}.png`); await fits(mobile.page, `${width}px chat`); }
  await mobile.page.setViewportSize({ width: 390, height: 844 }); await mobile.page.goto(base);
  await mobile.page.locator('#question').fill('Which category does my Ayurvedic product fall under?'); await mobile.page.getByRole('button', { name: 'Send question', exact: true }).click();
  await mobile.page.getByRole('heading', { name: 'How do you plan to use your product?' }).waitFor(); await screenshot(mobile.page, 'mobile-clarification.png'); await fits(mobile.page, 'Mobile clarification');
  assert.equal(await mobile.page.getByRole('dialog').count(), 0, 'Questions must be inline, not a popup');
  await mobile.page.getByRole('radio', { name: /As food/ }).check(); await mobile.page.getByRole('button', { name: 'Next', exact: true }).click();
  await mobile.page.getByRole('heading', { name: 'Will you make disease-related claims?' }).waitFor();
  await mobile.page.locator('input[type=radio][value="No"]').check(); await mobile.page.getByRole('button', { name: 'Get answer', exact: true }).click();
  await mobile.page.getByRole('heading', { name: 'Start with the recipe match' }).waitFor();
  assert.ok(submissions.at(-1).clarification_reply?.turn_id); assert.deepEqual(submissions.at(-1).clarification_reply.answers.map(item => item.answer), ['As food', 'No']);
  checks.push('Inline adaptive questions: navigation, choices, original turn reference and final submission preserved');
  await mobile.context.close();

  const animated = await setup(1280, 900, 'no-preference');
  await animated.page.goto(base); await animated.page.locator('#question').fill('What labelling restrictions apply to Ayurveda Aahara?'); await animated.page.getByRole('button', { name: 'Send question', exact: true }).click();
  await animated.page.getByRole('heading', { name: 'Start with the recipe match' }).waitFor();
  assert.equal(await animated.page.locator('.evidence-passages').count(), 0, 'Evidence must wait for completed answer reveal');
  await animated.page.locator('.evidence-passages').waitFor(); await fits(animated.page, 'Animated response');
  checks.push('Standard motion: word reveal completes before evidence appears; reduced-motion cases also passed'); await animated.context.close();
  assert.deepEqual(errors, [], 'Browser runtime errors'); checks.push('No browser runtime errors');
  await writeFile(new URL('checks.json', output), JSON.stringify({ mode: 'Isolated local browser fixtures; NOT production or model-quality verification', checks, errors }, null, 2));
  console.log(checks.join('\n'));
} finally { await browser.close(); server.close(); }
