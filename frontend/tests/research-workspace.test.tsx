import assert from 'node:assert/strict';
import test from 'node:test';
import { renderToStaticMarkup } from 'react-dom/server';
import { EvidencePanel, ResearchContext, ResearchHome } from '../src/components/research-workspace';
import { emptyFacts, type Answer } from '../src/types';

const noop = () => {};
test('home resumes real recent conversations and safely handles an empty history', () => {
  const render = (chats: { id: string; title: string; title_status: 'ready'; updated_at: string }[]) => renderToStaticMarkup(<ResearchHome composer={<textarea aria-label="Test composer"/>} chats={chats} loading={false} busy={false} onOpenChat={noop} onSources={noop} onAsk={noop}/>);
  const empty = render([]);
  assert.match(empty, /Find a starting point/);
  assert.doesNotMatch(empty, /436 passages|13 documents|Gulkand/);
  const html = render([
    { id: 'old', title: 'Oldest chat', title_status: 'ready', updated_at: '2025-01-01' },
    { id: 'new', title: '<script>test</script>', title_status: 'ready', updated_at: '2026-12-10' },
    { id: 'middle', title: 'Second latest', title_status: 'ready', updated_at: '2026-12-09' },
  ]);
  assert.doesNotMatch(html, /Oldest chat|<script>/);
  assert.match(html, /&lt;script&gt;test&lt;\/script&gt;/);
  assert.ok(html.indexOf('&lt;script&gt;') < html.indexOf('Second latest'));
  assert.equal((html.match(/aria-label="Test composer"/g) ?? []).length, 1);
});

test('product context reports supplied facts without inventing a product or category', () => {
  assert.equal(renderToStaticMarkup(<ResearchContext facts={emptyFacts}/>), '');
  const html = renderToStaticMarkup(<ResearchContext facts={{ ...emptyFacts, intended_use: 'food', therapeutic_claims: 'no' }}/>);
  assert.match(html, /Food/); assert.match(html, /Recipe basis unknown/); assert.match(html, /No disease claims/);
  assert.doesNotMatch(html, /Gulkand|Approved|Eligible/);
});

test('evidence preview quotes only text actually contained in the selected source', () => {
  const answer = {
    status: 'answered', claims: [{ evidence_ids: ['source'], supporting_quote: 'Invented quote' }], limitations: [],
    evidence: [{ id: 'source', title: 'Official source', locator: 'Clause 1', text: 'Exact source text', url: 'https://example.test/source.pdf', version: 'Version 1' }],
  } as unknown as Answer;
  const rejected = renderToStaticMarkup(<EvidencePanel answer={answer} onSource={noop}/>);
  assert.doesNotMatch(rejected, /Invented quote|<blockquote>/);
  assert.match(rejected, /Inspect this passage/);
  answer.claims[0].supporting_quote = 'Exact source text';
  const accepted = renderToStaticMarkup(<EvidencePanel answer={answer} onSource={noop}/>);
  assert.match(accepted, /<blockquote>Exact source text<\/blockquote>/);
  assert.match(accepted, /noopener noreferrer/);
  answer.status = 'partial';
  assert.match(renderToStaticMarkup(<EvidencePanel answer={answer} onSource={noop}/>), /some points may remain unresolved/);
});
