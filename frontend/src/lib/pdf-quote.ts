export type PdfTextRun = { str: string; hasEOL: boolean };
const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' });

function normalizeWithPositions(text: string) {
  let value = '';
  const positions: { start: number; end: number }[] = [];
  let offset = 0;
  for (const { segment } of graphemes.segment(text)) {
    const end = offset + segment.length;
    const normalized = segment.normalize('NFC').replace(/[\uFB00-\uFB06]/gu, ligature => ligature.normalize('NFKC'));
    for (const char of normalized) {
      if (/\s/u.test(char)) {
        if (value && !value.endsWith(' ')) {
          value += ' ';
          positions.push({ start: offset, end });
        }
      } else {
        value += char;
        for (let index = 0; index < char.length; index++) positions.push({ start: offset, end });
      }
    }
    offset = end;
  }
  return { value: value.trimEnd(), positions };
}

export function locatePdfQuote(runs: PdfTextRun[], quote: string) {
  const text = runs.map(run => run.str + (run.hasEOL ? '\n' : '')).join('');
  const { value, positions } = normalizeWithPositions(text);
  const target = normalizeWithPositions(quote).value;
  if (target.length < 15) return [];
  const matches = [];
  let index = value.indexOf(target);
  while (index !== -1) {
    const start = positions[index].start;
    const end = positions[index + target.length - 1].end;
    let offset = 0;
    const pieces = runs.flatMap((run, runIndex) => {
      const from = Math.max(start - offset, 0);
      const to = Math.min(end - offset, run.str.length);
      offset += run.str.length + Number(run.hasEOL);
      return from < to ? [{ runIndex, from, to }] : [];
    });
    matches.push(pieces);
    if (matches.length > 1) break;
    index = value.indexOf(target, index + 1);
  }
  return matches;
}
