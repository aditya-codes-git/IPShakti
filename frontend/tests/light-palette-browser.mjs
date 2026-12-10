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

const output = new URL('../../planning/light-palette/evidence/', import.meta.url);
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
const checks = [], errors = [], submissions = [], themeMetrics=[];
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

async function setup(width, height, reducedMotion = 'reduce', suppliedDetails = false) {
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
    if (/\/api\/conversations\/[^/]+$/.test(url.pathname)) return json({ ...chats[0], turns: [{ id: 'fixture-turn', question: suppliedDetails ? 'Product details supplied:\n1. What is your product?\nAnswer: Rose petals and sugar sold as Gulkand\n2. What claims do you intend to make?\nAnswer: No disease claims; I want to describe it as food.' : 'I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?', facts, jurisdiction: 'India', language: 'en', answer, status: 'complete', recent: false }] });
    return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: `Unmocked UI test route: ${url.pathname}` }) });
  });
  return { context, page };
}
async function screenshot(page, name) { await page.evaluate(()=>document.fonts.ready);await page.mouse.move(0,0);await page.waitForTimeout(200);await page.screenshot({ path: fileURLToPath(new URL(name, output)), fullPage: false }); }
async function fits(page, name) {
  const bounds = await page.evaluate(() => ({ width: innerWidth, doc: document.documentElement.scrollWidth, send: document.querySelector('[aria-label="Send question"]')?.getBoundingClientRect().toJSON(), height: innerHeight,composer:document.querySelector('.composer')?.getBoundingClientRect().toJSON() }));
  assert.ok(bounds.doc <= bounds.width, `${name}: horizontal overflow`);
  assert.ok(bounds.send&&bounds.composer&&bounds.send.bottom<=bounds.composer.bottom&&bounds.send.top>=bounds.composer.top,`${name}: controls overflow composer`);
  assert.ok(bounds.send && bounds.send.right <= bounds.width && bounds.send.bottom <= bounds.height, `${name}: send button clipped`);
  for (const label of ['Review a product label', 'Record a voice question', 'Automatic spoken voice replies: off']) assert.ok(await page.getByRole('button', { name: label, exact: true }).isVisible(), `${name}: missing ${label}`);
  checks.push(`${name}: no horizontal overflow; send/voice/upload visible`);
}

async function inspectShell(page){
 const geometry=await page.evaluate(()=>{const shell=document.querySelector('.native-app'),sidebar=document.querySelector('.sidebar'),main=document.querySelector('.main-panel');return {padding:getComputedStyle(shell).padding,gap:getComputedStyle(shell).gap,sidebar:sidebar.getBoundingClientRect().toJSON(),main:main.getBoundingClientRect().toJSON(),radius:getComputedStyle(main).borderRadius};});
 assert.equal(geometry.padding,'0px');assert.equal(geometry.gap,'0px');assert.equal(geometry.sidebar.x,0);assert.ok(Math.abs(geometry.sidebar.right-geometry.main.left)<1);assert.equal(geometry.radius,'0px');checks.push('Cohesive shell: no outer padding, no inter-panel gap, no outer rounding');
}
async function inspectTheme(page,theme){
 await page.evaluate(()=>document.fonts.ready);await page.waitForFunction(theme=>getComputedStyle(document.querySelector('.sidebar')).backgroundColor===(theme==='dark'?'rgb(13, 13, 13)':'rgb(233, 237, 245)'),theme);
 const actual=await page.evaluate(()=>({font:getComputedStyle(document.body).fontFamily,loaded:[...document.fonts].some(font=>font.family.includes('Inter')&&font.status==='loaded'),conversation:document.querySelector('.main-panel').classList.contains('conversation-view'),background:getComputedStyle(document.querySelector('.main-panel')).backgroundColor,sidebar:getComputedStyle(document.querySelector('.sidebar')).backgroundColor,rootClass:document.documentElement.className,bodyClass:document.body.className,sidebarToken:getComputedStyle(document.querySelector('.sidebar')).getPropertyValue('--sidebar'),sidebarStyle:document.querySelector('.sidebar').getAttribute('style'),fonts:[...document.querySelectorAll('button,input,textarea,h1,h2,p')].filter(el=>el.getBoundingClientRect().width>0).every(el=>getComputedStyle(el).fontFamily.includes('Inter'))}));
 themeMetrics.push({theme,...actual});assert.ok(actual.font.includes('Inter')&&actual.loaded&&actual.fonts,'Inter must load and apply, not silently fall back');assert.equal(actual.background,theme==='dark'?'rgb(0, 0, 0)':actual.conversation?'rgb(248, 250, 255)':'rgb(245, 247, 251)');assert.equal(actual.sidebar,theme==='dark'?'rgb(13, 13, 13)':'rgb(233, 237, 245)');checks.push(theme+': loaded Inter across visible components; exact theme surface colors');if(theme==='light')await auditContrast(page);
}
async function inspectMessages(page){
 const bounds=await page.evaluate(()=>{const message=document.querySelector('.user-message'),bubble=message.querySelector('.user-bubble');return {row:message.getBoundingClientRect().toJSON(),bubble:bubble.getBoundingClientRect().toJSON(),size:getComputedStyle(bubble.querySelector('p')).fontSize,wrap:getComputedStyle(bubble).overflowWrap};});
 assert.ok(Math.abs(bounds.row.right-bounds.bubble.right)<1,'User message must align to the reading column right');assert.ok(bounds.bubble.width<=bounds.row.width);assert.equal(bounds.size,'16px');checks.push('User messages stay right-aligned, wrap within the reading column, and use ordinary body type');
}

async function auditContrast(page){
 const failures=await page.evaluate(()=>{
  const rgb=value=>{const parts=value.match(/[\d.]+/g);return parts?parts.slice(0,3).map(Number):[0,0,0];};
  const alpha=value=>value.startsWith('rgba')?Number(value.match(/[\d.]+/g)[3]):1;
  const luminance=values=>values.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
  const issues=[];
  for(const el of document.querySelectorAll('p,small,strong,h1,h2,h3,label,dt,dd,a,button,input,textarea,kbd,span')){
   const bounds=el.getBoundingClientRect(),style=getComputedStyle(el);if(!bounds.width||!bounds.height||bounds.bottom<0||bounds.top>innerHeight||style.visibility==='hidden'||el.closest('[aria-hidden=true],[inert],.sr-only')||el.matches(':disabled')||el.closest(':disabled'))continue;
   if(!el.matches('input,textarea')&&!([...el.childNodes].some(node=>node.nodeType===3&&node.textContent.trim())))continue;
   let current=el,bg=[255,255,255],faded=false;while(current){const css=getComputedStyle(current);if(Number(css.opacity)<1){faded=true;break;}if(alpha(css.backgroundColor)>0){bg=rgb(css.backgroundColor);break;}current=current.parentElement;}if(faded)continue;
   const fg=rgb(style.color),l1=luminance(fg),l2=luminance(bg),ratio=(Math.max(l1,l2)+.05)/(Math.min(l1,l2)+.05),large=parseFloat(style.fontSize)>=24||(parseFloat(style.fontSize)>=18.66&&parseFloat(style.fontWeight)>=700),minimum=large?3:4.5;
   if(ratio<minimum-.02)issues.push({tag:el.tagName,text:el.textContent?.trim().slice(0,55),color:style.color,background:bg,ratio:ratio.toFixed(2),minimum});
  }return issues;
 });
 assert.deepEqual(failures,[],JSON.stringify(failures));
 checks.push('AA text contrast passed for visible light-theme content in '+await page.locator('.topbar-title h1').innerText());
}

try {
  const desktop=await setup(1440,1000),page=desktop.page;
  await page.goto(base);await page.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await page.getByRole('button',{name:/Gulkand commercialisation/}).last().waitFor();
  await fits(page,'Desktop home');await inspectTheme(page,'light');await inspectShell(page);await screenshot(page,'desktop-home.png');await page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await inspectTheme(page,'dark');await screenshot(page,'desktop-home-dark.png');await page.getByRole('button',{name:'Switch to light theme',exact:true}).click();
  const frozen=(await page.content()).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,'').replace('<head>','<head><base href="file:///D:/Projects/IPShakti/frontend/dist/">').replaceAll('href="/assets/','href="./assets/').replaceAll('src="/','src="./');await writeFile(new URL('../../tmp/native-home.html',import.meta.url),frozen);
  const expandedLabels=await page.locator('.native-navigation>button').evaluateAll(buttons=>buttons.map(button=>button.getAttribute('aria-label')||button.textContent.trim()));
  await page.getByRole('button',{name:'Collapse sidebar',exact:true}).click();await page.getByRole('button',{name:'Expand sidebar',exact:true}).waitFor();
  const rail=page.locator('.sidebar-rail');assert.deepEqual(await rail.locator('.native-rail-navigation>button').evaluateAll(buttons=>buttons.map(button=>button.getAttribute('aria-label'))),expandedLabels);
  assert.equal(await rail.getByRole('button',{name:'Source review',exact:true}).count(),0);
  await rail.getByRole('button',{name:'New research',exact:true}).click();await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape');
  await rail.getByRole('button',{name:'Search',exact:true}).click();await page.getByRole('textbox',{name:'Search IPShakti'}).waitFor();await page.keyboard.press('Escape');
  for(const label of ['My Research','Source Library','Saved Findings','Reports','Home']) {await rail.getByRole('button',{name:label,exact:true}).click();assert.equal(await rail.locator('[aria-current=page]').getAttribute('aria-label'),label);}
  await rail.getByRole('button',{name:'Settings',exact:true}).click();await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape');
  await rail.getByRole('button',{name:'My Research',exact:true}).click();await screenshot(page,'collapsed-navigation-light.png');await page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await inspectTheme(page,'dark');await screenshot(page,'collapsed-navigation-dark.png');await page.getByRole('button',{name:'Switch to light theme',exact:true}).click();
  await rail.getByRole('button',{name:'Home',exact:true}).click();await page.getByRole('button',{name:'Expand sidebar',exact:true}).click();checks.push('Collapsed rail mirrors expanded labels/order/selection and opens all destinations, New research, Search and Settings');

  await page.getByRole('combobox',{name:'Answer language',exact:true}).click();await page.getByRole('option',{name:'English',exact:true}).waitFor();await auditContrast(page);await screenshot(page,'desktop-dropdown.png');await page.keyboard.press('Escape');await page.locator('.native-new-research').hover();await page.waitForTimeout(250);await auditContrast(page);await screenshot(page,'desktop-action-hover.png');
  await page.keyboard.press('Control+k');await page.getByRole('dialog').waitFor();await auditContrast(page);await screenshot(page,'desktop-spotlight.png');
  await page.getByRole('textbox',{name:'Search IPShakti'}).fill('Source Library');await page.keyboard.press('Enter');
  await page.getByRole('heading',{name:'Source Library',exact:true}).last().waitFor();
  await page.getByRole('button',{name:/FSSAI · official source/}).first().click();
  await page.getByRole('button',{name:/Inspect passage/}).first().waitFor();
  await auditContrast(page);await screenshot(page,'desktop-library.png');
  await page.getByRole('button',{name:/Inspect passage/}).first().click();await page.locator('.native-inspector').waitFor();
  await page.getByRole('separator',{name:'Resize evidence inspector'}).focus();await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('Escape');
  await page.locator('.native-navigation').getByRole('button',{name:'Home',exact:true}).click();
  await page.getByRole('button',{name:/Gulkand commercialisation/}).last().click();
  await page.getByRole('heading',{name:'Gulkand commercialisation',exact:true}).last().waitFor();assert.equal(await page.locator('.native-navigation [aria-current=page]').innerText(),'My Research');await auditContrast(page);await screenshot(page,'desktop-workspace.png');
  await page.getByRole('button',{name:'Product profile',exact:true}).click();
  await page.getByRole('textbox',{name:'Product or innovation name'}).fill('Gulkand updated');await page.getByRole('button',{name:'Save profile',exact:true}).click();
  await auditContrast(page);await screenshot(page,'desktop-profile.png');await page.getByRole('button',{name:'Action plan',exact:true}).click();await page.getByRole('textbox',{name:'New action'}).fill('Compare the actual preparation');await page.getByRole('button',{name:'Add',exact:true}).click();
  await page.getByRole('checkbox',{name:'Compare the actual preparation'}).click();await page.waitForFunction(()=>document.querySelector('.native-task input')?.checked===true);
  await auditContrast(page);await screenshot(page,'desktop-actions.png');assert.equal(tasks[0].done,true);assert.equal(workspaces[0].profile.name,'Gulkand updated');
  await page.getByRole('button',{name:'Conversations',exact:true}).click();
  await page.locator('.native-workspace-page').getByRole('button',{name:/Gulkand labelling research/}).click();
  await page.getByRole('heading',{name:'Start with the recipe match'}).waitFor();
  await fits(page,'Desktop conversation');await inspectMessages(page);await auditContrast(page);await screenshot(page,'desktop-conversation.png');
  await page.getByRole('button',{name:'Save finding 1',exact:true}).click();await page.getByRole('button',{name:'Finding 1 saved',exact:true}).waitFor();
  assert.equal(findings.length,1);assert.ok(findings[0].snapshot.limitations.length);
  await page.getByRole('button',{name:/View source 1:/}).click();await page.locator('.native-inspector').waitFor();
  await auditContrast(page);await screenshot(page,'desktop-inspector.png');await page.keyboard.press('Escape');await page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await inspectTheme(page,'dark');await page.getByRole('button',{name:/View source 1:/}).click();await page.locator('.native-inspector').waitFor();await screenshot(page,'desktop-inspector-dark.png');await page.keyboard.press('Escape');await page.getByRole('button',{name:'Switch to light theme',exact:true}).click();
  await page.keyboard.press('Escape');
  await page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await inspectTheme(page,'dark');const before=JSON.parse(await readFile('planning/light-palette/dark-before.json','utf8'));const selectors=Object.keys(before);const after=await page.evaluate(selectors=>Object.fromEntries(selectors.map(selector=>{const el=document.querySelector(selector);if(!el)return [selector,null];const css=getComputedStyle(el);return [selector,{background:css.backgroundColor,color:css.color,border:css.borderColor,shadow:css.boxShadow}];})),selectors);assert.deepEqual(after,before,'Existing dark-mode computed colors must not change');checks.push('Existing dark theme computed backgrounds, text, borders and shadows unchanged');await screenshot(page,'desktop-conversation-dark.png');
  await page.getByRole('button',{name:'Switch to light theme',exact:true}).click();await page.waitForTimeout(900);
  await page.locator('.native-navigation').getByRole('button',{name:'Reports',exact:true}).click();await auditContrast(page);await screenshot(page,'desktop-reports.png');
  const download=page.waitForEvent('download');await page.getByRole('button',{name:/Markdown/}).first().click();assert.match((await download).suggestedFilename(),/\.md$/);
  await page.locator('.native-navigation').getByRole('button',{name:'Saved Findings',exact:true}).click();
  await page.getByText(answer.claims[0].text,{exact:true}).waitFor();assert.equal(await page.locator('.native-navigation [aria-current=page]').innerText(),'Saved Findings');await auditContrast(page);await screenshot(page,'desktop-findings.png');
  checks.push('Desktop: Spotlight, useful source library, resizable citation inspector, persistent profile, tasks, findings and report download');
  await page.locator('.native-navigation').getByRole('button',{name:'Settings',exact:true}).click();await page.getByRole('dialog').waitFor();await inspectTheme(page,'light');await screenshot(page,'desktop-settings.png');for(const name of ['Security','Preferences','Data controls']){await page.getByRole('navigation',{name:'Settings sections'}).getByRole('button',{name,exact:true}).click();await auditContrast(page);await screenshot(page,'desktop-settings-'+name.toLowerCase().replaceAll(' ','-')+'.png');}await page.keyboard.press('Escape');
  await page.locator('.native-new-research').click();await page.getByRole('dialog').getByLabel('Name',{exact:true}).fill('New private research');await auditContrast(page);await screenshot(page,'desktop-create-dialog.png');await page.getByRole('button',{name:'Create workspace',exact:true}).hover();await page.waitForTimeout(200);await auditContrast(page);await page.getByRole('button',{name:'Create workspace',exact:true}).click();await page.locator('.native-workspace-page').getByRole('heading',{name:'New private research',exact:true}).waitFor();
  assert.ok(page.url().includes('workspace='));await page.reload();await page.locator('.native-workspace-page').getByRole('heading',{name:'New private research',exact:true}).waitFor();checks.push('New workspace creation and direct-link reload preserve private research');
  await desktop.context.close();
  const tablet=await setup(834,1112);await tablet.page.goto(base);await tablet.page.getByRole('heading',{name:/Give your ideas/}).waitFor();await fits(tablet.page,'Tablet home');await screenshot(tablet.page,'tablet-home.png');await tablet.context.close();
  const mobile=await setup(390,844);await mobile.page.goto(base);await mobile.page.getByRole('heading',{name:/Give your ideas/}).waitFor();await fits(mobile.page,'Mobile home');await mobile.page.getByRole('button',{name:'Open navigation',exact:true}).click();await auditContrast(mobile.page);await screenshot(mobile.page,'mobile-navigation.png');await mobile.page.getByRole('button',{name:'Close navigation',exact:true}).click();await auditContrast(mobile.page);await screenshot(mobile.page,'mobile-home.png');const initialHeight=await mobile.page.locator('.composer').evaluate(el=>el.clientHeight);await mobile.page.locator('#question').fill('I make a herbal product.\nIt contains rose petals and sugar.\nI plan to sell it locally.\nWhat should I check?');await mobile.page.waitForFunction(height=>document.querySelector('.composer').clientHeight>height,initialHeight);await fits(mobile.page,'Mobile grown composer');await screenshot(mobile.page,'mobile-composer-expanded.png');await mobile.page.locator('#question').fill('');
  await mobile.page.getByRole('button',{name:'Open navigation',exact:true}).click();await mobile.page.getByRole('button',{name:'Close navigation',exact:true}).click();
  await mobile.page.goto(base+'/?chat='+chatId);await mobile.page.getByRole('heading',{name:'Start with the recipe match'}).waitFor();await fits(mobile.page,'Mobile conversation');await inspectMessages(mobile.page);await auditContrast(mobile.page);await screenshot(mobile.page,'mobile-conversation.png');
  await mobile.page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await inspectTheme(mobile.page,'dark');await screenshot(mobile.page,'mobile-conversation-dark.png');await mobile.page.getByRole('button',{name:'Switch to light theme',exact:true}).click();await mobile.page.getByRole('button',{name:/View source 1:/}).click();await mobile.page.locator('.native-inspector').waitFor();await auditContrast(mobile.page);await screenshot(mobile.page,'mobile-inspector.png');
  await mobile.page.locator('.native-inspector .sheet-body').evaluate(el=>el.scrollTop=el.scrollHeight);assert.ok(await mobile.page.getByRole('link',{name:'Open official source',exact:true}).isVisible());await mobile.page.keyboard.press('Escape');await mobile.context.close();
  const compact=await setup(1440,700,'reduce',true);await compact.page.goto(base+'/?chat='+chatId);await compact.page.locator('.user-context-summary').waitFor();await inspectMessages(compact.page);assert.equal(await compact.page.locator('.user-message h2').count(),0);assert.equal(await compact.page.locator('.user-context-summary dt').count(),2);assert.equal(await compact.page.locator('.user-context-summary dd').count(),2);await screenshot(compact.page,'desktop-product-context.png');
  await compact.page.evaluate(()=>{const pins=document.querySelector('.native-pinned');for(let i=0;i<35;i++){const item=document.createElement('button');item.textContent='Long pinned research '+i;pins.append(item);}});const scroll=await compact.page.evaluate(()=>{const region=document.querySelector('.native-navigation-scroll'),pins=document.querySelector('.native-pinned');region.scrollTop=region.scrollHeight;return {pinOverflow:getComputedStyle(pins).overflowY,scroll:region.scrollTop,accountBottom:document.querySelector('.native-account').getBoundingClientRect().bottom,height:innerHeight};});assert.equal(scroll.pinOverflow,'visible');assert.ok(scroll.scroll>0);assert.ok(scroll.accountBottom<=scroll.height);checks.push('One sidebar scroll region with 35 pins; account remains accessible; structured context preserves all questions and answers');await compact.context.close();
  assert.deepEqual(errors,[],'Browser runtime errors');
  await writeFile(new URL('checks.json',output),JSON.stringify({mode:'Isolated built-app browser fixtures; no live model or user data',checks,themeMetrics,errors},null,2));console.log(checks.join('\n'));
} finally {await browser.close();server.close();}
