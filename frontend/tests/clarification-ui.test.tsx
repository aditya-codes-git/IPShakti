import test from 'node:test';
import assert from 'node:assert/strict';
import { renderToStaticMarkup } from 'react-dom/server';
import { AdaptiveQuestions } from '../src/components/adaptive-questions';
import { ClarificationPanel } from '../src/components/clarification-panel';
import { emptyFacts } from '../src/types';

const questions=[{id:'form',question:'What does the product look like?',options:['Drink','Tablets']},
  {id:'use',question:'What will people use it for?',options:['Daily food','A health condition']},
  {id:'basis',question:'Is the recipe from an Ayurvedic book?',options:['Yes','No']}];
const noop=()=>{};

test('question panel is inline, asks one question and always allows typing and uncertainty',()=>{
  const html=renderToStaticMarkup(<ClarificationPanel questions={questions} onAnswers={noop} facts={emptyFacts}
    onChange={noop} onSubmit={noop} onDismiss={noop} busy={false}/>);
  assert.match(html,/What does the product look like/);
  assert.doesNotMatch(html,/What will people use it for/);
  assert.match(html,/Or type your answer/);
  assert.match(html,/Not sure/);
  assert.match(html,/type="radio"/);
  assert.match(html,/maxlength="250"/i);
  assert.doesNotMatch(html,/role="dialog"|aria-modal/);
});

test('saved local draft restores the current step and selected choice',()=>{
  const html=renderToStaticMarkup(<AdaptiveQuestions questions={questions} busy={false} onSubmit={noop}
    draft={{index:1,answers:{form:'Drink',use:'Daily food'},custom:{}}}/>);
  assert.match(html,/What will people use it for/);
  assert.doesNotMatch(html,/What does the product look like/);
  assert.match(html,/checked="" value="Daily food"|value="Daily food" checked=""/);
  assert.match(html,/Question.*2.*of.*3/);
});

test('last question shows final submission and text is escaped',()=>{
  const html=renderToStaticMarkup(<AdaptiveQuestions questions={questions} busy={false} onSubmit={noop}
    draft={{index:2,answers:{basis:'<script>bad</script>'},custom:{basis:'<script>bad</script>'}}}/>);
  assert.match(html,/Get answer/);
  assert.doesNotMatch(html,/<script>/);
  assert.match(html,/&lt;script&gt;/);
});

for (const options of [[], ['Not sure'], [' ','Not sure']]) {
  test('free-text questions omit radios when options are empty or only uncertainty',()=>{
    const html=renderToStaticMarkup(<AdaptiveQuestions questions={[{id:'claim',question:'What wording appears on the label?',options}]}
      busy={false} onSubmit={noop}/>);
    assert.match(html,/<textarea/);
    assert.match(html,/>Type your answer</);
    assert.doesNotMatch(html,/type="radio"|Not sure|Or type your answer/);
  });
}
