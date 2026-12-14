import test from 'node:test';
import assert from 'node:assert/strict';
import {renderToStaticMarkup} from 'react-dom/server';
import {TooltipProvider} from '../src/components/ui/tooltip';
import {NavigationLinks} from '../src/components/research-platform';
import {ChatAnswer,UserMessage} from '../src/components/chat-answer';

test('each assistant response provides a level-two heading before its subsections',()=>{
 const html=renderToStaticMarkup(<ChatAnswer turn={{id:'heading-check',question:'What should I check?'}} onQuestions={()=>{}} onSource={()=>{}} onRetry={()=>{}} needsFacts={false} busy={true}/>);
 const article=html.slice(html.indexOf('<article'));
 assert.match(article,/<h2 class="sr-only">IPShakti response<\/h2>/);
 assert.ok(article.indexOf('<h2')<article.indexOf('assistant-body'));
});

test('user prompts remain paragraphs, preserve newlines and escape markup',()=>{
 const html=renderToStaticMarkup(<UserMessage question={'A long product question\n<script>alert(1)</script>'}/>);
 assert.match(html,/user-bubble/);assert.match(html,/native-user-question/);assert.match(html,/&lt;script&gt;/);assert.ok(!html.includes('<h2'));assert.ok(html.includes('\n'));
});
test('generated product replies retain every question and multiline answer in a compact definition list',()=>{
 const html=renderToStaticMarkup(<UserMessage question={'Product details supplied:\n1. What product?\nAnswer: Gulkand\nRose petals and sugar\n2. What claims?\nAnswer: Not sure'}/>);
 assert.equal((html.match(/<dt>/g)||[]).length,2);assert.equal((html.match(/<dd>/g)||[]).length,2);
 for(const value of ['What product?','Gulkand','Rose petals and sugar','What claims?','Not sure'])assert.ok(html.includes(value));
 assert.ok(!/<h[1-6]/.test(html));
});
test('unrecognized or incomplete summaries preserve the whole literal user message',()=>{
 const question='Product details supplied:\n1. What product?\nAnswer: Gulkand\nUnstructured extra text\n2. Incomplete';
 const html=renderToStaticMarkup(<UserMessage question={question}/>);
 assert.ok(!html.includes('<dl'));assert.ok(html.includes('2. Incomplete'));assert.ok(html.includes('Unstructured extra text'));
});

test('collapsed and expanded navigation share labels, icon order, active state and admin visibility',()=>{
 const render=(compact:boolean,current:'home'|'workspace'='workspace',admin=true)=>renderToStaticMarkup(<TooltipProvider><NavigationLinks compact={compact} current={current} onNavigate={()=>{}} onSettings={()=>{}} admin={admin?<button aria-label="Source review">Source review</button>:undefined}/></TooltipProvider>);
 const labels=(html:string)=>[...html.matchAll(/<button[^>]*aria-label="([^"]+)"/g)].map(match=>match[1]);
 assert.deepEqual(labels(render(true)),labels(render(false)));assert.deepEqual(labels(render(true)),['Home','My Research','Source Library','Saved Findings','Reports','Settings','Source review']);
 for(const compact of [true,false]){assert.match(render(compact),/aria-label="My Research" aria-current="page"/);assert.match(render(compact,'home'),/aria-label="Home" aria-current="page"/);assert.ok(!render(compact,'home',false).includes('Source review'));}
});
