import { useEffect, useMemo, useState } from 'react';
import type { Answer } from '@/types';

// Reveal only the completed, verified server response. No unverified tokens are shown.
export function useAnswerReveal(answer: Answer | undefined, reducedMotion: boolean | null, messageOverride?: string) {
  const message = messageOverride ?? answer?.message ?? '';
  const total = answer ? message.length + answer.claims.reduce((sum, claim) => sum + claim.text.length, 0) : 0;
  const wordEnds = useMemo(() => {
    const ends: number[] = [];
    let offset = 0;
    for (const block of answer ? [message, ...answer.claims.map(claim => claim.text)] : []) {
      for (const match of block.matchAll(/\S+\s*/gu)) ends.push(offset + match.index + match[0].length);
      offset += block.length;
    }
    return ends;
  }, [answer, message]);
  const [progress, setProgress] = useState({ id: '', count: 0 });
  const count = reducedMotion ? total : progress.id === answer?.request_id ? progress.count : 0;

  useEffect(() => {
    if (!answer || reducedMotion) return;
    let frame = 0;
    const started = performance.now();
    const wordsPerSecond = Math.max(18, wordEnds.length / 16);
    const reveal = (now: number) => {
      const words = Math.min(wordEnds.length, 1 + Math.floor((now - started) * wordsPerSecond / 1000));
      const next = words === wordEnds.length ? total : wordEnds[words - 1] ?? 0;
      setProgress({ id: answer.request_id, count: next });
      if (next < total) frame = requestAnimationFrame(reveal);
    };
    setProgress({ id: answer.request_id, count: 0 });
    frame = requestAnimationFrame(reveal);
    return () => cancelAnimationFrame(frame);
  }, [answer, reducedMotion, total, wordEnds]);

  return { count, finished: Boolean(answer) && count >= total };
}
