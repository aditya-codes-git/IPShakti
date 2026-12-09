import { motion, useReducedMotion } from 'framer-motion';
import { useEffect, useRef } from 'react';
import { MessageCircleQuestion, Sparkles, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ProductFacts } from '@/components/product-facts';
import type { Facts } from '@/types';
import { languageText } from '@/lib/languages';

export function ClarificationPanel({ facts, onChange, onSubmit, onDismiss, busy, language, onSuggest, suggesting = false, suggestionNote, fields }: {
  facts: Facts; onChange: (facts: Facts) => void; onSubmit: () => void; onDismiss: () => void; busy: boolean;
  language?: string;
  onSuggest?: () => void; suggesting?: boolean; suggestionNote?: string;
  fields?: string[];
}) {
  const reducedMotion = useReducedMotion();
  const panel=useRef<HTMLElement>(null);
  useEffect(()=>{
    const previous=document.activeElement as HTMLElement|null;
    const element=panel.current;
    const frame=requestAnimationFrame(()=>panel.current?.querySelector<HTMLElement>('[role="combobox"],select,input')?.focus({preventScroll:true}));
    return ()=>{cancelAnimationFrame(frame);if((element?.contains(document.activeElement)||document.activeElement===document.body)&&previous?.isConnected){const target=previous===document.body?document.getElementById('question'):previous;target?.focus({preventScroll:true});}};
  },[]);
  return <motion.section className="question-panel-clip" aria-labelledby="product-question-title"
    ref={panel}
    onKeyDown={event=>{if(event.key==='Escape'&&!busy&&!suggesting){event.stopPropagation();onDismiss();}}}
    initial={{ height: 0, opacity: 0, y: reducedMotion ? 0 : 16 }}
    animate={{ height: 'auto', opacity: 1, y: 0 }}
    exit={{ height: 0, opacity: 0, y: reducedMotion ? 0 : 12 }}
    transition={{ duration: reducedMotion ? 0 : .3, ease: [.22, 1, .36, 1] }}>
    <div className="question-panel" lang={language}>
      <div className="question-panel-heading">
        <MessageCircleQuestion size={21}/>
        <div><h2 id="product-question-title">{languageText(language, 'IPShakti has a question')}</h2>
          <p>{languageText(language, 'Share a few product details to continue your answer.')}</p></div>
        <Button variant="ghost" size="icon" aria-label="Dismiss product questions" onClick={onDismiss}><X size={18}/></Button>
      </div>
      <div className="question-panel-body">{onSuggest && <Button variant="outline" size="sm" disabled={busy || suggesting} onClick={onSuggest}><Sparkles size={14}/>{suggesting ? 'Suggesting…' : 'Suggest details from my question'}</Button>}{suggestionNote && <p className="settings-help" role="status">{suggestionNote}</p>}<ProductFacts fields={fields} language={language} facts={facts} onChange={onChange} busy={busy || suggesting} showIntro={false} onSubmit={onSubmit}/></div>
    </div>
  </motion.section>;
}
