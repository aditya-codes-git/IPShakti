import { useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, BookOpen, Check, Copy, ExternalLink, FileText, RotateCcw, Sparkles, Volume2, Square } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { useAnswerReveal } from '@/lib/use-answer-reveal';
import type { Evidence, Turn } from '@/types';

export function ChatAnswer({ turn, onQuestions, onSource, onRetry, needsFacts, busy, speaking = false, onSpeak }: {
  turn: Turn; onQuestions: () => void;
  onSource: (source: Evidence, notes?: string[]) => void; onRetry: () => void; needsFacts: boolean; busy: boolean;
  speaking?: boolean; onSpeak?: () => void;
}) {
  const reducedMotion = useReducedMotion();
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const answer = turn.answer;
  const { count, finished } = useAnswerReveal(answer, turn.restored ? true : reducedMotion);
  const sectionReveal = {
    hidden: { height: 0, opacity: 0, y: 6 },
    visible: {
      height: 'auto', opacity: 1, y: 0,
      transition: { duration: reducedMotion ? 0 : 0.38, ease: [0.22, 1, 0.36, 1] as const },
    },
  };
  // One full-document link per URL, even when several retrieved clauses cite it.
  const documents = [...new Map((answer?.evidence ?? []).map(source => [source.url, source])).values()];

  async function copyAnswer() {
    if (!answer) return;
    const text = [answer.message, ...answer.claims.map(claim => claim.text), ...(answer.coverage ?? []).map(issue => `${issue.title}: ${issue.note}`), ...answer.evidence.map(source => `${source.title}, ${source.locator}\n${source.url}`)].join('\n\n');
    try { await navigator.clipboard.writeText(text); setCopied(true); setCopyError(false); }
    catch { setCopyError(true); }
  }

  return <motion.section className="turn" initial={{ opacity: 0, y: reducedMotion ? 0 : 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reducedMotion ? 0 : 0.2 }}>
    <div className="user-message" aria-label="Your message"><div className="user-bubble"><p>{turn.question}</p></div></div>
    {turn.label && <details className="confirmed-label"><summary>Confirmed label details{turn.label.product_name ? ` · ${turn.label.product_name}` : ''}</summary><p>{turn.label.label_text}</p><small>Photos were not retained. These are user-confirmed observations, not official legal sources.</small></details>}
    <article lang={answer?.language ?? 'en'} className="assistant-message" aria-label="IPShakti response" aria-busy={!turn.error && !finished}>
      <div className="assistant-heading" lang="en"><span className="assistant-avatar"><Sparkles size={18}/></span><strong>IPShakti</strong>
        {answer && <Badge variant="outline" className="answer-status">{!finished ? 'Writing response…' : ({ answered: 'Sources attached', clarification: 'More context needed', abstained: 'Answer withheld', unavailable: 'Service unavailable' } as Record<string, string>)[answer.status]}</Badge>}
      </div>
      <div className="assistant-body">
        {turn.error ? <div className="notice" role="alert">{turn.error}</div> : answer ? <>
          <p className={`answer-message ${count < answer.message.length ? 'is-writing' : ''}`}>{answer.message.slice(0, count)}</p>

          {answer.claims.map((claim, index) => {
            const issue = answer.coverage?.find(item => item.claim_indices.includes(index));
            const previousIssue = answer.coverage?.find(item => item.claim_indices.includes(index - 1));
            const start = answer.message.length + answer.claims.slice(0, index).reduce((sum, item) => sum + item.text.length, 0);
            const visible = Math.max(0, Math.min(claim.text.length, count - start));
            return visible > 0 && <div className="claim" key={index}>{issue && issue.id !== previousIssue?.id && <h3 className="claim-issue-heading">{issue.title}</h3>}<p className={visible < claim.text.length ? 'is-writing' : ''}>{claim.text.slice(0, visible)}</p>{visible === claim.text.length && <motion.div className="citation-chips" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} transition={{ duration: reducedMotion ? 0 : 0.28 }} style={{ overflow: "hidden" }}>{claim.evidence_ids.map(id => {
            const source = answer.evidence.find(item => item.id === id);
            return source && <Button key={id} size="sm" variant="secondary" className="citation-button" onClick={() => onSource(source, answer.limitations)}><BookOpen size={13}/>{source.locator}<ArrowRight size={12}/></Button>;
          })}</motion.div>}</div>;
          })}
          {finished && <motion.div className="response-extras" initial="hidden" animate="visible" variants={{ hidden: {}, visible: { transition: { staggerChildren: reducedMotion ? 0 : 0.16, delayChildren: reducedMotion ? 0 : 0.08 } } }}>
            {!!answer.coverage?.length && <motion.section className="issue-coverage response-reveal-section" variants={sectionReveal} aria-label="Answer coverage"><h3>Coverage and remaining checks</h3><p className="coverage-intro">A source-backed point is not confirmation that every requirement has been checked.</p>{answer.coverage.map(issue => <div className="coverage-item" key={issue.id}><div className="coverage-item-heading"><strong>{issue.title}</strong><Badge variant="outline">{({supported_points:'Supported points',partial:'Partial coverage',needs_information:'Details still needed',coverage_gap:'Source gap',not_answered:'Not answered'} as Record<string,string>)[issue.status]}</Badge></div><p>{issue.note}</p></div>)}</motion.section>}
            {!!answer.fact_notes?.length && <motion.details className="question-fact-notes response-reveal-section" variants={sectionReveal}><summary>Details read from your question</summary>{answer.fact_notes.map((note,index) => <p key={index}>{note}</p>)}</motion.details>}
            {answer.review && <motion.section className="label-review-result response-reveal-section" variants={sectionReveal}><h3>Packaging review</h3><p className="review-scope">{answer.review.scope}</p>{answer.review.findings.map((finding,index) => <div className="review-finding" key={index}><Badge variant="outline">{({potential_issue:'Potential issue',needs_information:'Check details',observed:'Observed',not_checked:'Not checked'} as Record<string,string>)[finding.status] ?? 'Review note'}</Badge><strong>{finding.observation}</strong><p>{finding.explanation}</p><div className="citation-chips">{finding.evidence_ids.map(id => { const source = answer.evidence.find(item => item.id === id); return source && <Button key={id} size="sm" variant="secondary" onClick={() => onSource(source,answer.limitations)}><BookOpen size={13}/>{source.locator}</Button>; })}</div></div>)}</motion.section>}
            {answer.classification.category !== 'Not yet classified' && <motion.div className="response-reveal-section" variants={sectionReveal}><div className="classification"><span className="section-label">Provisional product route</span><strong>{answer.classification.category}</strong><p>{answer.classification.rationale}</p></div></motion.div>}
            {answer.evidence.length > 0 && <>
              <motion.section className="response-reveal-section" variants={sectionReveal} aria-label={answer.status === 'answered' ? 'Supporting sources' : 'Retrieved sources'}><div className="evidence-section"><div className="evidence-heading"><span><BookOpen size={16}/> {answer.evidence.length} {answer.status === 'answered' ? 'supporting' : 'retrieved'} {answer.evidence.length === 1 ? 'source' : 'sources'}</span><span className="evidence-scope">Limited source snapshot</span></div></div></motion.section>
              <div className="source-list">{answer.evidence.map(source => <motion.div className="response-reveal-section" variants={sectionReveal} key={source.id}><button lang="en" className="source-card" onClick={() => onSource(source, answer.limitations)}><span className="source-icon"><BookOpen size={17}/></span><span className="source-copy"><strong>{source.locator}</strong><small>{source.title}</small></span><ArrowRight size={16}/></button></motion.div>)}</div>
              <motion.div className="response-reveal-section" variants={sectionReveal}><div className="complete-documents"><h3>Read complete documents</h3></div></motion.div>
              {documents.map(source => {
                const isPdf = /\.pdf(?:[?#]|$)/i.test(source.url);
                return <motion.div className="response-reveal-section" variants={sectionReveal} key={source.url}><div className="complete-document"><span><FileText size={16}/>{source.title}</span><Button asChild variant="outline" size="sm"><a href={source.url} target="_blank" rel="noopener noreferrer" aria-label={`${isPdf ? 'Open full PDF' : 'Open original page'}: ${source.title} (opens in a new tab)`}>{isPdf ? 'Open full PDF' : 'Open original page'}<ExternalLink size={14}/></a></Button></div></motion.div>;
              })}
              <motion.p className="complete-documents-note response-reveal-section" variants={sectionReveal}>Opens the complete source in a new tab. Answers use only the selected passages shown above.</motion.p>
            </>}
            {answer.next_steps.length > 0 && <>
              <motion.div className="response-reveal-section" variants={sectionReveal}><div className="next-steps"><span className="section-label">Official next steps</span></div></motion.div>
              {answer.next_steps.map(step => <motion.div className="response-reveal-section" variants={sectionReveal} key={step.url}><a className="next-step-link" href={step.url} target="_blank" rel="noopener noreferrer">{step.label}<ExternalLink size={15}/></a></motion.div>)}
            </>}
            {needsFacts && <motion.div className="response-reveal-section" variants={sectionReveal}><Button variant="outline" disabled={busy} onClick={onQuestions}>Answer product questions<ArrowRight size={16}/></Button></motion.div>}
            <motion.div className="response-reveal-section" variants={sectionReveal}><div className="answer-footer"><span>{answer.jurisdiction}<span className="meta-dot">·</span>{turn.seconds?.toFixed(1)}s{answer.routing?.used_provider && <span className="model-label" title={`${answer.routing.difficulty ?? ''} question${answer.routing.capacity_fallback ? ' · capacity fallback' : answer.routing.quality_escalation ? ' · escalated after validation' : ''}`}>{answer.routing.source_excerpt_fallback ? 'Source excerpts' : answer.routing.used_provider === 'nvidia' ? 'Nemotron' : answer.routing.used_provider === 'groq' ? 'GPT-OSS 120B' : ''}</span>}</span><div className="answer-actions">
              {onSpeak && answer.status === 'answered' && answer.claims.length > 0 && (answer.language ?? 'en') === 'en' && <Tooltip><TooltipTrigger asChild><Button variant="ghost" size="icon" aria-label={speaking ? 'Stop reading answer' : 'Read answer aloud'} onClick={onSpeak}>{speaking ? <Square size={15}/> : <Volume2 size={17}/>}</Button></TooltipTrigger><TooltipContent>{speaking ? 'Stop' : 'Read aloud'}</TooltipContent></Tooltip>}
              {answer.claims.length > 0 && <Tooltip><TooltipTrigger asChild><Button variant="ghost" size="icon" aria-label={copied ? 'Answer copied' : 'Copy answer'} onClick={() => void copyAnswer()}>{copied ? <Check size={16}/> : <Copy size={16}/>}</Button></TooltipTrigger><TooltipContent>{copied ? 'Copied' : 'Copy answer'}</TooltipContent></Tooltip>}
              {(answer.status === 'unavailable' || answer.language_status === 'translation_unavailable') && <Button variant="ghost" size="sm" disabled={busy} onClick={onRetry}><RotateCcw size={14}/>Retry</Button>}
            </div></div></motion.div>
          </motion.div>}
          {copyError && <p className="copy-error" role="status">Clipboard unavailable. Select the answer text to copy it.</p>}
        </> : <div className="thinking" role="status"><span className="thinking-dots"><i/><i/><i/></span>Checking context and sources…</div>}
        {turn.error && <Button variant="outline" size="sm" disabled={busy} className="retry-button" onClick={onRetry}><RotateCcw size={14}/>Try again</Button>}
      </div>
    </article>
  </motion.section>;
}
