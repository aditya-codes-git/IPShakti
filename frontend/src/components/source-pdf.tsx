import { useEffect, useState } from 'react';
import type { Evidence } from '@/types';
import type { ComponentType } from 'react';

export type PdfPreviewProps = { url: string; pages: [number, number] | null; quotes: string[] };

function citedPages(source: Evidence, archivedPages?: [number, number]): [number, number] | null {
  const locator = source.locator.match(/\bPDF pages? (\d+)(?:[–-](\d+))?(?=\s*·|$)/i);
  if (locator) return [Number(locator[1]), Number(locator[2] ?? locator[1])];
  return archivedPages ?? null;
}

export function SourcePdf({ source, quotes }: { source: Evidence; quotes: string[] }) {
  const [state, setState] = useState<'loading' | 'missing' | 'error' | {
    Viewer: ComponentType<PdfPreviewProps>; url: string; pages?: [number, number];
  }>('loading');
  const { id, url, version, checked_on } = source;

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      const query = new URLSearchParams({ url, version, checked_on, evidence_id: id });
      const response = await fetch(`/api/source-pdfs?${query}`, { signal: controller.signal });
      if (response.status === 404) {
        if (!controller.signal.aborted) setState('missing');
        return;
      }
      if (!response.ok) throw new Error('Source metadata unavailable');
      const { pdf_url: pdfUrl, pages } = await response.json();
      if (typeof pdfUrl !== 'string' || !/^\/api\/source-pdfs\/[a-f\d]{64}$/.test(pdfUrl)) {
        throw new Error('Invalid archived source path');
      }
      const { PdfPreview } = await import('./source-pdf-preview');
      if (!controller.signal.aborted) setState({ Viewer: PdfPreview, url: pdfUrl, pages });
    }
    void load().catch(() => { if (!controller.signal.aborted) setState('error'); });
    return () => controller.abort();
  }, [id, url, version, checked_on]);

  if (state === 'missing') return <p role="status">No preview is available for this source version. Use the official source link below.</p>;
  if (state === 'error') return <p role="status">PDF preview unavailable. Use the official source link below.</p>;
  if (state === 'loading') return <p role="status">Checking for an archived PDF…</p>;
  return <state.Viewer url={state.url} pages={citedPages(source, state.pages)} quotes={quotes}/>;
}
