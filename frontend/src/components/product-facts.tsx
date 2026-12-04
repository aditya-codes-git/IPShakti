import { ArrowRight, LockKeyhole } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import type { Facts } from '@/types';

export function ProductFacts({ facts, onChange, onSubmit, busy, showIntro = true }: {
  facts: Facts; onChange: (facts: Facts) => void; onSubmit: () => void; busy: boolean; showIntro?: boolean;
}) {
  return <form className="facts-form" onSubmit={event => { event.preventDefault(); onSubmit(); }}>
    {showIntro && <><h3>A little context goes a long way</h3>
    <p>Share general product details so we can select a provisional route.</p></>}
    <div className="fact-field">
      <Label htmlFor="intended-use">Intended use</Label>
      <Select value={facts.intended_use} onValueChange={value => onChange({ ...facts, intended_use: value })}>
        <SelectTrigger id="intended-use" aria-label="Intended use"><SelectValue/></SelectTrigger>
        <SelectContent><SelectItem value="unknown">Select intended use</SelectItem><SelectItem value="medicine">Medicine / therapeutic use</SelectItem><SelectItem value="food">Food / nutritional use</SelectItem><SelectItem value="cosmetic">Cosmetic / personal care</SelectItem><SelectItem value="research">Research only</SelectItem></SelectContent>
      </Select>
    </div>
    <div className="fact-field">
      <Label htmlFor="formulation-basis">Formulation basis</Label>
      <Select value={facts.formulation_basis} onValueChange={value => onChange({ ...facts, formulation_basis: value })}>
        <SelectTrigger id="formulation-basis" aria-label="Formulation basis"><SelectValue/></SelectTrigger>
        <SelectContent><SelectItem value="unknown">Not sure yet</SelectItem><SelectItem value="authoritative_unchanged">Unchanged authoritative formulation</SelectItem><SelectItem value="authoritative_modified">Modified formula / combination</SelectItem><SelectItem value="new">New formulation</SelectItem><SelectItem value="purified_fraction">Purified botanical fraction</SelectItem></SelectContent>
      </Select>
    </div>
    <div className="fact-field">
      <Label htmlFor="therapeutic-claims">Disease prevention or treatment claims?</Label>
      <Select value={facts.therapeutic_claims} onValueChange={value => onChange({ ...facts, therapeutic_claims: value })}>
        <SelectTrigger id="therapeutic-claims" aria-label="Disease prevention or treatment claims"><SelectValue/></SelectTrigger>
        <SelectContent><SelectItem value="unknown">Not sure yet</SelectItem><SelectItem value="yes">Yes</SelectItem><SelectItem value="no">No</SelectItem></SelectContent>
      </Select>
    </div>
    <div className="facts-footer"><span><LockKeyhole size={14}/> Keep confidential details private.</span><Button disabled={busy || facts.intended_use === 'unknown'} type="submit">Continue <ArrowRight size={16}/></Button></div>
  </form>;
}
