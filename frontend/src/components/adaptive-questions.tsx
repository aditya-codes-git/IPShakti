import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ArrowLeft, ArrowRight, LockKeyhole } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { languageText } from '@/lib/languages';
import type { ClarificationAnswer, ClarificationQuestion, QuestionDraft } from '@/types';

export function AdaptiveQuestions({ questions, language, busy, onSubmit, draft, onDraft }: {
  questions: ClarificationQuestion[]; language?: string; busy: boolean;
  onSubmit: (answers: ClarificationAnswer[]) => void;
  draft?: QuestionDraft; onDraft?: (draft: QuestionDraft) => void;
}) {
  const [index, setIndex] = useState(Math.min(draft?.index ?? 0, questions.length - 1));
  const [answers, setAnswers] = useState<Record<string, string>>(draft?.answers ?? {});
  const [custom, setCustom] = useState<Record<string, string>>(draft?.custom ?? {});
  const title = useRef<HTMLHeadingElement>(null);
  const reduced = useReducedMotion();
  const question = questions[index];
  const t = (text: string) => languageText(language, text);
  const unknown = t('Not sure');
  const substantive = question.options.filter(option => option.trim() && option.trim() !== unknown && option.trim() !== 'Not sure');
  const choices = substantive.length ? [...substantive, unknown] : [];
  const value = (choices.length ? answers[question.id] : custom[question.id]) ?? '';
  useEffect(() => { onDraft?.({ index, answers, custom }); }, [index, answers, custom, onDraft]);
  function next() {
    if (!value.trim() || busy) return;
    if (index + 1 < questions.length) setIndex(index + 1);
    else onSubmit(questions.map(item => ({ question_id: item.id, answer: (answers[item.id] ?? '').trim() })));
  }
  return <div className="adaptive-questions">
    <div className="question-progress" role="status" aria-live="polite">
      <span>{t('Question')} {index + 1} {t('of')} {questions.length}</span>
      <div className="question-progress-track" aria-hidden="true"><motion.div animate={{ width: `${(index + 1) / questions.length * 100}%` }} transition={{ duration: reduced ? 0 : .2 }}/></div>
    </div>
    <AnimatePresence mode="wait" initial={false}>
      <motion.div key={question.id} initial={{ opacity: 0, x: reduced ? 0 : 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: reduced ? 0 : -8 }} transition={{ duration: reduced ? 0 : .16 }} onAnimationComplete={() => { title.current?.focus({preventScroll:true}); const body=title.current?.closest('.question-panel-body'); if(body)body.scrollTop=0; }}>
        <h3 ref={title} tabIndex={-1} id="adaptive-question-title">{question.question}</h3>
        {question.help && <p className="adaptive-question-help" id="adaptive-question-help">{question.help}</p>}
        {!!choices.length && <fieldset className="question-choices" aria-labelledby="adaptive-question-title" disabled={busy}>
          {choices.map((option, optionIndex) => <label key={option} className={`question-choice ${value === option ? 'selected' : ''}`}>
            <input type="radio" name={`question-${question.id}`} value={option} checked={value === option} onChange={() => { setAnswers(previous => ({ ...previous, [question.id]: option })); setCustom(previous => ({ ...previous, [question.id]: '' })); }}/>
            <span className="question-choice-number" aria-hidden="true">{optionIndex + 1}</span><span>{option}</span>
          </label>)}
        </fieldset>}
        <label className="question-custom-label" htmlFor={`answer-${question.id}`}>{t(choices.length ? 'Or type your answer' : 'Type your answer')}</label>
        <Textarea id={`answer-${question.id}`} rows={2} maxLength={250} disabled={busy} value={custom[question.id] ?? ''}
          aria-describedby={question.help ? 'adaptive-question-help' : undefined}
          placeholder={t('A short answer is enough')}
          onChange={event => { const text = event.target.value; setCustom(previous => ({ ...previous, [question.id]: text })); setAnswers(previous => ({ ...previous, [question.id]: text })); }}/>
      </motion.div>
    </AnimatePresence>
    <div className="question-navigation">
      <span className="question-privacy"><LockKeyhole size={13}/>{t('Keep confidential details private.')}</span>
      <div><Button variant="ghost" disabled={index === 0 || busy} onClick={() => setIndex(index - 1)}><ArrowLeft size={15}/>{t('Back')}</Button>
        <Button disabled={!value.trim() || busy} onClick={next}>{index + 1 === questions.length ? t('Get answer') : t('Next')}<ArrowRight size={15}/></Button></div>
    </div>
  </div>;
}
