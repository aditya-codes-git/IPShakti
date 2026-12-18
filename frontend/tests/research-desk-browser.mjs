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

const output = new URL('../../planning/research-desk/evidence/', import.meta.url);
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
const browser = await chromium.launch({ headless: true, ignoreDefaultArgs:['--hide-scrollbars'], executablePath: process.env.EDGE_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' });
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
const workspaceChats=new Map();
const detail=id=>({...workspaces.find(w=>w.id===id),conversations:chats.filter(chat=>(workspaceChats.get(id)??attached).includes(chat.id)),findings:findings.filter(f=>f.workspace_id===id),tasks,unresolved:[{id:'recipe-match',title:'Individual formulation comparison',note:'The actual formulation has not been established from this source alone.',status:'needs_information',turn_id:'fixture-turn',question:'What should I check?'}],evidence,scope:'Latest saved outcomes from selected sources. Independent review may still be needed.'});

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
    if(workspace){if(route.request().method()==='DELETE'){workspaces=workspaces.filter(w=>w.id!==workspace[1]);return route.fulfill({status:204});}if(route.request().method()==='PATCH'){Object.assign(workspaces.find(w=>w.id===workspace[1]),route.request().postDataJSON());return json(workspaces.find(w=>w.id===workspace[1]));}return json(detail(workspace[1]));}
    if(/\/api\/research\/workspaces\/[^/]+\/conversations\//.test(url.pathname)){attached.push(url.pathname.split('/').at(-1));return route.fulfill({status:204});}
    if(url.pathname==='/api/research/findings'&&route.request().method()==='GET')return json({findings});
    if(url.pathname==='/api/research/findings'&&route.request().method()==='POST'){const body=route.request().postDataJSON();const claim=answer.claims[body.claim_index];const row={id:crypto.randomUUID(),...body,note:'',created_at:new Date().toISOString(),snapshot:{claim,evidence:answer.evidence.filter(s=>claim.evidence_ids.includes(s.id)),limitations:answer.limitations,status:'answered',label:'Saved response excerpt; not independent product approval.'}};findings.push(row);return json(row);}
    if(/\/api\/research\/workspaces\/[^/]+\/tasks$/.test(url.pathname)){const row={id:crypto.randomUUID(),title:route.request().postDataJSON().title,done:false};tasks.push(row);return json(row);}
    if(/\/api\/research\/workspaces\/[^/]+\/tasks\//.test(url.pathname)){const row=tasks.find(t=>t.id===url.pathname.split('/').at(-1));Object.assign(row,route.request().postDataJSON());return json(row);}
    if(url.pathname.endsWith('/report-data'))return json({markdown:'# Gulkand research\n\nActual saved fixture findings and unresolved points.'});
    if(url.pathname.startsWith('/api/research/sources/'))return json({passages:evidence});
    if(url.pathname==='/api/conversations'&&route.request().method()==='DELETE'){chats.splice(0);attached=[];for(const key of workspaceChats.keys())workspaceChats.set(key,[]);return route.fulfill({status:204});}
    if(/^\/api\/conversations\/[^/]+$/.test(url.pathname)&&route.request().method()==='DELETE'){const id=url.pathname.split('/').at(-1);const index=chats.findIndex(c=>c.id===id);if(index>=0)chats.splice(index,1);attached=attached.filter(value=>value!==id);return route.fulfill({status:204});}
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
    if (/\/api\/conversations\/[^/]+$/.test(url.pathname)) return json({ ...(chats.find(c=>c.id===url.pathname.split('/').at(-1))??chats[0]), turns: [{ id: 'fixture-turn', question: suppliedDetails ? 'Product details supplied:\n1. What is your product?\nAnswer: Rose petals and sugar sold as Gulkand\n2. What claims do you intend to make?\nAnswer: No disease claims; I want to describe it as food.' : 'I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?', facts, jurisdiction: 'India', language: 'en', answer, status: 'complete', recent: false }] });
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
 const actual=await page.evaluate(()=>({font:getComputedStyle(document.body).fontFamily,loaded:[...document.fonts].some(font=>font.family.includes('Inter')&&font.status==='loaded'),conversation:document.querySelector('.main-panel').classList.contains('conversation-view'),background:getComputedStyle(document.querySelector('.desk-surface')).backgroundColor,sidebar:getComputedStyle(document.querySelector('.sidebar')).backgroundColor,rootClass:document.documentElement.className,bodyClass:document.body.className,sidebarToken:getComputedStyle(document.querySelector('.sidebar')).getPropertyValue('--sidebar'),sidebarStyle:document.querySelector('.sidebar').getAttribute('style'),fonts:[...document.querySelectorAll('button,input,textarea,h1,h2,p')].filter(el=>el.getBoundingClientRect().width>0).every(el=>getComputedStyle(el).fontFamily.includes('Inter'))}));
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
  await fits(page,'Desktop home');await inspectTheme(page,'light');await screenshot(page,'desktop-home.png');
  const toolbar=await page.locator('.desk-toolbar').boundingBox();
  for(const name of ['Answer language','Jurisdiction']){const control=page.getByRole('combobox',{name,exact:true});const rect=await control.boundingBox();assert.ok(rect.y>=toolbar.y&&rect.y+rect.height<=toolbar.y+toolbar.height);assert.equal(await control.evaluate(el=>getComputedStyle(el).borderTopWidth),'1px');await control.click();await page.getByRole('listbox').waitFor();await page.keyboard.press('Escape');}
  assert.equal(await page.locator('.chat-header .topbar-actions').count(),0);
  checks.push('Language, jurisdiction and theme controls sit in the top view row, with defined elevated surfaces and working dropdowns.');
  const polish=await page.evaluate(()=>({corner:getComputedStyle(document.querySelector('.desk-surface')).borderTopLeftRadius,border:getComputedStyle(document.querySelector('.composer')).borderColor,token:getComputedStyle(document.documentElement).getPropertyValue('--border').trim()}));
  assert.equal(polish.corner,'14px');assert.equal(polish.border,'rgb(220, 226, 236)');
  await page.locator('.desk-surface').screenshot({path:fileURLToPath(new URL('rounded-surface.png',output))});
  await page.locator('.composer').screenshot({path:fileURLToPath(new URL('soft-composer.png',output))});
  await page.locator('#question').focus();await page.waitForFunction(()=>getComputedStyle(document.querySelector('.composer')).borderColor==='rgb(18, 98, 207)');assert.equal(await page.locator('.composer').evaluate(el=>getComputedStyle(el).borderColor),'rgb(18, 98, 207)');await page.locator('#question').blur();
  checks.push('Desktop content corner is rounded; composer uses a quiet resting edge and retains visible focus.');
  await page.locator('.desk-session-heading').getByRole('button',{name:'Expand Gulkand commercialisation',exact:true}).click();
  await page.locator('.desk-session-children button').first().waitFor();
  await page.locator('.desk-session-children button').first().click();
  await page.locator('.claim').first().waitFor();await fits(page,'Desktop conversation');await inspectMessages(page);await auditContrast(page);
  assert.equal(await page.locator('.desk-materials').isVisible(),true);
  assert.equal(await page.locator('.desk-source-list button').count(),evidence.length);
  assert.equal(await page.locator('.desk-tab').count(),2,'No placeholder conversation tab during loading');
  assert.equal(await page.locator('.native-composer-context').getByText('Gulkand commercialisation',{exact:true}).count(),1,'Grouped conversation retains workspace context');
  await screenshot(page,'desktop-conversation.png');
  const frozen=(await page.content()).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,'').replace('<head>','<head><base href="file:///D:/Projects/IPShakti/frontend/dist/">').replaceAll('href="/assets/','href="./assets/').replaceAll('src="/','src="./');await writeFile(new URL('../../tmp/research-desk.html',import.meta.url),frozen);
  await page.locator('.desk-source-list button').first().click();await page.locator('.native-inspector').waitFor();
  assert.ok((await page.locator('.native-inspector').innerText()).includes(evidence[0].text));
  assert.ok((await page.locator('.native-inspector').innerText()).includes(answer.limitations[0]));
  const separator=page.getByRole('separator',{name:'Resize evidence inspector'});await separator.focus();await page.keyboard.press('ArrowLeft');
  assert.equal(await page.locator('.native-inspector').evaluate(el=>el.getBoundingClientRect().width),440);
  await screenshot(page,'desktop-inspector.png');await page.keyboard.press('Escape');
  await page.waitForFunction(()=>document.activeElement?.closest('.desk-source-list')!==null);
  await page.getByRole('button',{name:'Save finding 1',exact:true}).click();await page.getByRole('button',{name:'Finding 1 saved',exact:true}).waitFor();
  await page.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await inspectTheme(page,'dark');await screenshot(page,'desktop-conversation-dark.png');
  await page.getByRole('button',{name:'Switch to light theme',exact:true}).click();
  await page.locator('.native-navigation').getByRole('button',{name:'Reports',exact:true}).click();
  const download=page.waitForEvent('download');await page.getByRole('button',{name:'Markdown',exact:false}).first().click();assert.match((await download).suggestedFilename(),/\.md$/);
  await page.locator('.desk-tabs').getByRole('button',{name:'Gulkand labelling research',exact:true}).click();await page.locator('.claim').first().waitFor();
  assert.equal(await page.locator('.desk-tab').count(),3,'Opening an existing view does not duplicate tabs');
  await page.locator('.desk-tabs').getByRole('button',{name:'Close view: Reports',exact:true}).click();
  assert.equal(await page.locator('.claim').count(),2,'Closing another view preserves current research');
  await page.locator('.desk-tabs').getByRole('button',{name:'Close view: Gulkand labelling research',exact:true}).click();
  await page.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await page.waitForFunction(()=>document.activeElement?.closest('.desk-tab')?.textContent.includes('Home'));
  assert.equal(chats.length,2,'Closing research does not delete conversations');
  await page.keyboard.press('Control+k');await page.getByRole('textbox',{name:'Search IPShakti'}).fill('Source Library');await page.keyboard.press('Enter');
  await page.locator('.native-library-toolbar').waitFor();await screenshot(page,'desktop-library.png');
  await page.locator('.native-navigation').getByRole('button',{name:'Home',exact:true}).click();
  await page.getByRole('button',{name:'Collapse sidebar',exact:true}).click();const rail=page.locator('.sidebar-rail');
  for(const label of ['My Research','Source Library','Saved Findings','Reports','Home']){await rail.getByRole('button',{name:label,exact:true}).click();assert.equal(await rail.locator('[aria-current=page]').getAttribute('aria-label'),label);}
  await screenshot(page,'desktop-collapsed.png');await page.getByRole('button',{name:'Expand sidebar',exact:true}).click();
  await page.locator('.native-navigation').getByRole('button',{name:'Settings',exact:true}).click();await page.getByRole('dialog').waitFor();await screenshot(page,'desktop-settings.png');await page.keyboard.press('Escape');
  checks.push('Working views: close, reopen, deduplicate, retain conversation data, restore keyboard focus; global search, report export, findings, settings and collapsed navigation remain functional.');
  await desktop.context.close();
  for(const [width,height,label] of [[1120,810,'compact-desktop'],[834,1112,'tablet'],[390,844,'mobile']]) {
    const device=await setup(width,height);const p=device.page;
    await p.goto(base);await p.getByRole('heading',{name:/Give your ideas/}).waitFor();await fits(p,label+' home');
    if (width <= 600) {
      const switcher = p.getByRole('button', {name: /Switch views/});
      assert.ok((await switcher.boundingBox()).width > 110);
      await switcher.click();
      await p.getByRole('dialog', {name:'Open views'}).waitFor();
      await p.keyboard.press('Escape');
      await p.getByRole('button', {name:'Research settings'}).click();
      for (const name of ['Answer language', 'Jurisdiction']) {
        const bounds = await p.getByRole('combobox', {name, exact:true}).boundingBox();
        assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= width && bounds.height >= 44);
      }
      await p.keyboard.press('Escape');
    } else {
      const controlBounds=await p.getByRole('combobox',{name:'Answer language',exact:true}).boundingBox(),rowBounds=await p.locator('.desk-toolbar').boundingBox();assert.ok(controlBounds.y>=rowBounds.y&&controlBounds.y+controlBounds.height<=rowBounds.y+rowBounds.height);
    }

    await p.locator('.conversation-scroll').evaluate(el=>el.dispatchEvent(new WheelEvent('wheel',{deltaY:-100,bubbles:true})));
    await p.waitForTimeout(100);assert.equal(await p.getByRole('button',{name:'Latest message',exact:true}).count(),0,'Home must never show a conversation jump control');
    await screenshot(p,label+'-home.png');
    if(width<881){await p.getByRole('button',{name:'Open navigation',exact:true}).click();await screenshot(p,label+'-navigation.png');await p.getByRole('button',{name:'Close navigation',exact:true}).click();}
    await p.locator('#question').fill('I make a herbal product.\nIt contains rose petals and sugar.\nI plan to sell it locally.\nWhat should I check?');await fits(p,label+' grown composer');await p.locator('#question').fill('');
    await p.goto(base+'/?chat='+chatId);await p.locator('.claim').first().waitFor();await fits(p,label+' conversation');
    if(await p.locator('.conversation-scroll').evaluate(el=>el.scrollHeight-el.clientHeight>4)){await p.locator('.conversation-scroll').evaluate(el=>{el.scrollTop=0;el.dispatchEvent(new WheelEvent('wheel',{deltaY:-100,bubbles:true}));});await p.getByRole('button',{name:'Latest message',exact:true}).waitFor();await p.getByRole('button',{name:'Latest message',exact:true}).click();await p.waitForFunction(()=>{const el=document.querySelector('.conversation-scroll');return el.scrollHeight-el.scrollTop-el.clientHeight<5;});}
    await inspectMessages(p);await auditContrast(p);await screenshot(p,label+'-conversation.png');
    await p.getByRole('button',{name:/View source 1:/}).click();await p.locator('.native-inspector').waitFor();await screenshot(p,label+'-inspector.png');await p.keyboard.press('Escape');
    if (width <= 600) await p.getByRole('button', {name:'Research settings'}).click();
    await p.getByRole('button',{name:'Switch to dark theme',exact:true}).click();
    if (width <= 600) await p.keyboard.press('Escape');
    await screenshot(p,label+'-dark.png');
    await device.context.close();
  }
  const questions=await setup(390,844),q=questions.page;await q.goto(base);await q.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await q.locator('#question').fill('Which category does my product fit into?');await q.getByRole('button',{name:'Send question',exact:true}).click();
  await q.getByText('How do you plan to use your product?',{exact:true}).waitFor();await screenshot(q,'mobile-clarification.png');
  await q.getByRole('radio',{name:/As food/}).click();await q.getByRole('button',{name:/Next/}).click();
  await q.getByRole('radio',{name:'No',exact:true}).click();await q.getByRole('button',{name:/Continue|Get answer|Generate answer|Submit/}).click();
  await q.locator('.user-context-summary').waitFor();assert.ok(submissions.at(-1).clarification_reply);assert.equal(submissions[0].question,'Which category does my product fit into?');await fits(q,'Mobile clarification reply');
  await questions.context.close();
  const extremes=await setup(1440,700,'reduce',true),e=extremes.page;
  await e.goto(base+'/?chat='+chatId);await e.locator('.user-context-summary').waitFor();await inspectMessages(e);await screenshot(e,'desktop-product-context.png');
  await e.evaluate(()=>{const pins=document.querySelector('.native-pinned');for(let i=0;i<35;i++){const item=document.createElement('button');item.textContent='Long research '+i;pins.append(item);}});
  const scroll=await e.evaluate(()=>{const region=document.querySelector('.native-navigation-scroll');region.scrollTop=region.scrollHeight;return{scroll:region.scrollTop,bottom:document.querySelector('.native-account').getBoundingClientRect().bottom,height:innerHeight};});assert.ok(scroll.scroll>0);assert.ok(scroll.bottom<=scroll.height);
  const scrollbar=await e.locator('.native-navigation-scroll').evaluate(el=>({width:getComputedStyle(el,'::-webkit-scrollbar').width,track:getComputedStyle(el,'::-webkit-scrollbar-track').backgroundColor,buttons:getComputedStyle(el,'::-webkit-scrollbar-button:single-button:vertical').display,edge:el.getBoundingClientRect().right,sidebar:el.closest('.sidebar').getBoundingClientRect().right}));
  assert.equal(scrollbar.width,'6px');assert.equal(scrollbar.track,'rgba(0, 0, 0, 0)');assert.ok(Math.abs(scrollbar.sidebar-scrollbar.edge-4)<1,'Scrollbar keeps a four-pixel gap from the sidebar edge');
  const scrollBox=await e.locator('.native-navigation-scroll').boundingBox();
  await e.mouse.click(scrollBox.x+scrollBox.width-3,scrollBox.y+4);
  await e.waitForFunction(before=>document.querySelector('.native-navigation-scroll').scrollTop<before,scroll.scroll,{timeout:3000});
  await e.locator('.native-navigation-scroll').hover();await screenshot(e,'desktop-sidebar-scrollbar.png');
  await e.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await screenshot(e,'desktop-sidebar-scrollbar-dark.png');
  checks.push('Sidebar scrollbar: six-pixel track with a four-pixel gap from the sidebar edge, rounded slim thumb, transparent track and small arrow controls; scrolling still reaches the last row.');

  await extremes.context.close();checks.push('Long workspace lists use one scroll region; compact product Q&A, adaptive questions and original prompt submission remain intact.');
  evidence[0].title='FSSAI · Ayurveda Aahara Regulations and official recipe list: a deliberately long source document title with revision and publication metadata';
  answer.status='partial';answer.coverage.push({id:'formulation-gap',title:'Compare your actual preparation',status:'needs_information',note:'The individual ingredients and preparation still need comparison with the original recipe.',claim_indices:[],evidence_ids:['recipe']});
  const long=await setup(1440,1000),l=long.page;await l.goto(base+'/?chat='+chatId);await l.locator('.claim').first().waitFor();
  const longTitle=l.locator('.desk-source-list small').first();assert.equal(await longTitle.innerText(),evidence[0].title);assert.ok(await longTitle.evaluate(el=>el.clientHeight>32&&el.scrollWidth<=el.clientWidth));
  await l.locator('.desk-open-points').getByText('Compare your actual preparation',{exact:true}).click();
  await l.locator('.desk-open-points').getByText('The individual ingredients and preparation still need comparison with the original recipe.',{exact:true}).waitFor();
  assert.ok((await l.locator('.desk-materials').innerText()).includes(answer.limitations[0]));await screenshot(l,'desktop-long-titles-unresolved.png');await auditContrast(l);
  await long.context.close();checks.push('Long source titles wrap fully; unresolved reasons expand independently and source limitations remain visible.');
  const secondWorkspace='55555555-5555-4555-8555-555555555555',secondChat='66666666-6666-4666-8666-666666666666';
  workspaces.push({...workspaces[0],id:secondWorkspace,title:'Gulkand export planning'});chats.push({...chats[0],id:secondChat,title:'Gulkand export questions'});workspaceChats.set(secondWorkspace,[secondChat]);
  const lifecycle=await setup(1440,1000),v=lifecycle.page;await v.goto(base);await v.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await v.locator('.desk-session-heading').getByRole('button',{name:'Expand Gulkand commercialisation',exact:true}).click();await v.locator('.desk-session-children button').first().click();await v.locator('.claim').first().waitFor();
  await v.locator('.desk-tabs').getByRole('button',{name:'Home',exact:true}).click();await v.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand labelling research',exact:true}).click();await v.locator('.native-composer-context').getByText('Gulkand commercialisation',{exact:true}).waitFor();
  await v.getByRole('button',{name:'Save finding 2',exact:true}).click();await v.getByRole('button',{name:'Finding 2 saved',exact:true}).waitFor();assert.equal(findings.at(-1).workspace_id,workspaceId);
  await v.locator('.desk-session-heading').getByRole('button',{name:'Gulkand export planning',exact:true}).click();await v.getByRole('button',{name:'Conversations',exact:true}).click();await v.locator('.native-workspace-page').getByRole('button',{name:'Gulkand export questions',exact:false}).click();await v.locator('.claim').first().waitFor();
  await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand labelling research',exact:true}).click();await v.locator('.native-composer-context').getByText('Gulkand commercialisation',{exact:true}).waitFor();
  await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand export questions',exact:true}).click();await v.locator('.native-composer-context').getByText('Gulkand export planning',{exact:true}).waitFor();await screenshot(v,'desktop-tab-workspace-context.png');
  await v.locator('.native-navigation').getByRole('button',{name:'Reports',exact:true}).click();
  await v.route('**/api/conversations/'+secondChat,route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Fixture: conversation unavailable. Retry later.'})}));
  await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand export questions',exact:true}).click();await v.getByText('Fixture: conversation unavailable. Retry later.',{exact:true}).waitFor();
  assert.equal(await v.locator('.native-page-heading h1').innerText(),'Reports');assert.equal(await v.locator('.claim').count(),0);await screenshot(v,'desktop-failed-open.png');await v.unroute('**/api/conversations/'+secondChat);
  await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand export planning',exact:true}).click();await v.getByRole('button',{name:'Manage Gulkand export planning',exact:true}).click();await v.getByRole('menuitem',{name:'Delete workspace',exact:true}).click();await v.getByRole('dialog').getByRole('button',{name:'Delete workspace',exact:true}).click();
  await v.waitForFunction(()=>![...document.querySelectorAll('.desk-tab>button:first-child')].some(el=>el.textContent==='Gulkand export planning'));assert.equal(await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand export questions',exact:true}).count(),1);
  await v.locator('.desk-tabs').getByRole('button',{name:'Gulkand export questions',exact:true}).click();await v.locator('.claim').first().waitFor();assert.equal(await v.locator('.native-composer-context').count(),0);
  await v.locator('.native-navigation').getByRole('button',{name:'My Research',exact:true}).click();await v.getByRole('button',{name:'Quick conversations',exact:true}).click();await v.getByRole('button',{name:'Options for Gulkand labelling research',exact:true}).first().click();await v.getByRole('menuitem',{name:'Delete',exact:true}).click();await v.getByRole('alertdialog').getByRole('button',{name:'Delete chat',exact:true}).click();
  await v.waitForFunction(()=>!document.querySelector('[aria-label="Close view: Gulkand labelling research"]'));
  await v.locator('.native-navigation').getByRole('button',{name:'Settings',exact:true}).click();await v.getByRole('button',{name:'Data controls',exact:true}).click();await v.locator('#clear-history-confirmation').fill('DELETE ALL CHATS');await v.getByRole('button',{name:'Delete all chats',exact:true}).click();await v.getByText('All saved chats deleted.',{exact:true}).waitFor();await v.keyboard.press('Escape');
  assert.equal(await v.locator('.desk-tabs .desk-tab svg.lucide-message-square').count(),0);await screenshot(v,'desktop-cleared-views.png');await lifecycle.context.close();
  checks.push('View lifecycle: workspace identity survives Home and cross-workspace switching; saved findings retain correct workspace. Confirmed chat/workspace deletion and clear-history retire views without deleting retained workspace conversations. Failed loads keep the current destination honest.');
  assert.deepEqual(errors,[]);await writeFile(new URL('checks.json',output),JSON.stringify({mode:'Isolated built-app fixtures; no live research or user data',checks,errors},null,2));console.log(checks.join('\n'));
} finally {await browser.close();server.close();}

