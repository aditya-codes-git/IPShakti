import { useEffect, useRef, useState } from 'react';
import { Dialog } from 'radix-ui';
import { FileImage, LoaderCircle, ScanText, Sparkles, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { ProductFacts } from './product-facts';
import { emptyFacts, type ConfirmedLabel, type Facts, type FactSuggestions, type LabelDetails, type LabelExtraction } from '@/types';
import type { MediaApi } from '@/lib/use-voice';

const blankLabel = (): LabelDetails => ({ product_name:'',label_text:'',ingredients:[],claims:[],warnings:[],uncertain_fields:[],language:'auto' });
const lines = (text: string) => text.split('\n');

export async function prepareLabelPhoto(file: File) {
  if (!['image/jpeg','image/png','image/webp'].includes(file.type) || file.size > 10*1024*1024) throw new Error('Choose a JPEG, PNG or WebP photo under 10 MB.');
  const image = await createImageBitmap(file);
  try {
    if (image.width * image.height > 40_000_000) throw new Error('Photo resolution is too large. Crop the label or use a smaller image.');
    const scale = Math.min(1,2000 / Math.max(image.width,image.height));
    const canvas = document.createElement('canvas'); canvas.width = Math.round(image.width*scale); canvas.height = Math.round(image.height*scale);
    const context = canvas.getContext('2d'); if (!context) throw new Error('Image preparation is unavailable in this browser. Enter the label text manually.');
    context.fillStyle = '#fff'; context.fillRect(0,0,canvas.width,canvas.height); context.drawImage(image,0,0,canvas.width,canvas.height);
    let data = canvas.toDataURL('image/jpeg',.88);
    if (data.length > 2*1024*1024*4/3) data = canvas.toDataURL('image/jpeg',.7);
    if (data.length > 2*1024*1024*4/3) throw new Error('Photo is still too large. Crop closer to the label.');
    return data;
  } finally { image.close(); }
}

export function LabelReviewPanel({ open, onOpenChange, api, onReview }: { open: boolean; onOpenChange: (open: boolean) => void; api: MediaApi; onReview: (label: ConfirmedLabel, facts: Facts) => void }) {
  const [details,setDetails] = useState<LabelDetails>(blankLabel);
  const [facts,setFacts] = useState<Facts>(emptyFacts);
  const [images,setImages] = useState<string[]>([]);
  const [busy,setBusy] = useState(''); const [error,setError] = useState(''); const [note,setNote] = useState('');
  const [confirmed,setConfirmed] = useState(false);
  const [activeRegion,setActiveRegion]=useState<string|null>(null);
  const textInput=useRef<HTMLTextAreaElement>(null);
  const version = useRef(0); const controller = useRef<AbortController | null>(null);
  useEffect(() => () => { version.current++; controller.current?.abort(); }, []);
  function close(value: boolean) {
    if (!value) { version.current++; controller.current?.abort(); setImages([]); setDetails(blankLabel()); setFacts(emptyFacts); setBusy(''); setError(''); setNote(''); setConfirmed(false); }
    if(!value)setActiveRegion(null);
    onOpenChange(value);
  }
  async function run<T,>(stage: string, operation: (signal: AbortSignal) => Promise<T>, apply: (value: T) => void) {
    if (busy) return;
    const sequence = ++version.current; controller.current = new AbortController();
    const abort = controller.current; const timer = setTimeout(() => abort.abort(),50000);
    setBusy(stage); setError(''); setNote(''); setConfirmed(false);
    try { const value = await operation(abort.signal); if (sequence === version.current) apply(value); }
    catch (reason) { if (sequence === version.current) setError(reason instanceof Error && reason.name !== 'AbortError' ? reason.message : 'This step timed out. Retry or enter details manually.'); }
    finally { clearTimeout(timer); if (sequence === version.current) { setBusy(''); controller.current = null; } }
  }
  function edit(next: Partial<LabelDetails>) { setDetails(previous => {
    const updated={...previous,...next};
    if(next.label_text!==undefined)updated.regions=(updated.regions??[]).filter(region=>region.readability==='unreadable'||next.label_text!.replace(/\s+/g,' ').toLocaleLowerCase().includes(region.text.replace(/\s+/g,' ').toLocaleLowerCase()));
    return updated;
  });setConfirmed(false); }
  async function choose(files: FileList | null) {
    if (!files?.length) return;
    const selected = Array.from(files);
    if (selected.length + images.length > 2) { setError('Use at most two photos: front and back.'); return; }
    await run('Preparing photos', async () => {
      const prepared: string[] = [];
      for (const file of selected) prepared.push(await prepareLabelPhoto(file));
      return prepared;
    }, prepared => setImages(previous => [...previous,...prepared]));
  }
  function submit() {
    if (!confirmed || busy) return;
    if(facts.intended_use==='unknown'||(['food','cosmetic'].includes(facts.intended_use)&&facts.therapeutic_claims==='unknown')){
      setError('Choose the intended use and whether disease-related claims are proposed before reviewing this label.');return;
    }
    const clean = {...details,claims:details.claims.map(value => value.trim()).filter(Boolean),warnings:details.warnings.map(value => value.trim()).filter(Boolean),ingredients:details.ingredients.map(value => value.trim()).filter(Boolean)};
    if (clean.label_text.trim().length < 5 || clean.claims.length > 8 || clean.warnings.length > 8 || clean.ingredients.length > 40 || clean.ingredients.some(value => value.length > 160) || [...clean.claims,...clean.warnings].some(value => value.length > 500)) {
      setError('Use readable label text, at most 8 claims/warnings and 40 ingredients. Keep each claim or warning under 500 characters.'); return;
    }
    onReview({...clean, label_text:clean.label_text.trim(),confirmed:true},facts); close(false);
  }
  return <Dialog.Root open={open} onOpenChange={close}><Dialog.Portal><Dialog.Overlay className="settings-overlay"/><Dialog.Content className="label-dialog">
    <div className="settings-heading"><div><Dialog.Title>Review product packaging</Dialog.Title><Dialog.Description>Extract, correct and confirm the text before source-backed checks.</Dialog.Description></div><Dialog.Close asChild><Button variant="ghost" size="icon" aria-label="Close label review"><X size={19}/></Button></Dialog.Close></div>
    <div className="label-dialog-body">
      <p className="settings-help">Current checks use selected Indian sources. Photos go to Groq for extraction and are not saved to your chat. Confirmed text is saved.</p>
      <label className="photo-picker"><FileImage size={23}/><span>Choose up to two label photos</span><small>JPEG, PNG or WebP. Crop small print for readability.</small><input type="file" multiple accept="image/jpeg,image/png,image/webp" disabled={!!busy} onChange={event => { void choose(event.target.files); event.target.value=''; }}/></label>
      {images.length > 0 && <div className="label-photo-list">{images.map((image,index) => <div key={index}>
        <div className="label-photo-canvas"><img src={image} alt={`Temporary label photo ${index+1}`}/>{(details.regions??[]).filter(region=>region.image_index===index).map(region=><button key={region.id} type="button" className={`label-region ${activeRegion===region.id?'active':''}`} style={{left:`${region.x*100}%`,top:`${region.y*100}%`,width:`${region.width*100}%`,height:`${region.height*100}%`}} aria-label={`Photo ${index+1}: ${region.text||'Unreadable area'}`} aria-pressed={activeRegion===region.id} onClick={()=>setActiveRegion(region.id)}><span>{region.id}</span></button>)}</div>
        <Button variant="outline" size="sm" disabled={!!busy} onClick={() => { setImages(previous => previous.filter((_,i) => i!==index));edit({regions:[]});setActiveRegion(null);setNote('Photo removed. Re-extract to reconnect text with photo locations.'); }}>Remove photo {index+1}</Button>
      </div>)}</div>}
      {!!details.regions?.length&&<section className="label-region-list" aria-label="Observed photo text"><h3>Check text against its photo</h3><p>Locations and text are model suggestions. Inspect the photo before confirming.</p>{details.regions.map(region=><button key={region.id} type="button" aria-pressed={activeRegion===region.id} onClick={()=>{setActiveRegion(region.id);const position=details.label_text.indexOf(region.text);if(position>=0&&region.text){textInput.current?.focus({preventScroll:true});textInput.current?.setSelectionRange(position,position+region.text.length);}}}><strong>Photo {region.image_index+1} · {region.id} · {region.readability}</strong><span>{region.text||'Unreadable — inspect the packaging'}</span></button>)}</section>}
      <Button variant="outline" disabled={!!busy || !images.length} onClick={() => void run('Reading label', signal => api<LabelExtraction>('/api/media/extract-label',{method:'POST',body:JSON.stringify({images}),signal}), result => { setDetails(result.details); setFacts(result.suggestions.facts); setNote('Text extracted. Check every claim, unclear field and suggested product detail before continuing.'); })}><ScanText size={16}/>Extract label text</Button>
      {busy && <p className="media-progress" role="status"><LoaderCircle className="spin" size={17}/>{busy}…</p>}
      {error && <p className="settings-feedback" role="alert">{error}</p>}{note && <p className="settings-feedback" role="status">{note}</p>}
      <div className="label-edit-fields"><label>Product name<input className="auth-input" maxLength={160} value={details.product_name} disabled={!!busy} onChange={event => edit({product_name:event.target.value})}/></label>
      <label>Visible label text<Textarea ref={textInput} rows={5} maxLength={8000} value={details.label_text} disabled={!!busy} placeholder="Or paste/type the label text here." onChange={event => edit({label_text:event.target.value})}/></label>
      <label>Health or disease claims — one per line<Textarea rows={3} maxLength={4000} value={details.claims.join('\n')} disabled={!!busy} onChange={event => edit({claims:lines(event.target.value)})}/></label>
      <label>Warnings — one per line<Textarea rows={2} maxLength={4000} value={details.warnings.join('\n')} disabled={!!busy} onChange={event => edit({warnings:lines(event.target.value)})}/></label>
      <label>Ingredients — one per line<Textarea rows={2} maxLength={6000} value={details.ingredients.join('\n')} disabled={!!busy} onChange={event => edit({ingredients:lines(event.target.value)})}/></label></div>
      {details.uncertain_fields.length > 0 && <div className="settings-feedback"><strong>Check unclear details</strong><ul>{details.uncertain_fields.map((field,index) => <li key={index}>{field}</li>)}</ul></div>}
      <Button variant="outline" disabled={!!busy || details.label_text.trim().length < 5} onClick={() => void run('Suggesting product details',signal => api<FactSuggestions>('/api/media/suggest-facts',{method:'POST',body:JSON.stringify({text:details.label_text}),signal}), result => { setFacts(result.facts); setNote('Suggested fields need your confirmation. Missing information stays unknown.'); })}><Sparkles size={16}/>Suggest details from edited text</Button>
      <ProductFacts facts={facts} onChange={value => { setFacts(value); setConfirmed(false); }} onSubmit={() => {}} busy={!!busy} hideFooter/>
      <label className="settings-checkbox label-confirm"><input type="checkbox" checked={confirmed} disabled={!!busy} onChange={event => setConfirmed(event.target.checked)}/>I checked the text, claims and product details.</label>
      <p className="settings-help">The review highlights supported general rules and possible issues. It does not certify full compliance or verify licence numbers.</p>
    </div>
    <div className="label-dialog-footer"><Button variant="outline" onClick={() => close(false)}>Cancel</Button><Button disabled={!!busy || !confirmed || details.label_text.trim().length < 5} onClick={submit}>Review confirmed details</Button></div>
  </Dialog.Content></Dialog.Portal></Dialog.Root>;
}
