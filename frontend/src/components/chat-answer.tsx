import { useEffect, useId, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, BookOpen, Bookmark, Check, ChevronDown, Copy, ExternalLink, FileText, RotateCcw, Volume2, Square } from 'lucide-react';
import { ThoughtLine } from './thought-line';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { useAnswerReveal } from '@/lib/use-answer-reveal';
import type { Evidence, Turn } from '@/types';

export function ChatAnswer({ turn, onQuestions, onSource, onRetry, needsFacts, busy, speaking = false, onSpeak, onRevealComplete, onSaveFinding, savedIndices=[] }: {
  turn: Turn; onQuestions: () => void;
  onSource: (source: Evidence, notes?: string[], quotes?: string[], pdf?: boolean) => void; onRetry: () => void; needsFacts: boolean; busy: boolean;
  speaking?: boolean; onSpeak?: (claimIndex?:number) => void;
  onRevealComplete?: (turnId: string) => void;
  onSaveFinding?: (index:number)=>void; savedIndices?:number[];
}) {
  const reducedMotion = useReducedMotion();
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const [sourceChoice, setSourcesOpen] = useState<boolean | null>(null);
  const sourcesOpen = sourceChoice ?? (turn.answer?.status === 'unavailable');
  const sourcePanelId = useId();
  const answer = turn.answer;
  const replies = turn.clarification_reply?.answers;
  const shortReply = replies?.length === 1 && replies[0].question_id.startsWith('review_')
    ? replies[0].answer : undefined;
  // Hide only the generic success preamble, never partial-answer or failure notices.
  const intro = answer?.status === 'answered' && answer.claims.length &&
    ['Source-backed orientation for your selected jurisdiction.', 'Information from the available sources.'].includes(answer.message)
    ? '' : answer?.message ?? '';
  const hasClassification = answer && !['Not yet classified', 'Unspecified'].includes(answer.classification.category);
  const { count, finished } = useAnswerReveal(answer, turn.restored ? true : reducedMotion, intro);
  useEffect(() => { if (finished && answer) onRevealComplete?.(turn.id); }, [finished, answer, turn.id, onRevealComplete]);
  const sectionReveal = {
    hidden: { height: 0, opacity: 0, y: 4 },
    visible: { height: 'auto', opacity: 1, y: 0, transition: { duration: reducedMotion ? 0 : .25 } },
  };
  // One full-document link per URL, even when several retrieved clauses cite it.
  const quotesFor = (source: Evidence) => (answer?.claims ?? []).filter(claim => claim.evidence_ids.includes(source.id)).flatMap(claim => claim.citation_spans?.[source.id] ?? [claim.supporting_quote]);
  const documents = [...new Map((answer?.evidence ?? []).map(source => [source.url, source])).values()];
  const remaining = answer?.coverage?.filter(issue => issue.status !== 'supported_points') ?? [];

  async function copyAnswer() {
    if (!answer) return;
    const text = [intro, ...answer.claims.map(claim => claim.text), ...(answer.coverage ?? []).map(issue => `${issue.title}: ${issue.note}`), ...(answer.review?[answer.review.scope,...answer.review.findings.map(item=>[item.observation,item.observed_text,item.explanation,...(item.missing_evidence??[])].filter(Boolean).join('\n'))]:[]), ...answer.evidence.map(source => `${source.title}, ${source.locator}\n${source.url}`)].filter(Boolean).join('\n\n');
    try { await navigator.clipboard.writeText(text); setCopied(true); setCopyError(false); }
    catch { setCopyError(true); }
  }

  return <motion.section className="turn answer-clean" initial={{ opacity: 0, y: reducedMotion ? 0 : 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reducedMotion ? 0 : .2 }}>
    <UserMessage question={shortReply ?? turn.question}/>
    {turn.label && <details className="confirmed-label"><summary>Confirmed label details{turn.label.product_name ? ` · ${turn.label.product_name}` : ''}</summary><p>{turn.label.label_text}</p><small>Photos were not retained. These are user-confirmed observations, not official legal sources.</small></details>}
    <article lang={answer?.language ?? 'en'} className="assistant-message" aria-label="IPShakti response" aria-busy={!turn.error && !finished}>
      <h2 className="sr-only">IPShakti response</h2>
      <div className="assistant-body">
        {!turn.error && <ThoughtLine working={!answer} label={turn.progress||'Preparing your research…'} steps={turn.trace??[]} elapsed={turn.seconds} answer={answer} heavy={turn.trace?.includes('Researching a multi-part question…')||answer?.routing?.difficulty==='complex'}/>}
        {turn.context_notice && !(answer?.status === 'clarification' && turn.context_notice.startsWith('Product facts changed')) && <p className="notice" role="status">{turn.context_notice}</p>}
        {turn.error ? <div className="notice" role="alert">{turn.error}</div> : answer ? <>
          {intro && <p className={`answer-message ${count < intro.length ? 'is-writing' : ''}`}>{intro.slice(0, count)}</p>}
          {answer.evidence_status === 'Public archive evidence' && <p className="notice">{({ hi: 'इस उत्तर में दिनांकित सरकारी स्रोत हैं। कार्रवाई से पहले स्रोत का संस्करण और बाद के बदलाव जाँचें।', mr: 'या उत्तरात दिनांकित अधिकृत स्रोत आहेत. कृती करण्यापूर्वी स्रोताची आवृत्ती व नंतरचे बदल तपासा.', 'hi-Latn': 'Is jawab mein tareekh wale adhikarik srot hain. Karvai se pehle srot ka version aur baad ke badlav jaanchein.' })[answer.language as 'hi' | 'mr' | 'hi-Latn'] ?? 'Includes dated public-source snapshots. Check the cited version and any later changes before acting.'}</p>}
          {answer.claims.map((claim, index) => {
            const issue = answer.coverage?.find(item => item.claim_indices.includes(index));
            const previousIssue = answer.coverage?.find(item => item.claim_indices.includes(index - 1));
            const start = intro.length + answer.claims.slice(0, index).reduce((sum, item) => sum + item.text.length, 0);
            const visible = Math.max(0, Math.min(claim.text.length, count - start));
            return visible > 0 && <div className="claim" key={index}>
              {issue && issue.id !== previousIssue?.id && <h3 className="claim-issue-heading">{issue.title}</h3>}
              <p className={visible < claim.text.length ? 'is-writing' : ''}>{claim.text.slice(0, visible)}{visible === claim.text.length && <motion.span className="inline-citations" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: reducedMotion ? 0 : .2 }}>{claim.evidence_ids.map(id => {
                const sourceIndex = answer.evidence.findIndex(item => item.id === id);
                const source = answer.evidence[sourceIndex];
                return source && <button key={id} type="button" className="citation-number" title={`${source.locator} · ${source.title}`} aria-label={`View source ${sourceIndex + 1}: ${source.locator}`} onClick={() => onSource(source, answer.limitations, claim.citation_spans?.[source.id] ?? [claim.supporting_quote])}>{sourceIndex + 1}</button>;
              })}{onSpeak&&(answer.language??'en')==='en'&&<button type="button" className="paragraph-speech" aria-label={`Read paragraph ${index+1} aloud`} onClick={()=>onSpeak(index)}><Volume2 size={14}/></button>}{onSaveFinding&&<button type="button" className="native-save-finding" aria-label={savedIndices.includes(index)?`Finding ${index+1} saved`:`Save finding ${index+1}`} disabled={busy||savedIndices.includes(index)} onClick={()=>onSaveFinding(index)}>{savedIndices.includes(index)?<Check size={14}/>:<Bookmark size={14}/>}</button>}</motion.span>}</p>
            </div>;
          })}
          {finished && <motion.div className="response-extras" initial={turn.restored || reducedMotion ? false : 'hidden'} animate="visible" variants={{ hidden: {}, visible: { transition: { staggerChildren: reducedMotion ? 0 : .08 } } }}>
            {remaining.length > 0 && <motion.section className="answer-remaining response-reveal-section" variants={sectionReveal} aria-label="Unresolved checks"><h3>Still to check</h3><ul>{remaining.map(issue => <li key={issue.id}><strong>{issue.title}</strong><p>{issue.note}</p></li>)}</ul></motion.section>}
            {answer.review && <motion.section className="label-review-result response-reveal-section" variants={sectionReveal}><h3>Packaging review</h3><p className="review-scope">{answer.review.scope}</p>{answer.review.rule_pack_status==='source_guidance'&&<p className="settings-help">Source guidance only. No independently approved checklist has been applied.</p>}{answer.review.findings.map((finding, index) => <div className="review-finding" key={index}><span className="review-finding-status">{({potential_issue:'Potential issue',needs_information:'Check details',observed:'Observed',not_checked:'Not checked'} as Record<string,string>)[finding.status] ?? 'Review note'}</span><strong>{finding.observation}</strong><p>{finding.explanation}</p>{finding.observed_text&&<blockquote><small>Confirmed label text</small><p>{finding.observed_text}</p></blockquote>}{finding.observation_source==='user_reported_facts'&&<p className="settings-help">Based on product details you supplied; exact printed wording was not established.</p>}{!!finding.region_ids?.length&&<p className="settings-help">Photo references: {finding.region_ids.join(', ')}. Photos were not retained.</p>}{!!finding.missing_evidence?.length&&<ul>{finding.missing_evidence.map((item,i)=><li key={i}>{item}</li>)}</ul>}<div className="citation-chips">{finding.evidence_ids.map(id => { const source = answer.evidence.find(item => item.id === id); return source && <Button key={id} size="sm" variant="secondary" onClick={() => onSource(source, answer.limitations)}><BookOpen size={13}/>{source.locator}</Button>; })}</div></div>)}</motion.section>}
            {(hasClassification || !!answer.fact_notes?.length) && <motion.details className="answer-context response-reveal-section" open={!answer.coverage?.length} variants={sectionReveal}><summary>Product context<ChevronDown size={14}/></summary>{hasClassification && <><strong>{answer.classification.category}</strong><p>{answer.classification.rationale}</p></>}{answer.fact_notes?.map((note, index) => <p key={index}>{note}</p>)}</motion.details>}
            {answer.evidence.length > 0 && <motion.div className="answer-reference-area response-reveal-section" variants={sectionReveal}>
              <div className="answer-reference-bar"><Button variant="ghost" size="sm" className="sources-toggle" aria-expanded={sourcesOpen} aria-controls={sourcePanelId} onClick={() => setSourcesOpen(value => !value)}><BookOpen size={15}/>{answer.status === 'answered' ? 'Sources' : 'Retrieved sources'} · {answer.evidence.length}<ChevronDown size={14} className={sourcesOpen ? 'chevron-open' : ''}/></Button>
                {documents.map(source => {
                  const label = documents.length > 1 && <span className="document-short-title"> &middot; {source.title}</span>;
                  return /\.pdf(?:[?#]|$)/i.test(source.url)
                    ? <button type="button" className="answer-document-link" key={source.url} title={source.title}
                        aria-label={`Open full PDF: ${source.title}`} onClick={() => onSource(source, answer.limitations, quotesFor(source), true)}>
                        <FileText size={14}/>Open full PDF{label}</button>
                    : <a className="answer-document-link" key={source.url} href={source.url} target="_blank" rel="noopener noreferrer"
                        title={source.title} aria-label={`Open original page: ${source.title} (opens in a new tab)`}>
                        <FileText size={14}/>Original page{label}<ExternalLink size={12}/></a>;
                })}
              </div>
              <AnimatePresence initial={false}>{sourcesOpen && <motion.section id={sourcePanelId} className="compact-source-panel" aria-label="Source passages and official links" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: reducedMotion ? 0 : .25 }} style={{ overflow: 'hidden' }}><div className="compact-source-list">{answer.evidence.map((source, index) => <button key={source.id} className="compact-source" onClick={() => onSource(source, answer.limitations, quotesFor(source))}><span className="source-number">{index + 1}</span><span><strong>{source.locator}</strong><small>{source.title}</small></span><ArrowRight size={14}/></button>)}</div></motion.section>}</AnimatePresence>
            </motion.div>}
            {answer.next_steps.length > 0 && <motion.div className="compact-official-links response-reveal-section" variants={sectionReveal}>{answer.next_steps.map(step => <a key={step.url} href={step.url} target="_blank" rel="noopener noreferrer">{step.label}<ExternalLink size={13}/></a>)}</motion.div>}
            {needsFacts && <motion.div className="response-reveal-section" variants={sectionReveal}><Button variant="outline" disabled={busy} onClick={onQuestions}>Answer product questions<ArrowRight size={16}/></Button></motion.div>}
            <motion.div className="response-reveal-section" variants={sectionReveal}><div className="answer-footer"><div className="answer-actions">
              {(answer.claims.length > 0 || !!intro) && <Tooltip><TooltipTrigger asChild><Button variant="ghost" size="icon" aria-label={copied ? 'Answer copied' : 'Copy answer'} onClick={() => void copyAnswer()}>{copied ? <Check size={16}/> : <Copy size={16}/>}</Button></TooltipTrigger><TooltipContent>{copied ? 'Copied' : 'Copy answer'}</TooltipContent></Tooltip>}
              {onSpeak && answer.status === 'answered' && (answer.claims.length > 0 || ['general','verification','research_status'].includes(answer.routing?.dialogue?.kind??'')) && (answer.language ?? 'en') === 'en' && <Tooltip><TooltipTrigger asChild><Button variant="ghost" size="icon" aria-label={speaking ? 'Stop reading answer' : 'Read answer aloud'} onClick={()=>onSpeak?.()}>{speaking ? <Square size={15}/> : <Volume2 size={17}/>}</Button></TooltipTrigger><TooltipContent>{speaking ? 'Stop' : 'Read aloud'}</TooltipContent></Tooltip>}
              {(answer.status === 'unavailable' || answer.language_status === 'translation_unavailable') && <Button variant="ghost" size="sm" disabled={busy} onClick={onRetry}><RotateCcw size={14}/>Retry</Button>}
            </div></div></motion.div>
          </motion.div>}
          {copyError && <p className="copy-error" role="status">Clipboard unavailable. Select the answer text to copy it.</p>}
        </> : <span className="sr-only" role="status">{turn.progress || 'Preparing your response…'}</span>}
        {turn.error && <Button variant="outline" size="sm" disabled={busy} className="retry-button" onClick={onRetry}><RotateCcw size={14}/>Try again</Button>}
      </div>
    </article>
  </motion.section>;
}

/** Presentation only: retain the literal saved question and every supplied answer. */
export function UserMessage({question}:{question:string}) {
  const prefix='Product details supplied:\n';
  const body=question.startsWith(prefix)?question.slice(prefix.length).trim():'';
  const pairs=[...body.matchAll(/^\d+\. ([\s\S]*?)\nAnswer: ([\s\S]*?)(?=\n\d+\. |(?![\s\S]))/gm)];
  const structured=pairs.length>0&&pairs.map(pair=>pair[0]).join('\n')===body;
  return <div className="user-message" aria-label="Your message"><div className="user-bubble">{structured?<><p className="user-context-title">Product details supplied</p><dl className="user-context-summary">{pairs.map((pair,index)=><div key={index}><dt>{index+1}. {pair[1]}</dt><dd>{pair[2]}</dd></div>)}</dl></>:<p className="native-user-question">{question}</p>}</div></div>;
}
