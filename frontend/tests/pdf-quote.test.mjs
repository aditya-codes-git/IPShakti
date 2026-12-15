import { test } from 'node:test';
import assert from 'node:assert/strict';
import { locatePdfQuote } from '../src/lib/pdf-quote.ts';

test('maps an exact span through PDF line wrapping and ligatures', () => {
  const runs = [{ str: 'The oﬃce shall ', hasEOL: true }, { str: 'review the request.', hasEOL: false }];
  assert.deepEqual(locatePdfQuote(runs, 'office shall review the request'), [[
    { runIndex: 0, from: 4, to: 15 }, { runIndex: 1, from: 0, to: 18 },
  ]]);
});

test('returns ambiguity and refuses altered wording', () => {
  const runs = [{ str: 'The office shall review.', hasEOL: true }, { str: 'The office shall review.', hasEOL: false }];
  assert.equal(locatePdfQuote(runs, 'The office shall review.').length, 2);
  assert.deepEqual(locatePdfQuote(runs, 'The office may review.'), []);
});
