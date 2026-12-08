import { ArrowRight, LockKeyhole } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import type { Facts } from '@/types';
import { languageText } from '@/lib/languages';

export function ProductFacts({ facts, onChange, onSubmit, busy, showIntro = true, language, hideFooter = false, fields }: {
  facts: Facts; onChange: (facts: Facts) => void; onSubmit: () => void; busy: boolean; showIntro?: boolean;
  language?: string;
  hideFooter?: boolean;
  fields?: string[];
}) {
  return <form className="facts-form" onSubmit={event => { event.preventDefault(); onSubmit(); }}>
    {showIntro && <><h3>A little context goes a long way</h3>
    <p>Share general product details so we can select a provisional route.</p></>}
    {(!fields || fields.includes('intended_use')) && <div className="fact-field">
      <Label htmlFor="intended-use">{languageText(language, 'Intended use')}</Label>
      <Select value={facts.intended_use} onValueChange={value => onChange({ ...facts, intended_use: value })}>
        <SelectTrigger id="intended-use" aria-label="Intended use"><SelectValue/></SelectTrigger>
        <SelectContent><SelectItem value="unknown">{languageText(language, 'Select intended use')}</SelectItem><SelectItem value="medicine">{languageText(language, 'Medicine / therapeutic use')}</SelectItem><SelectItem value="food">{languageText(language, 'Food / nutritional use')}</SelectItem><SelectItem value="cosmetic">{languageText(language, 'Cosmetic / personal care')}</SelectItem><SelectItem value="research">{languageText(language, 'Research only')}</SelectItem></SelectContent>
      </Select>
    </div>}
    {(!fields || fields.includes('formulation_basis')) && <div className="fact-field">
      <Label htmlFor="formulation-basis">{languageText(language, 'Formulation basis')}</Label>
      <Select value={facts.formulation_basis} onValueChange={value => onChange({ ...facts, formulation_basis: value })}>
        <SelectTrigger id="formulation-basis" aria-label="Formulation basis"><SelectValue/></SelectTrigger>
        <SelectContent><SelectItem value="unknown">{languageText(language, 'Not sure yet')}</SelectItem><SelectItem value="authoritative_unchanged">{languageText(language, 'Unchanged authoritative formulation')}</SelectItem><SelectItem value="authoritative_modified">{languageText(language, 'Modified formula / combination')}</SelectItem><SelectItem value="new">{languageText(language, 'New formulation')}</SelectItem><SelectItem value="purified_fraction">{languageText(language, 'Purified botanical fraction')}</SelectItem></SelectContent>
      </Select>
    </div>}
    {(!fields || fields.includes('therapeutic_claims')) && <div className="fact-field">
      <Label htmlFor="therapeutic-claims">{languageText(language, 'Disease prevention or treatment claims?')}</Label>
      <Select value={facts.therapeutic_claims} onValueChange={value => onChange({ ...facts, therapeutic_claims: value })}>
        <SelectTrigger id="therapeutic-claims" aria-label="Disease prevention or treatment claims"><SelectValue/></SelectTrigger>
        <SelectContent><SelectItem value="unknown">{languageText(language, 'Not sure yet')}</SelectItem><SelectItem value="yes">{languageText(language, 'Yes')}</SelectItem><SelectItem value="no">{languageText(language, 'No')}</SelectItem></SelectContent>
      </Select>
    </div>}
    {!hideFooter && <div className="facts-footer"><span><LockKeyhole size={14}/> {languageText(language, 'Keep confidential details private.')}</span><Button disabled={busy || facts.intended_use === 'unknown'} type="submit">{languageText(language, 'Continue')} <ArrowRight size={16}/></Button></div>}
  </form>;
}
