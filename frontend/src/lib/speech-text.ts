// Keep legal wording intact; prefer sentence boundaries over fixed-size cuts.
export function sentenceChunks(text: string, maximum = 280) {
  const sentences = text.match(/[^.!?।]+(?:[.!?।]+[”"']*|$)/gu) ?? [text];
  const chunks: string[] = [];
  let current = '';
  for (const sentence of sentences) {
    for (const word of sentence.trim().split(/\s+/u)) {
      if (!word) continue;
      if (current && current.length + word.length + 1 > maximum) { chunks.push(current); current = ''; }
      current += (current ? ' ' : '') + word;
    }
    if (current.length >= 150 || chunks.length === 0) { chunks.push(current); current = ''; }
  }
  if (current) chunks.push(current);
  return chunks;
}
