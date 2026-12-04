import { Dialog } from 'radix-ui';
import { MessageCircleQuestion, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ProductFacts } from '@/components/product-facts';
import type { Facts } from '@/types';

export function ClarificationDialog({ open, onOpenChange, facts, onChange, onSubmit, busy }: {
  open: boolean; onOpenChange: (open: boolean) => void;
  facts: Facts; onChange: (facts: Facts) => void; onSubmit: () => void; busy: boolean;
}) {
  return <Dialog.Root open={open} onOpenChange={onOpenChange}>
    <Dialog.Portal>
      <Dialog.Overlay className="question-overlay" />
      <Dialog.Content className="question-dialog" onOpenAutoFocus={event => {
        event.preventDefault();
        document.getElementById('intended-use')?.focus({ preventScroll: true });
      }}>
        <div className="question-dialog-heading">
          <span className="question-dialog-icon"><MessageCircleQuestion size={22}/></span>
          <div><Dialog.Title>IPShakti has a question</Dialog.Title>
            <Dialog.Description>A few product details will help us select a provisional route.</Dialog.Description></div>
          <Dialog.Close asChild><Button variant="ghost" size="icon" aria-label="Close product questions"><X size={18}/></Button></Dialog.Close>
        </div>
        <ProductFacts facts={facts} onChange={onChange} busy={busy} showIntro={false} onSubmit={() => { onOpenChange(false); onSubmit(); }}/>
        <Dialog.Close asChild><Button variant="ghost" className="question-later">Answer later</Button></Dialog.Close>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}
