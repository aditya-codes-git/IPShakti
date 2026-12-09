import test from 'node:test';
import assert from 'node:assert/strict';
import { clarificationSummary } from '../src/lib/clarifications.ts';

test('details are a new user message, not a duplicate of the original question',()=>{
  const questions=[{id:'purpose',question:'How will people use it?',options:[]}];
  const result=clarificationSummary(questions,[{question_id:'purpose',answer:'A daily herbal drink.'}]);
  assert.match(result,/How will people use it\?/);
  assert.match(result,/A daily herbal drink\./);
  assert.doesNotMatch(result,/Which regulatory category/);
});

test('custom answers and uncertainty remain literal and follow server question order',()=>{
  const questions=[{id:'use',question:'What is its use?',options:[]},{id:'basis',question:'What is its basis?',options:[]}];
  assert.equal(clarificationSummary(questions,[{question_id:'basis',answer:'Not sure'},{question_id:'use',answer:'Food'}]),
    'Product details supplied:\n1. What is its use?\nAnswer: Food\n2. What is its basis?\nAnswer: Not sure');
});

test('incomplete, duplicate, foreign and oversized replies cannot be submitted',()=>{
  const questions=[{id:'purpose',question:'What is its use?',options:[]}];
  for(const answers of [[],[{question_id:'x',answer:'yes'}],[{question_id:'purpose',answer:' '}],
    [{question_id:'purpose',answer:'a'.repeat(251)}],[{question_id:'purpose',answer:'yes'},{question_id:'purpose',answer:'no'}]]) {
    assert.throws(()=>clarificationSummary(questions,answers));
  }
});

test('four complete custom replies fit the existing saved-turn limit',()=>{
  const questions=Array.from({length:4},(_,i)=>({id:String(i),question:'q'.repeat(160),options:[]}));
  const answers=questions.map(q=>({question_id:q.id,answer:'a'.repeat(250)}));
  assert.ok(clarificationSummary(questions,answers).length<2800);
});
