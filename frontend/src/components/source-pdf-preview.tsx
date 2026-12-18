import { useEffect, useMemo, useRef, useState } from 'react';
import { AnnotationMode, getDocument, GlobalWorkerOptions, TextLayer, type PDFDocumentProxy } from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { ChevronLeft, ChevronRight, Minus, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { locatePdfQuote, type PdfTextRun } from '@/lib/pdf-quote';
import type { PdfPreviewProps } from './source-pdf';
import './source-pdf.css';

GlobalWorkerOptions.workerSrc = workerUrl;

type Piece = ReturnType<typeof locatePdfQuote>[number][number];
type PageMatches = Map<number, Piece[]>;

async function findHighlights(pdf: PDFDocumentProxy, first: number, last: number, quotes: string[]) {
  const highlights: PageMatches = new Map();
  if (!quotes.length || last - first >= 12) return highlights;
  const runs: PdfTextRun[] = [];
  const positions: { page: number; runIndex: number }[] = [];
  for (let page = first; page <= last; page++) {
    const { items } = await (await pdf.getPage(page)).getTextContent();
    const text = items.filter(item => 'str' in item);
    text.forEach((run, runIndex) => {
      runs.push({ str: run.str, hasEOL: run.hasEOL || runIndex === text.length - 1 });
      positions.push({ page, runIndex });
    });
  }
  for (const quote of quotes) {
    const matches = locatePdfQuote(runs, quote);
    if (matches.length !== 1) continue;
    for (const piece of matches[0]) {
      const { page, runIndex } = positions[piece.runIndex];
      const pagePieces = highlights.get(page) ?? [];
      pagePieces.push({ ...piece, runIndex });
      highlights.set(page, pagePieces);
    }
  }
  return highlights;
}

function PdfPage({ pdf, number, zoom, pieces, onMarked }: {
  pdf: PDFDocumentProxy; number: number; zoom: number; pieces?: Piece[]; onMarked: (count: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const paper = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');

  useEffect(() => {
    const element = container.current!;
    const observer = new ResizeObserver(() => setWidth(Math.floor(element.clientWidth)));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!width) return;
    const surface = canvas.current!;
    const textElement = layer.current!;
    const markers = overlay.current!;
    const sheet = paper.current!;
    let cancelled = false;
    let rendering: ReturnType<Awaited<ReturnType<PDFDocumentProxy['getPage']>>['render']> | undefined;
    let textLayer: TextLayer | undefined;
    setState('loading');
    onMarked(0);
    async function draw() {
      const page = await pdf.getPage(number);
      if (cancelled) return;
      const viewport = page.getViewport({ scale: width * zoom / page.getViewport({ scale: 1 }).width });
      const ratio = Math.min(devicePixelRatio || 1, 2);
      surface.width = Math.floor(viewport.width * ratio);
      surface.height = Math.floor(viewport.height * ratio);
      sheet.style.width = `${viewport.width}px`;
      sheet.style.height = `${viewport.height}px`;
      sheet.style.setProperty('--total-scale-factor', String(viewport.scale * viewport.userUnit));
      rendering = page.render({ canvas: surface, viewport, transform: [ratio, 0, 0, ratio, 0, 0],
        annotationMode: AnnotationMode.DISABLE });
      textLayer = new TextLayer({ container: textElement, viewport, textContentSource: page.streamTextContent() });
      await Promise.all([rendering.promise, textLayer.render()]);
      if (cancelled) return;
      const origin = sheet.getBoundingClientRect();
      const boxes: DOMRect[] = [];
      if (pieces) {
        for (const piece of pieces) {
          const text = textLayer.textDivs[piece.runIndex]?.firstChild;
          if (!(text instanceof Text) || piece.to > text.length) {
            boxes.length = 0;
            break;
          }
          const range = document.createRange();
          range.setStart(text, piece.from);
          range.setEnd(text, piece.to);
          boxes.push(...Array.from(range.getClientRects()).filter(box => box.width > 0 && box.height > 0));
        }
      }
      markers.replaceChildren(...boxes.map(box => {
        const mark = document.createElement('span');
        Object.assign(mark.style, { left: `${box.left - origin.left}px`, top: `${box.top - origin.top}px`,
          width: `${box.width}px`, height: `${box.height}px` });
        return mark;
      }));
      if (boxes.length && container.current) {
        container.current.scrollTop = Math.max(0, boxes[0].top - origin.top - 32);
        container.current.scrollLeft = Math.max(0, boxes[0].left - origin.left - 24);
      }
      onMarked(boxes.length);
      setState('ready');
    }
    void draw().catch(() => { if (!cancelled) setState('error'); });
    return () => {
      cancelled = true;
      rendering?.cancel();
      textLayer?.cancel();
      textElement.replaceChildren();
      markers.replaceChildren();
    };
  }, [pdf, number, zoom, pieces, width, onMarked]);

  return <div ref={container} className="source-pdf-page" aria-busy={state === 'loading'}>
    {state === 'loading' && <p role="status">Rendering page…</p>}
    {state === 'error' && <p role="status">Couldn’t render this page. Use the official source link.</p>}
    <div ref={paper} className="source-pdf-paper" style={{ visibility: state === 'ready' ? 'visible' : 'hidden' }}>
      <canvas ref={canvas} aria-hidden="true"/>
      <div ref={layer} className="textLayer" aria-label={`PDF page ${number}`}/>
      <div ref={overlay} className="source-pdf-highlights" aria-hidden="true"/>
    </div>
  </div>;
}

export function PdfPreview({ url, pages, quotes }: PdfPreviewProps) {
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [error, setError] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [page, setPage] = useState(1);
  const [matches, setMatches] = useState<PageMatches | null>(null);
  const [marked, setMarked] = useState(0);
  const [start, end] = pages ?? [];
  const quoteKey = JSON.stringify(quotes);
  const citedQuotes = useMemo(() => JSON.parse(quoteKey) as string[], [quoteKey]);

  useEffect(() => {
    let active = true;
    const assets = new URL('/pdfjs/', window.location.origin);
    const task = getDocument({ url, disableStream: true, disableAutoFetch: true, enableXfa: false,
      wasmUrl: new URL('wasm/', assets).href, standardFontDataUrl: new URL('standard_fonts/', assets).href,
      cMapUrl: new URL('cmaps/', assets).href, iccUrl: new URL('iccs/', assets).href });
    void task.promise.then(document => { if (active) setPdf(document); }).catch(() => { if (active) setError(true); });
    return () => { active = false; void task.destroy().catch(() => {}); };
  }, [url]);

  useEffect(() => {
    if (!pdf) return;
    let active = true;
    const first = start && start <= pdf.numPages ? start : 1;
    setPage(first);
    setMatches(null);
    const last = Math.min(end ?? first, pdf.numPages);
    const result = start ? findHighlights(pdf, first, last, citedQuotes) : Promise.resolve(new Map<number, Piece[]>());
    void result.then(found => {
      if (!active) return;
      setMatches(found);
      if (found.size) setPage(Math.min(...found.keys()));
    }).catch(() => { if (active) setMatches(new Map()); });
    return () => { active = false; };
  }, [pdf, start, end, citedQuotes]);

  if (error) return <p role="status">Couldn’t load the archived PDF. Use the official source link.</p>;
  if (!pdf || !matches) return <p role="status">Opening archived PDF…</p>;
  const matchedPages = [...matches.keys()].sort((a, b) => a - b);
  return <section className="source-pdf" aria-label="Archived PDF">
    <div className="reader-zoom">
      <h3>Archived PDF</h3>
      <Button type="button" variant="ghost" size="icon" aria-label="Zoom out" disabled={zoom <= 1} onClick={()=>setZoom(value=>value - .25)}><Minus size={16}/></Button>
      <button type="button" aria-label="Fit PDF to width" onClick={()=>setZoom(1)}>{zoom === 1 ? 'Fit' : zoom * 100 + '%'}</button>
      <Button type="button" variant="ghost" size="icon" aria-label="Zoom in" disabled={zoom >= 2.5} onClick={()=>setZoom(value=>value + .25)}><Plus size={16}/></Button>
    </div>
    <div className="source-pdf-toolbar">
      <Button type="button" variant="outline" size="icon" aria-label="Previous PDF page" disabled={page <= 1} onClick={() => setPage(value => value - 1)}><ChevronLeft size={16}/></Button>
      <span role="status">Page {page} of {pdf.numPages}</span>
      <Button type="button" variant="outline" size="icon" aria-label="Next PDF page" disabled={page >= pdf.numPages} onClick={() => setPage(value => value + 1)}><ChevronRight size={16}/></Button>
    </div>
    {matchedPages.length > 1 && <div className="source-pdf-toolbar" aria-label="Pages with cited text">{matchedPages.map(value =>
      <Button key={value} type="button" variant="outline" size="sm" aria-current={value === page ? 'page' : undefined} onClick={() => setPage(value)}>Page {value}</Button>)}</div>}
    {marked > 0 && <p role="status">Cited text highlighted on page {page}.</p>}
    {!matches.size && <p role="status">{!start ? 'The exact PDF page is unavailable. Select Passage to read the cited text.' : citedQuotes.length
      ? 'The exact text could not be located in the PDF. Select Passage to read the cited text.' : 'Showing the cited page.'}</p>}
    <PdfPage key={page} zoom={zoom} pdf={pdf} number={page} pieces={matches.get(page)} onMarked={setMarked}/>
  </section>;
}
