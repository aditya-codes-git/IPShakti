import { useEffect, useState, type ReactNode } from 'react';
import { ArrowRight, BookOpen, ChevronDown, ExternalLink, FileText, Globe2, ShieldCheck, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { SavedChat } from '@/lib/chat-history';
import type { Answer, Evidence, Facts } from '@/types';

type Inventory = { sources: { id: string; authority: string; title: string; url: string }[]; indexed_passages?: number };

export function ResearchHome({ composer, chats, loading, busy, onOpenChat, onSources, onAsk }: {
  composer: ReactNode; chats: SavedChat[]; loading: boolean; busy: boolean;
  onOpenChat: (id: string) => void; onSources: () => void; onAsk: (question: string) => void;
}) {
  const [inventory, setInventory] = useState<Inventory | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/sources', { signal: controller.signal }).then(response => {
      if (!response.ok) throw new Error('Source inventory unavailable');
      return response.json();
    }).then(data => { if (Array.isArray(data.sources)) setInventory(data); else throw new Error('Invalid inventory'); })
      .catch(error => { if (error.name !== 'AbortError') setFailed(true); });
    return () => controller.abort();
  }, []);
  const authorities = [...new Set(inventory?.sources.map(source => source.authority) ?? [])];
  const documentCount = new Set(inventory?.sources.map(source => source.url) ?? []).size;
  const recent = [...chats].sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at)).slice(0, 2);
  return <section className="research-home" aria-labelledby="research-heading">
    <div className="research-home-main">
      <div className="research-intro"><p className="research-eyebrow">Ayurveda · IP · Regulation</p><h2 id="research-heading">What are you<br className="home-title-break"/> developing?</h2><p>Explore your question. Inspect the evidence.</p></div>
      {composer}
      <section className="research-recent" aria-labelledby="recent-heading"><h3 id="recent-heading">{recent.length ? 'Pick up your research' : 'Find a starting point'}</h3>
        {loading && !recent.length ? <p className="research-help" role="status">Loading your conversations…</p> : recent.length ? recent.map(chat => <button key={chat.id} className="research-row" disabled={busy} onClick={() => onOpenChat(chat.id)}><span className="research-file"><FileText size={20}/></span><span><strong>{chat.title}</strong><small>Continue this conversation</small></span><ArrowRight size={17}/></button>) : <>
          <button className="research-row" disabled={busy} onClick={() => onAsk('What does Section 3(p) say about traditional knowledge and patents?')}><span className="research-file"><ShieldCheck size={20}/></span><span><strong>Traditional knowledge & patents</strong><small>Understand the patent exclusions</small></span><ArrowRight size={17}/></button>
          <button className="research-row" disabled={busy} onClick={() => onAsk('What labelling restrictions apply to Ayurveda Aahara?')}><span className="research-file"><FileText size={20}/></span><span><strong>Before you print a label</strong><small>Explore Ayurveda Aahara labelling rules</small></span><ArrowRight size={17}/></button>
        </>}
      </section>
      <button className="mobile-library-link" onClick={onSources}><BookOpen size={19}/><span>Source library{inventory && ` · ${documentCount} documents`}</span><ArrowRight size={17}/></button>
    </div>
    <aside className="research-source-preview" aria-labelledby="source-preview-heading"><h3 id="source-preview-heading">A clear trail<br/>to the source</h3><p className="research-help">Official documents, with passages you can inspect.</p><div className="authority-trail">
      {authorities.map(authority => <button key={authority} onClick={onSources}><span className="research-file"><FileText size={20}/></span><span>{authority}</span><ArrowRight size={14}/></button>)}
      {!inventory && <p className="research-help" role="status">{failed ? 'Source inventory unavailable. Open the library to retry.' : 'Loading official sources…'}</p>}
    </div><button className="library-summary" onClick={onSources}>{inventory && <strong>{documentCount} documents{typeof inventory.indexed_passages === 'number' && ` · ${inventory.indexed_passages} passages`}</strong>}<span>Explore selected source coverage<ArrowRight size={14}/></span></button></aside>
  </section>;
}

const factLabels: Record<keyof Facts, Record<string, string>> = {
  intended_use: { food: 'Food', medicine: 'Medicine', cosmetic: 'Cosmetic', research: 'Research only', unknown: 'Use not specified' },
  formulation_basis: { authoritative_unchanged: 'Traditional formulation', authoritative_modified: 'Modified formulation', new: 'New formulation', purified_fraction: 'Purified botanical fraction', unknown: 'Recipe basis unknown' },
  therapeutic_claims: { yes: 'Disease claims stated', no: 'No disease claims', unknown: 'Claims not specified' },
};
export function ResearchContext({ facts }: { facts: Facts }) {
  if (Object.values(facts).every(value => !value || value === 'unknown')) return null;
  return <details className="research-context"><summary><span>Product context</span><span className="context-preview">{factLabels.intended_use[facts.intended_use] ?? facts.intended_use}</span><ChevronDown size={14}/></summary><div>{(Object.keys(factLabels) as (keyof Facts)[]).map(key => <span key={key}>{factLabels[key][facts[key]] ?? facts[key]}</span>)}<p>Based on your supplied details. Send a follow-up to correct or add information.</p></div></details>;
}

export function EvidencePanel({ answer, onSource, onClose }: { answer: Answer; onSource: (source: Evidence, notes?: string[]) => void; onClose?: () => void }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = answer.evidence.find(source => source.id === selectedId) ?? answer.evidence[0];
  const quote = answer.claims.find(claim => claim.evidence_ids.includes(selected?.id) && claim.supporting_quote)?.supporting_quote;
  // Show only a quote actually contained in this source, never an illustrative paraphrase.
  const exactQuote = quote && selected?.text.includes(quote) ? quote : null;
  return <div className="evidence-panel"><div className="evidence-panel-heading"><div><BookOpen size={18}/><h2>Evidence</h2></div>{onClose && <Button variant="ghost" size="icon" aria-label="Close evidence rail" onClick={onClose}><X size={17}/></Button>}</div><p className="research-help">{answer.status === 'answered' ? 'Sources for this response' : 'Retrieved sources; some points may remain unresolved'}</p><div className="evidence-passages">{answer.evidence.map((source, index) => <button key={source.id} aria-pressed={source.id === selected?.id} onClick={() => setSelectedId(source.id)}><span className="evidence-index">{index + 1}</span><span><strong>{source.title}</strong><small>{source.locator}</small></span><ArrowRight size={15}/></button>)}</div>
    {selected && <section className="evidence-preview"><p className="evidence-preview-label">{exactQuote ? 'Quoted in the answer' : 'Inspect this passage'}</p><h3>{selected.locator}</h3>{exactQuote && <blockquote>{exactQuote}</blockquote>}<p className="research-help">{selected.version}</p><Button variant="outline" onClick={() => onSource(selected, answer.limitations)}>Read source details<ArrowRight size={14}/></Button><a href={selected.url} target="_blank" rel="noopener noreferrer"><FileText size={15}/>{/\.pdf(?:[?#]|$)/i.test(selected.url) ? 'Open complete PDF' : 'Open original page'}<ExternalLink size={13}/></a></section>}
    <p className="evidence-boundary"><Globe2 size={16}/><span>Selected source coverage. Citations show provenance, not individual product approval.</span></p>
  </div>;
}
