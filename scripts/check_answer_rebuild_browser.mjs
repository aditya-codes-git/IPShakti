/** Real local React client and candidate answers. Auth and storage are browser fixtures. */
import { chromium } from '../tmp/ui-proof/node_modules/playwright/index.mjs';
import { writeFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import assert from 'node:assert/strict';

const base = 'http://127.0.0.1:8769';
const user = { id: randomUUID(), email: 'preview@example.test', aud: 'authenticated', role: 'authenticated',
  app_metadata: {}, user_metadata: {}, created_at: '2026-01-01T00:00:00Z' };
const exp = Math.floor(Date.now()/1000)+3600;
const payload = Buffer.from(JSON.stringify({sub:user.id,exp})).toString('base64url');
const session = { access_token: `eyJhbGciOiJIUzI1NiJ9.${payload}.fixture`, refresh_token:'fixture',
  expires_at:exp, expires_in:3600, token_type:'bearer', user };
const browser = await chromium.launch({headless:true, executablePath:process.env.EDGE_PATH ||
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
const turns = [], errors = [];
try {
  const page = await browser.newPage({reducedMotion:'reduce'});
  await page.addInitScript(value => localStorage.setItem('sb-ui-fixture-auth-token', JSON.stringify(value)), session);
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', async route => {
    const request = route.request();
    const url = new URL(request.url());
    const json = (value, status=200) => route.fulfill({status, json:value});
    if (url.hostname === 'ui-fixture.supabase.co') return json(user);
    if (url.origin !== base) return route.abort();
    if (!url.pathname.startsWith('/api/')) return route.continue();
    if (url.pathname === '/api/auth/config') return json({url:'https://ui-fixture.supabase.co',publishable_key:'fixture'});
    if (url.pathname === '/api/health') return json({generation_configured:true,database_configured:true,features:{}});
    if (url.pathname === '/api/research/workspaces') return json({workspaces:[]});
    if (url.pathname === '/api/research/findings') return json({findings:[]});
    if (url.pathname === '/api/sources') return json({sources:[],indexed_passages:1524});
    if (url.pathname === '/api/conversations') {
      if (request.method() === 'GET') return json({conversations:[],has_more:false});
      return json({id:request.postDataJSON().conversation_id,title:'Local preview',title_status:'ready',updated_at:new Date().toISOString()});
    }
    const match = url.pathname.match(/^\/api\/conversations\/([^/]+)\/turns$/);
    if (match) {
      const data = request.postDataJSON();
      const response = await fetch(`${base}/preview/${match[1]}`, {
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),
      });
      const value = await response.json();
      turns.push({request:data,...value,http:response.status});
      return json(value.answer ?? value,response.status);
    }
    return json({items:[],enabled:false});
  });
  await page.goto(base);
  const send = async message => {
    await page.locator('#question').fill(message);
    await page.getByRole('button',{name:'Send question',exact:true}).click();
  };
  const question = 'I am making a botanical balm in my workshop. Which product category and licensing authority should I start with?';
  await send(question);
  await page.getByRole('article',{name:'IPShakti response'}).first().waitFor({timeout:60000});
  for (let i=0; i<65 && !turns[0]; i++) await page.waitForTimeout(1000);
  assert.ok(turns[0]?.answer, 'Expected live candidate answer through React');
  const first = turns[0].answer;
  const missing = first.clarification_questions[0]?.question;
  assert.ok(missing, 'Candidate should surface a material clarification on the ambiguous request');
  await page.getByText(missing,{exact:true}).first().waitFor({timeout:10000});
  const reply = 'For massage on intact skin only. The label will say it moisturises skin and will make no disease treatment claims.';
  if (first.status === 'clarification') {
    const adaptive = page.locator('.adaptive-questions textarea, .adaptive-question textarea').first();
    if (await adaptive.count()) {
      await adaptive.fill(reply);
      await page.getByRole('button',{name:'Get answer',exact:true}).click();
    } else {
      await send(reply);
    }
  } else {
    await send(reply);
  }
  for (let i=0;i<65 && !turns[1];i++) await page.waitForTimeout(1000);
  assert.ok(turns[1]?.answer, 'Expected live response to clarification');
  assert.equal(turns[1].answer.status,'answered');
  assert.ok(turns[1].answer.claims.length);
  assert.ok(!turns[1].answer.clarification_questions.some(q=>q.question===missing));
  await page.getByRole('article',{name:'IPShakti response'}).nth(1).waitFor();
  await page.screenshot({path:'tmp/answer-rebuild-browser.png'});
  assert.deepEqual(errors,[]);
} finally {
  await writeFile('tmp/answer-rebuild-browser.json',JSON.stringify({turns,errors},null,2));
  await browser.close();
}

