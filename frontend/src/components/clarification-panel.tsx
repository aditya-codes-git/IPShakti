import { motion, useReducedMotion } from 'framer-motion';
import { MessageCircleQuestion, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ProductFacts } from '@/components/product-facts';
import type { Facts } from '@/types';

export function ClarificationPanel({ facts, onChange, onSubmit, onDismiss, busy }: {
  facts: Facts; onChange: (facts: Facts) => void; onSubmit: () => void; onDismiss: () => void; busy: boolean;
}) {
  const reducedMotion = useReducedMotion();
  return <motion.section className="question-panel-clip" aria-labelledby="product-question-title"
    initial={{ height: 0, opacity: 0, y: reducedMotion ? 0 : 16 }}
    animate={{ height: 'auto', opacity: 1, y: 0 }}
    exit={{ height: 0, opacity: 0, y: reducedMotion ? 0 : 12 }}
    transition={{ duration: reducedMotion ? 0 : .3, ease: [.22, 1, .36, 1] }}>
    <div className="question-panel">
      <div className="question-panel-heading">
        <MessageCircleQuestion size={21}/>
        <div><h2 id="product-question-title">IPShakti has a question</h2>
          <p>Share a few product details to continue your answer.</p></div>
        <Button variant="ghost" size="icon" aria-label="Dismiss product questions" onClick={onDismiss}><X size={18}/></Button>
      </div>
      <div className="question-panel-body"><ProductFacts facts={facts} onChange={onChange} busy={busy} showIntro={false} onSubmit={onSubmit}/></div>
    </div>
  </motion.section>;
}
