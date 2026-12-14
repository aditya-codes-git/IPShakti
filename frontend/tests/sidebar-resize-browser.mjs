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

const output = new URL('../../planning/sidebar-resize/evidence/', import.meta.url);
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
  const bounds = await page.evaluate(() => ({ width: innerWidth, doc: document.documentElement.scrollWidth, send: document.querySelector('[aria-label="Send question"],.native-start-research')?.getBoundingClientRect().toJSON(), height: innerHeight,composer:document.querySelector('.composer')?.getBoundingClientRect().toJSON() }));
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

async function width(page,expected){await page.waitForFunction(expected=>Math.abs(document.querySelector('.sidebar').getBoundingClientRect().width-expected)<.5,expected);}
async function beginDrag(page){const handle=page.getByRole('separator',{name:'Resize sidebar',exact:true}),box=await handle.boundingBox();const initial=await page.locator('.sidebar').evaluate(el=>el.getBoundingClientRect().width);const x=box.x+box.width/2,y=box.y+100;await page.mouse.move(x,y);await page.mouse.down();return async value=>{await page.mouse.move(x+value-initial,y);};}
async function release(page){await page.mouse.up();assert.notEqual(await page.evaluate(()=>document.body.style.userSelect),'none');}
function saved(page){return page.evaluate(()=>JSON.parse(localStorage.getItem('ipshakti-sidebar-layout')));}
try {
  const desktop=await setup(1440,1000),p=desktop.page;await p.goto(base);await p.getByRole('heading',{name:/Give your ideas/}).waitFor();
  await width(p,250);assert.deepEqual(await saved(p),null);
  const handle=p.getByRole('separator',{name:'Resize sidebar',exact:true});assert.equal(await handle.evaluate(el=>el.getBoundingClientRect().width),6);
  await handle.hover();await p.waitForFunction(()=>Number(getComputedStyle(document.querySelector('.sidebar-resize-handle'),'::after').opacity)>.5);assert.equal(await handle.evaluate(el=>getComputedStyle(el).cursor),'ew-resize');
  const resize=await beginDrag(p);await resize(320);await width(p,320);
  assert.equal(await p.evaluate(()=>document.body.style.userSelect),'none');assert.equal(await p.locator('.sidebar').evaluate(el=>getComputedStyle(el).transitionDuration),'0s');assert.equal(await handle.getAttribute('aria-valuenow'),'320');
  assert.equal(await p.locator('.main-panel').evaluate(el=>el.getBoundingClientRect().left),320);await release(p);assert.deepEqual(await saved(p),{width:320,collapsed:false});await fits(p,'Resized home');await screenshot(p,'desktop-expanded-320.png');
  await p.getByRole('button',{name:'Collapse sidebar',exact:true}).click();await width(p,64);
  assert.equal(await p.locator('.sidebar-inner').getAttribute('inert'),'');assert.equal(await p.locator('.sidebar-rail .account-identity').evaluate(el=>getComputedStyle(el).display),'none');
  for(const label of ['Expand sidebar','New research','Search','Home','My Research','Source Library','Saved Findings','Reports','Settings']){await p.mouse.move(500,500);await p.locator('.sidebar-rail').getByRole('button',{name:label,exact:true}).hover();await p.getByRole('tooltip',{name:label,exact:true}).waitFor({timeout:2500});if(label==='Expand sidebar')await p.screenshot({path:fileURLToPath(new URL('desktop-expand-tooltip.png',output)),fullPage:false});}
  await p.screenshot({path:fileURLToPath(new URL('desktop-collapsed-tooltip.png',output)),fullPage:false});
  await p.getByRole('button',{name:'Expand sidebar',exact:true}).click();await width(p,320);
  await p.reload();await p.getByRole('heading',{name:/Give your ideas/}).waitFor();await width(p,320);
  await p.getByRole('button',{name:'Collapse sidebar',exact:true}).click();await width(p,64);await p.reload();await p.getByRole('heading',{name:/Give your ideas/}).waitFor();await width(p,64);
  const outward=await beginDrag(p);await outward(230);await width(p,230);await release(p);assert.deepEqual(await saved(p),{width:230,collapsed:false});
  const hysteresis=await beginDrag(p);await hysteresis(209);await width(p,64);await hysteresis(216);await width(p,64);await hysteresis(222);await width(p,222);await hysteresis(211);await width(p,211);await hysteresis(209);await width(p,64);await release(p);
  assert.deepEqual(await saved(p),{width:230,collapsed:true});await p.getByRole('button',{name:'Expand sidebar',exact:true}).click();await width(p,230);
  const maximum=await beginDrag(p);await maximum(900);await width(p,360);await release(p);
  await handle.focus();await p.keyboard.press('ArrowLeft');await width(p,350);await p.keyboard.press('Shift+ArrowLeft');await width(p,330);await p.keyboard.press('Home');await width(p,210);await p.keyboard.press('ArrowLeft');await width(p,64);await p.keyboard.press('ArrowRight');await width(p,210);await p.keyboard.press('End');await width(p,360);
  await p.setViewportSize({width:1120,height:810});await fits(p,'Compact desktop at maximum sidebar width');await screenshot(p,'compact-desktop-360.png');await p.setViewportSize({width:1440,height:1000});
  await p.keyboard.press('Enter');await width(p,64);await p.keyboard.press('Space');await width(p,360);
  assert.equal(await handle.getAttribute('aria-valuenow'),'360');assert.equal(await handle.getAttribute('aria-orientation'),'vertical');
  const cancel=await beginDrag(p);await cancel(280);await width(p,280);await p.keyboard.press('Escape');await width(p,360);await p.mouse.up();assert.notEqual(await p.evaluate(()=>document.body.style.userSelect),'none');assert.deepEqual(await saved(p),{width:360,collapsed:false});
  const interrupted=await beginDrag(p);await interrupted(300);await width(p,300);await p.evaluate(()=>window.dispatchEvent(new Event('blur')));await p.mouse.up();assert.deepEqual(await saved(p),{width:300,collapsed:false});assert.notEqual(await p.evaluate(()=>document.body.style.cursor),'ew-resize');
  await p.getByRole('button',{name:'Switch to dark theme',exact:true}).click();await screenshot(p,'desktop-dark-300.png');
  const mobileDrag=await beginDrag(p);await mobileDrag(280);await width(p,280);await p.setViewportSize({width:390,height:844});await p.mouse.up();await p.waitForFunction(()=>document.body.style.userSelect!=='none');
  assert.equal(await handle.isVisible(),false);await p.getByRole('button',{name:'Open navigation',exact:true}).click();await p.getByRole('button',{name:'Close navigation',exact:true}).waitFor();assert.ok(await p.getByRole('dialog').getByRole('button',{name:'Home',exact:true}).isVisible());await screenshot(p,'mobile-drawer.png');await p.getByRole('button',{name:'Close navigation',exact:true}).click();await fits(p,'Mobile after resizing');
  await p.setViewportSize({width:1440,height:1000});await width(p,280);await p.getByRole('button',{name:'Switch to light theme',exact:true}).click();await screenshot(p,'desktop-resize-finished.png');
  checks.push('Pointer resizing is live, bounded 210–360px, collapses to 64px below minimum and reopens after 12px hysteresis.');
  checks.push('Remembered width and collapse persist across reload; button expansion restores last settled width; no width transition during drag.');
  checks.push('All collapsed navigation icons have tooltips; profile text is hidden; separator supports arrow/Shift/Home/End/Enter/Space keys.');
  checks.push('Escape rolls back, blur commits and mobile adaptation releases pointer state; selection/cursor restore; drawer and layout remain functional.');
  await desktop.context.close();
  const animated=await setup(1440,1000,'no-preference'),a=animated.page;await a.goto(base);await a.getByRole('heading',{name:/Give your ideas/}).waitFor();
  const live=await beginDrag(a);await live(300);await width(a,300);assert.equal(await a.locator('.sidebar').evaluate(el=>getComputedStyle(el).transitionDuration),'0s');await release(a);
  await a.getByRole('button',{name:'Collapse sidebar',exact:true}).click();assert.ok(await a.locator('.sidebar').evaluate(el=>parseFloat(getComputedStyle(el).transitionDuration)>.1));await width(a,64);await animated.context.close();checks.push('Normal-motion dragging has no width transition; button snapping uses a short transition.');
  const denied=await setup(1440,1000);await denied.context.addInitScript(()=>{const get=Storage.prototype.getItem,set=Storage.prototype.setItem;Storage.prototype.getItem=function(key){if(key==='ipshakti-sidebar-layout')throw new DOMException('Disabled storage','SecurityError');return get.call(this,key);};Storage.prototype.setItem=function(key,value){if(key==='ipshakti-sidebar-layout')throw new DOMException('Disabled storage','SecurityError');return set.call(this,key,value);};});
  await denied.page.goto(base);await denied.page.getByRole('heading',{name:/Give your ideas/}).waitFor();await width(denied.page,250);const deniedHandle=denied.page.getByRole('separator',{name:'Resize sidebar',exact:true});await deniedHandle.focus();await denied.page.keyboard.press('End');await width(denied.page,360);await denied.context.close();checks.push('Unavailable storage falls back safely without blocking resizing.');
  assert.deepEqual(errors,[]);await writeFile(new URL('checks.json',output),JSON.stringify({mode:'Isolated built-app fixtures, no live account/provider calls',checks,errors},null,2));console.log(checks.join('\n'));
}finally{await browser.close();server.close();}

