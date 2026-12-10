import { useEffect, useState } from 'react';
import type { SupabaseClient } from '@supabase/supabase-js';
import { Download, RefreshCw, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';

type Api = <T>(path: string, init?: RequestInit) => Promise<T>;
type Snapshot = { id: string; document_id: string; title: string; authority: string; state: string; versions: number; tables: number; original_available: boolean; official_url: string };
type Version = { id: string; locator: string; state: string; original_text: string; revision: number; effective_from: string | null; effective_until: string | null; dates_verified: boolean; page_start: number | null; page_end: number | null; text_sha256: string };
type TableArtifact = { id: string; version_id: string | null; page: number; state: string; payload: { cells: { row: number; column: number; text: string; bbox: number[]; row_span: number; column_span: number }[]; headers: string[]; units: string[]; footnotes: string[]; bbox: number[]; extraction_method: string } };
type Detail = Omit<Snapshot, 'versions' | 'tables'> & { declared_hash: string; hash_kind: string; body_sha256: string | null; media_type: string | null; notification_date: string | null; versions: Version[]; tables: TableArtifact[]; links: { id: string; kind: string; target_locator: string; reviewed: boolean }[]; events: { sequence: number; action: string; created_at: string; details: Record<string, unknown> }[] };

export function KnowledgeReview({ open, onOpenChange, api, client, legalReviewer }: { open: boolean; onOpenChange: (open: boolean) => void; api: Api; client: SupabaseClient; legalReviewer: boolean }) {
  const [sources, setSources] = useState<Snapshot[]>([]);
  const [selected, setSelected] = useState('');
  const [detail, setDetail] = useState<Detail | null>(null);
  const [selectedVersion, setSelectedVersion] = useState('');
  const [original, setOriginal] = useState('');
  const [error, setError] = useState('');
  const [note, setNote] = useState('');
  const [action, setAction] = useState('quarantine');
  const [from, setFrom] = useState('');
  const [until, setUntil] = useState('');
  const [successor, setSuccessor] = useState('');
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [registering, setRegistering] = useState(false);

  async function refresh() {
    const result = await api<{ snapshots: Snapshot[] }>('/api/knowledge/snapshots');
    setSources(result.snapshots);
    setSelected(previous => previous || result.snapshots[0]?.id || '');
  }
  useEffect(() => { if (open) { setError(''); void refresh().catch(e => setError(e.message)); } }, [open, api]);
  useEffect(() => {
    if (!open || !selected) return;
    let url = ''; const controller = new AbortController();
    setDetail(null); setOriginal(''); setError(''); setNote(''); setChecked(false);
    void (async () => {
      const source = await api<Detail>(`/api/knowledge/snapshots/${selected}`, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setDetail(source); setSelectedVersion(previous => source.versions.some(v => v.id === previous) ? previous : source.versions[0]?.id || '');
      if (source.original_available) {
        const { data } = await client.auth.getSession();
        if (!data.session) throw new Error('Sign in again before opening the archive.');
        const response = await fetch(`/api/knowledge/snapshots/${selected}/original`, { cache: 'no-store', signal: controller.signal, headers: { Authorization: `Bearer ${data.session.access_token}` } });
        if (!response.ok) throw new Error('Archived original could not be opened.');
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        url = URL.createObjectURL(blob); setOriginal(url);
      }
    })().catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url); };
  }, [open, selected, revision, api, client]);
  const version = detail?.versions.find(v => v.id === selectedVersion);
  const visibleTables = detail?.tables.filter(table => !table.version_id || table.version_id === version?.id) ?? [];
  useEffect(() => { setFrom(version?.effective_from || ''); setUntil(version?.effective_until || ''); setChecked(false); setNote(''); }, [version?.id]);

  async function decide() {
    if (!version) return;
    setBusy(true); setError('');
    try {
      await api(`/api/knowledge/versions/${version.id}/decision`, { method: 'POST', body: JSON.stringify({ action, revision: version.revision, notes: note, effective_from: from || null, effective_until: until || null, dates_verified: checked, successor_id: successor || null }) });
      setRevision(n => n + 1); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : 'Review could not be saved.'); }
    finally { setBusy(false); }
  }
  async function reviewTable(id: string, tableAction: string) {
    setBusy(true); setError('');
    try {
      await api(`/api/knowledge/tables/${id}/decision`, { method: 'POST', body: JSON.stringify({ action: tableAction, notes: note, cells_units_footnotes_checked: checked }) });
      setRevision(n => n + 1);
    } catch (e) { setError(e instanceof Error ? e.message : 'Table review could not be saved.'); }
    finally { setBusy(false); }
  }
  async function exportManifest() {
    try {
      const manifest = await api('/api/knowledge/candidate-manifest');
      const url = URL.createObjectURL(new Blob([JSON.stringify(manifest, null, 2)], { type: 'application/json' }));
      const link = document.createElement('a'); link.href = url; link.download = 'ipshakti-candidate-manifest.json'; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setError(e instanceof Error ? e.message : 'Export failed.'); }
  }

  return <Sheet open={open} onOpenChange={onOpenChange}><SheetContent className="knowledge-review">
    <SheetHeader><SheetTitle><ShieldCheck size={20}/> Source review</SheetTitle><SheetDescription>Manage official snapshots and extraction quality. Legal approval requires a separately authorized reviewer.</SheetDescription></SheetHeader>
    <div className="knowledge-toolbar"><Button variant="outline" onClick={() => void refresh().catch(e => setError(e.message))}><RefreshCw size={15}/>Refresh</Button><Button variant="outline" onClick={() => setRegistering(!registering)}>Register official source</Button><Button variant="outline" onClick={() => void exportManifest()}><Download size={15}/>Candidate manifest</Button></div>
    {error && <p className="knowledge-error" role="alert">{error}</p>}
    {registering && <form className="knowledge-register" onSubmit={event => { event.preventDefault(); const form = event.currentTarget; const data = new FormData(form); setBusy(true); void api<{ id: string }>('/api/knowledge/snapshots', { method: 'POST', body: JSON.stringify({ title: data.get('title'), authority: data.get('authority'), url: data.get('url'), topic: data.get('topic'), document_id: data.get('document_id') || null, jurisdiction: data.get('jurisdiction'), language: data.get('language'), document_type: data.get('document_type'), notification_date: data.get('notification_date') || null }) }).then(async result => { await refresh(); setSelected(result.id); setRegistering(false); }).catch(e => setError(e.message)).finally(() => setBusy(false)); }}><label>Existing instrument (for a new URL/version)<select name="document_id"><option value="">Register a separate instrument</option>{[...new Map(sources.map(source => [source.document_id, source])).values()].map(source => <option key={source.document_id} value={source.document_id}>{source.title}</option>)}</select></label><label>Title<input name="title" required minLength={5} maxLength={400}/></label><label>Authority<input name="authority" required minLength={2} maxLength={120}/></label><label>Official HTTPS URL<input name="url" type="url" required maxLength={1500}/></label><label>Jurisdiction<select name="jurisdiction"><option value="India">India</option><option value="International">International</option></select></label><label>Source language<select name="language"><option value="en">English</option><option value="hi">Hindi</option><option value="mr">Marathi</option></select></label><label>Document type<select name="document_type">{['act','rules','regulations','guidance','treaty','faq','notification','other'].map(type => <option key={type} value={type}>{type}</option>)}</select></label><label>Proposed notification date<input name="notification_date" type="date"/></label><label>Topic<select name="topic"><option value="patent">Patent</option><option value="pct">PCT</option><option value="ayush">AYUSH</option><option value="food">Food</option><option value="biodiversity">Biodiversity</option></select></label><Button disabled={busy}>Register for discovery</Button><p>Registration cannot activate evidence or import personal uploads.</p></form>}
    <div className="knowledge-workspace"><nav aria-label="Source snapshots" className="knowledge-list">{sources.map(s => <button key={s.id} className={selected === s.id ? 'selected' : ''} onClick={() => setSelected(s.id)}><strong>{s.title}</strong><span>{s.state} · {s.versions} passages · {s.tables} tables</span></button>)}</nav>
      <main className="knowledge-detail">{detail ? <>
        <h2>{detail.title}</h2><p>{detail.authority} · {detail.state}</p><p>Declared hash: <code>{detail.declared_hash}</code> ({detail.hash_kind})</p><p>Archived byte hash: <code>{detail.body_sha256 || 'Not available'}</code></p><a href={detail.official_url} target="_blank" rel="noopener noreferrer">Open live official URL (may change)</a><Button variant="outline" disabled={busy} onClick={() => { setBusy(true); void api<{ status: string; snapshot_id: string }>(`/api/knowledge/snapshots/${detail.id}/check`, { method: 'POST' }).then(async result => { await refresh(); setSelected(result.snapshot_id); if (result.status === 'unchanged') setError('No byte change detected. This is not a legal-currency check.'); }).catch(e => setError(e.message)).finally(() => setBusy(false)); }}>Check official source for changes</Button>
        {original ? <><a className="knowledge-download" href={original} download={`snapshot-${detail.id}.${detail.media_type === 'application/pdf' ? 'pdf' : 'txt'}`}>Download archived original</a>{detail.media_type === 'application/pdf' && <iframe title="Immutable archived official document" src={`${original}#page=${version?.page_start ?? 1}`} sandbox="" className="knowledge-pdf"/>}</> : <p>No immutable original bytes are available for this record. A live URL is not archival proof.</p>}
        <label>Review notes<textarea value={note} onChange={e => setNote(e.target.value)} minLength={12} maxLength={2000} rows={3}/></label><div className="knowledge-toolbar">{detail.state === 'extracted' && <Button disabled={busy || note.trim().length < 12} onClick={() => { setBusy(true); void api(`/api/knowledge/snapshots/${detail.id}/decision`, { method: 'POST', body: JSON.stringify({ action: 'technical_approve', expected_state: detail.state, notes: note }) }).then(() => { setRevision(n => n + 1); return refresh(); }).catch(e => setError(e.message)).finally(() => setBusy(false)); }}>Approve archived extraction technically</Button>}<Button variant="outline" disabled={busy || note.trim().length < 12 || detail.state === 'quarantined'} onClick={() => { setBusy(true); void api(`/api/knowledge/snapshots/${detail.id}/decision`, { method: 'POST', body: JSON.stringify({ action: 'quarantine', expected_state: detail.state, notes: note }) }).then(() => { setRevision(n => n + 1); return refresh(); }).catch(e => setError(e.message)).finally(() => setBusy(false)); }}>Quarantine source (excludes its evidence)</Button></div><label>Extracted provision<select value={selectedVersion} onChange={e => setSelectedVersion(e.target.value)}>{detail.versions.map(v => <option key={v.id} value={v.id}>{v.locator} · {v.state}</option>)}</select></label>
        {version && <><p>PDF pages {version.page_start || '?'}–{version.page_end || '?'} · {version.state} · revision {version.revision}</p><pre className="knowledge-extraction">{version.original_text}</pre><p>Text SHA-256: <code>{version.text_sha256}</code></p><div className="knowledge-decision"><label>Decision<select value={action} onChange={e => setAction(e.target.value)}><option value="quarantine">Quarantine</option><option value="technical_approve">Approve extraction technically</option>{legalReviewer && <><option value="legal_approve">Record independent legal review</option><option value="activate">Activate reviewed version</option><option value="supersede">Supersede with reviewed successor</option></>}</select></label>{legalReviewer && <><label>Effective from<input type="date" value={from} onChange={e => setFrom(e.target.value)}/></label><label>Effective until (exclusive)<input type="date" value={until} onChange={e => setUntil(e.target.value)}/></label><label>Successor version ID<input value={successor} onChange={e => setSuccessor(e.target.value)}/></label><label className="knowledge-check"><input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)}/>I independently checked dates, applicable conditions and any table cells, units and footnotes.</label></>}<Button disabled={busy || note.trim().length < 12} onClick={() => void decide()}>Save audited decision</Button></div></>}
        {!legalReviewer && <p className="knowledge-boundary">Source-management access only. You cannot legally approve or activate evidence.</p>}
        <h3>Table extraction candidates</h3>{visibleTables.length === 0 && <p>No table artifacts belong to this selected passage.</p>}{visibleTables.map(t => <details key={t.id}><summary>Page {t.page} · {t.state} · {t.payload.cells.length} detected cells</summary><p>{t.payload.extraction_method} · page coordinates {t.payload.bbox.join(', ')}</p><div className="knowledge-table-scroll"><table><thead><tr><th>Row</th><th>Column</th><th>Text</th><th>Span</th></tr></thead><tbody>{t.payload.cells.map((c, i) => <tr key={i}><td>{c.row}</td><td>{c.column}</td><td>{c.text}</td><td>{c.row_span} × {c.column_span}</td></tr>)}</tbody></table></div><p>Units: {t.payload.units.join('; ') || 'Not verified'}</p><p>Footnotes: {t.payload.footnotes.join('; ') || 'Check archived page and extraction artifact'}</p><Button variant="outline" disabled={busy || note.trim().length < 12} onClick={() => void reviewTable(t.id, 'quarantine')}>Quarantine table</Button>{legalReviewer && <Button disabled={busy || !checked || note.trim().length < 12} onClick={() => void reviewTable(t.id, 'legal_approve')}>Approve checked table</Button>}</details>)}
        <h3>Proposed structural links</h3><ul>{detail.links.slice(0, 50).map(l => <li key={l.id}>{l.kind}: {l.target_locator} ({l.reviewed ? 'reviewed' : 'proposed; not proof of applicability'})</li>)}</ul>
        <h3>Audit history</h3>{detail.events.length === 0 ? <p>No human review decisions recorded.</p> : <ol>{detail.events.map(e => <li key={e.sequence}><strong>{e.action}</strong> · {new Date(e.created_at).toLocaleString()}<pre>{JSON.stringify(e.details, null, 2)}</pre></li>)}</ol>}
      </> : <p>{selected ? 'Loading immutable source record…' : 'No sources registered.'}</p>}</main>
    </div>
  </SheetContent></Sheet>;
}
