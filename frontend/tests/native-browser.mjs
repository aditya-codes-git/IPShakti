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

const output = new URL('../../planning/native-rebuild/evidence/', import.meta.url);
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

const workspaceId='44444444-4444-4444-8444-444444444444';
let workspaces=[{id:workspaceId,title:'Gulkand commercialisation',objective:'Compare the recipe and check label wording before selling as food.',profile:{name:'Gulkand',description:'Rose petals and sugar, sold as food.',ingredients:'Rose petals, sugar',facts},pinned_at:'2026-12-10T08:00:00Z',updated_at:'2026-12-10T09:00:00Z'}];
let findings=[], tasks=[], attached=[chatId];
const detail=id=>({...workspaces.find(w=>w.id===id),conversations:chats.filter(chat=>attached.includes(chat.id)),findings:findings.filter(f=>f.workspace_id===id),tasks,unresolved:[{id:'recipe-match',title:'Individual formulation comparison',note:'The actual formulation has not been established from this source alone.',status:'needs_information',turn_id:'fixture-turn',question:'What should I check?'}],evidence,scope:'Latest saved outcomes from selected sources. Independent review may still be needed.'});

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
    if(url.pathname==='/api/research/workspaces'&&route.request().method()==='GET')return json({workspaces});
    if(url.pathname==='/api/research/workspaces'&&route.request().method()==='POST'){const body=route.request().postDataJSON();const row={...workspaces[0],id:crypto.randomUUID(),title:body.title,objective:body.objective,profile:{name:'',description:'',ingredients:'',facts:{intended_use:'unknown',formulation_basis:'unknown',therapeutic_claims:'unknown'}},pinned_at:null};workspaces.push(row);return json(row);}
    const workspace=url.pathname.match(/^\/api\/research\/workspaces\/([^/]+)$/);
    if(workspace){if(route.request().method()==='PATCH'){Object.assign(workspaces.find(w=>w.id===workspace[1]),route.request().postDataJSON());return json(workspaces.find(w=>w.id===workspace[1]));}return json(detail(workspace[1]));}
    if(/\/api\/research\/workspaces\/[^/]+\/conversations\//.test(url.pathname)){attached.push(url.pathname.split('/').at(-1));return route.fulfill({status:204});}
    if(url.pathname==='/api/research/findings'&&route.request().method()==='GET')return json({findings});
    if(url.pathname==='/api/research/findings'&&route.request().method()==='POST'){const body=route.request().postDataJSON();const claim=answer.claims[body.claim_index];const row={id:crypto.randomUUID(),...body,note:'',created_at:new Date().toISOString(),snapshot:{claim,evidence:answer.evidence.filter(s=>claim.evidence_ids.includes(s.id)),limitations:answer.limitations,status:'answered',label:'Saved response excerpt; not independent product approval.'}};findings.push(row);return json(row);}
    if(/\/api\/research\/workspaces\/[^/]+\/tasks$/.test(url.pathname)){const row={id:crypto.randomUUID(),title:route.request().postDataJSON().title,done:false};tasks.push(row);return json(row);}
    if(/\/api\/research\/workspaces\/[^/]+\/tasks\//.test(url.pathname)){const row=tasks.find(t=>t.id===url.pathname.split('/').at(-1));Object.assign(row,route.request().postDataJSON());return json(row);}
    if(url.pathname.endsWith('/report-data'))return json({markdown:'# Gulkand research\n\nActual saved fixture findings and unresolved points.'});
    if(url.pathname.startsWith('/api/research/sources/'))return json({passages:evidence});
    if (url.pathname === '/api/conversations' && route.request().method() === 'GET') return json({ conversations: chats.filter(c => c.title.toLowerCase().includes((url.searchParams.get('q') || '').toLowerCase())), has_more: false });
    if (url.pathname === '/api/conversations' && route.request().method() === 'POST') {const row={...chats[0],id:route.request().postDataJSON().conversation_id};chats.push(row);return json(row);}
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
async function screenshot(page, name) { await page.mouse.move(0,0);await page.screenshot({ path: fileURLToPath(new URL(name, output)), fullPage: false }); }
async function fits(page, name) {
  const bounds = await page.evaluate(() => ({ width: innerWidth, doc: document.documentElement.scrollWidth, send: document.querySelector('[aria-label="Send question"]')?.getBoundingClientRect().toJSON(), height: innerHeight }));
  assert.ok(bounds.doc <= bounds.width, `${name}: horizontal overflow`);
  assert.ok(bounds.send && bounds.send.right <= bounds.width && bounds.send.bottom <= bounds.height, `${name}: send button clipped`);
  for (const label of ['Review a product label', 'Record a voice question', 'Automatic spoken voice replies: off']) assert.ok(await page.getByRole('button', { name: label, exact: true }).isVisible(), `${name}: missing ${label}`);
  checks.push(`${name}: no horizontal overflow; send/voice/upload visible`);
}
try {
  const desktop=await setup(1440,1000),page=desktop.page;
  await page.goto(base);await page.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await page.getByRole('button',{name:/Gulkand commercialisation/}).last().waitFor();
  await fits(page,'Desktop home');await screenshot(page,'desktop-home.png');
  const frozen=(await page.content()).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,'').replace('<head>','<head><base href="file:///D:/Projects/IPShakti/frontend/dist/">').replaceAll('href="/assets/','href="./assets/').replaceAll('src="/','src="./');await writeFile(new URL('../../tmp/native-home.html',import.meta.url),frozen);
  await page.keyboard.press('Control+k');await page.getByRole('dialog').waitFor();
  await page.getByRole('textbox',{name:'Search IPShakti'}).fill('Source Library');await page.keyboard.press('Enter');
  await page.getByRole('heading',{name:'Source Library',exact:true}).last().waitFor();
  await page.getByRole('button',{name:/FSSAI · official source/}).first().click();
  await page.getByRole('button',{name:/Inspect passage/}).first().waitFor();
  await screenshot(page,'desktop-library.png');
  await page.getByRole('button',{name:/Inspect passage/}).first().click();await page.locator('.native-inspector').waitFor();
  await page.getByRole('separator',{name:'Resize evidence inspector'}).focus();await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('Escape');
  await page.locator('.native-navigation').getByRole('button',{name:'Home',exact:true}).click();
  await page.getByRole('button',{name:/Gulkand commercialisation/}).last().click();
  await page.getByRole('heading',{name:'Gulkand commercialisation',exact:true}).last().waitFor();assert.equal(await page.locator('.native-navigation [aria-current=page]').innerText(),'My Research');await screenshot(page,'desktop-workspace.png');
  await page.getByRole('button',{name:'Product profile',exact:true}).click();
  await page.getByRole('textbox',{name:'Product or innovation name'}).fill('Gulkand updated');await page.getByRole('button',{name:'Save profile',exact:true}).click();
  await page.getByRole('button',{name:'Action plan',exact:true}).click();await page.getByRole('textbox',{name:'New action'}).fill('Compare the actual preparation');await page.getByRole('button',{name:'Add',exact:true}).click();
  await page.getByRole('checkbox',{name:'Compare the actual preparation'}).click();await page.waitForFunction(()=>document.querySelector('.native-task input')?.checked===true);
  assert.equal(tasks[0].done,true);assert.equal(workspaces[0].profile.name,'Gulkand updated');
  await page.getByRole('button',{name:'Conversations',exact:true}).click();
  await page.locator('.native-workspace-page').getByRole('button',{name:/Gulkand labelling research/}).click();
  await page.getByRole('heading',{name:'Start with the recipe match'}).waitFor();
  await fits(page,'Desktop conversation');await screenshot(page,'desktop-conversation.png');
  await page.getByRole('button',{name:'Save finding 1',exact:true}).click();await page.getByRole('button',{name:'Finding 1 saved',exact:true}).waitFor();
  assert.equal(findings.length,1);assert.ok(findings[0].snapshot.limitations.length);
  await page.getByRole('button',{name:/View source 1:/}).click();await page.locator('.native-inspector').waitFor();
  await screenshot(page,'desktop-inspector.png');
  await page.keyboard.press('Escape');
  await page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await screenshot(page,'desktop-conversation-dark.png');
  await page.getByRole('button',{name:'Switch to light theme',exact:true}).click();await page.waitForTimeout(900);
  await page.locator('.native-navigation').getByRole('button',{name:'Reports',exact:true}).click();
  const download=page.waitForEvent('download');await page.getByRole('button',{name:/Markdown/}).first().click();assert.match((await download).suggestedFilename(),/\.md$/);
  await page.locator('.native-navigation').getByRole('button',{name:'Saved Findings',exact:true}).click();
  await page.getByText(answer.claims[0].text,{exact:true}).waitFor();assert.equal(await page.locator('.native-navigation [aria-current=page]').innerText(),'Saved Findings');await screenshot(page,'desktop-findings.png');
  checks.push('Desktop: Spotlight, useful source library, resizable citation inspector, persistent profile, tasks, findings and report download');
  await page.locator('.native-new-research').click();await page.getByRole('dialog').getByLabel('Name',{exact:true}).fill('New private research');await page.getByRole('button',{name:'Create workspace',exact:true}).click();await page.locator('.native-workspace-page').getByRole('heading',{name:'New private research',exact:true}).waitFor();
  assert.ok(page.url().includes('workspace='));await page.reload();await page.locator('.native-workspace-page').getByRole('heading',{name:'New private research',exact:true}).waitFor();checks.push('New workspace creation and direct-link reload preserve private research');
  await desktop.context.close();
  const tablet=await setup(834,1112);await tablet.page.goto(base);await tablet.page.getByRole('heading',{name:/Give your ideas/}).waitFor();await fits(tablet.page,'Tablet home');await screenshot(tablet.page,'tablet-home.png');await tablet.context.close();
  const mobile=await setup(390,844);await mobile.page.goto(base);await mobile.page.getByRole('heading',{name:/Give your ideas/}).waitFor();await fits(mobile.page,'Mobile home');await screenshot(mobile.page,'mobile-home.png');
  await mobile.page.getByRole('button',{name:'Open navigation',exact:true}).click();await mobile.page.getByRole('button',{name:'Close navigation',exact:true}).click();
  await mobile.page.goto(base+'/?chat='+chatId);await mobile.page.getByRole('heading',{name:'Start with the recipe match'}).waitFor();await fits(mobile.page,'Mobile conversation');await screenshot(mobile.page,'mobile-conversation.png');
  await mobile.page.getByRole('button',{name:/View source 1:/}).click();await mobile.page.locator('.native-inspector').waitFor();await screenshot(mobile.page,'mobile-inspector.png');
  await mobile.page.locator('.native-inspector .sheet-body').evaluate(el=>el.scrollTop=el.scrollHeight);assert.ok(await mobile.page.getByRole('link',{name:'Open official source',exact:true}).isVisible());await mobile.page.keyboard.press('Escape');await mobile.context.close();
  assert.deepEqual(errors,[],'Browser runtime errors');
  await writeFile(new URL('checks.json',output),JSON.stringify({mode:'Isolated built-app browser fixtures; no live model or user data',checks,errors},null,2));console.log(checks.join('\n'));
} finally {await browser.close();server.close();}
