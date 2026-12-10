import test from 'node:test';
import assert from 'node:assert/strict';
import {renderToStaticMarkup} from 'react-dom/server';
import {UserMessage} from '../src/components/chat-answer';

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
