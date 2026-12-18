import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ArrowDown, ArrowRight, ArrowUp, Plus, BookOpen, CircleHelp, FileText, Globe2, Languages, SquarePen, PanelLeftOpen, LoaderCircle, LockKeyhole, Menu, MessageSquare, MessageSquarePlus, Moon, PanelLeftClose, ShieldCheck, Sparkles, Sun, X, ExternalLink, Trash2, Pin, Search, Pause, Play, Mic, Square, ImagePlus, Volume2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger, SheetClose } from '@/components/ui/sheet';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { ResearchContext } from '@/components/research-workspace';
import { useResearchPlatform, type Destination, type WorkspaceDetail } from '@/lib/research-platform';
import { NativeHome, PlatformNavigation, WorkspaceCreate, WorkspaceView, MyResearch, FindingsList, ReportsView, SourceLibrary, Spotlight, PageHeading, NavigationLinks, destinations } from '@/components/research-platform';
import { useSidebarResize } from '@/lib/use-sidebar-resize';
import { ResearchDesk, ResearchSessions, ResearchTabs, type ResearchTab } from '@/components/research-desk';
import { GlassActionButton } from '@/components/liquid-glass/glass-action-button';
import { ChevronDown, Check, SlidersHorizontal } from 'lucide-react';
import { ChatTools } from '@/components/chat-tools';
import { IntelligenceSymbol, IntelligenceSymbolProvider } from '@/components/intelligence-symbol';
import { ChatAnswer } from '@/components/chat-answer';
import { SourcePdf } from '@/components/source-pdf';
import { ClarificationPanel } from '@/components/clarification-panel';
import { clarificationSummary } from '@/lib/clarifications';
import { SidebarHistory } from '@/components/sidebar-history';
import { Brand, BrandMark } from '@/components/brand';
import { DeleteChatDialog } from '@/components/delete-chat-dialog';
import { AccountMenu } from '@/components/account-menu';
import { AccountSettings } from '@/components/account-settings';
import { LabelReviewPanel } from '@/components/label-review-panel';
import { KnowledgeReview } from '@/components/knowledge-review';
import { useRecorder, useSpeech, voicePreferences } from '@/lib/use-voice';
import { emptyFacts, type Answer, type AnswerLanguage, type Evidence, type Facts, type FactSuggestions, type Health, type InputContext, type Jurisdiction, type Theme, type Turn, type QuestionDraft } from '@/types';
import { languageOptions, savedLanguage } from '@/lib/languages';
import { useAuth } from './auth';
import { useChatHistory, type SavedChat, type SavedChatDetail } from '@/lib/chat-history';



function IconButton({ label, onClick, children, className = '', disabled = false, buttonRef, tooltip = true }: {
  label: string; onClick: React.MouseEventHandler<HTMLButtonElement>; children: React.ReactNode; className?: string; disabled?: boolean; buttonRef?: React.Ref<HTMLButtonElement>; tooltip?: boolean;
}) {
  const button = <Button ref={buttonRef} variant="ghost" size="icon" aria-label={label} onClick={onClick} className={className} disabled={disabled}>{children}</Button>;
  return tooltip ? <Tooltip><TooltipTrigger asChild>{button}</TooltipTrigger><TooltipContent>{label}</TooltipContent></Tooltip> : button;
}

const authorityDemos: Record<string, { scope: string; question: string; jurisdiction: Jurisdiction }> = {
  'IP India': { scope: 'Selected Section 3 patent exclusions.', question: 'What does Section 3(p) say about traditional knowledge and patents?', jurisdiction: 'India' },
  'WIPO': { scope: 'Selected PCT articles and explanatory FAQ.', question: 'Does a PCT application give me a worldwide patent?', jurisdiction: 'International' },
  'Ministry of Ayush': { scope: 'Drug definitions only. Compilation through December 2016.', question: 'What does AYUSH mean by an Ayurvedic drug?', jurisdiction: 'India' },
  'FSSAI': { scope: 'Ayurveda Aahara definition and exclusions. Order dated 1 September 2025.', question: 'What is the FSSAI definition of Ayurveda Aahara, including its exclusions?', jurisdiction: 'India' },
  'National Biodiversity Authority': { scope: 'Core biodiversity and benefit-sharing objectives. FAQ 2 only.', question: 'Why was the Biological Diversity Act enacted? Explain its core objectives.', jurisdiction: 'India' },
};

function hasPendingQuestion(answer?: Answer | null) {
  return answer?.status === 'clarification' || !!answer?.clarification_questions?.length;
}

function SourceCoverage({ busy, onAsk }: { busy: boolean; onAsk: (question: string, jurisdiction: Jurisdiction) => void }) {
  const [sources, setSources] = useState<{id: string; authority: string; title: string; url: string; version: string; topic: string}[] | null>(null);
  const [coverage, setCoverage] = useState<Record<string, string> | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { fetch('/api/sources').then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(data => { setSources(data.sources); setCoverage(data.coverage ?? null); }).catch(() => setFailed(true)); }, []);
  const authorities = [...new Set(sources?.map(s => s.authority))];
  return <><p className="source-count">{sources ? `${authorities.length} official authorities · ${sources.length} source documents` : failed ? 'Source inventory unavailable. Please reload.' : 'Loading source inventory…'}</p><div className="coverage-sources">{authorities.map(authority => <div key={authority}><FileText size={20}/><span><strong>{authority}</strong><p>{coverage ? [...new Set(sources?.filter(s => s.authority === authority).map(s => coverage[s.topic]).filter(Boolean))].join(' ') : authorityDemos[authority]?.scope}</p>{sources?.filter(s => s.authority === authority).map(s => <a className="catalog-link" key={s.id} href={s.url} target="_blank" rel="noopener noreferrer" title={s.version}>{s.title}<ExternalLink size={12}/></a>)}{authorityDemos[authority] && <Button variant="outline" size="sm" disabled={busy} onClick={() => onAsk(authorityDemos[authority].question, authorityDemos[authority].jurisdiction)}>Try a question<ArrowRight size={14}/></Button>}</span></div>)}</div><div className="notice"><CircleHelp size={18}/><p>Selected dated excerpts, not complete regulatory coverage. Individual approval and eligibility decisions, current fees, export approvals and medical advice remain outside scope.</p></div></>;
}

export default function App() {
  const { client: authClient, session } = useAuth();
  const history = useChatHistory(authClient);
  const platform = useResearchPlatform(history.api);
  const [spotlightOpen,setSpotlightOpen]=useState(false);
  const [composerFocused,setComposerFocused]=useState(false);
  const [inspectorWidth,setInspectorWidth]=useState(420);
  const [phone, setPhone] = useState(() => matchMedia('(max-width:600px)').matches);
  useEffect(() => {
    const query = matchMedia('(max-width:600px)');
    const update = () => setPhone(query.matches);
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);
  const [wide,setWide]=useState(()=>matchMedia('(min-width:1101px)').matches);
  useEffect(()=>{const query=matchMedia('(min-width:1101px)');const update=()=>setWide(query.matches);query.addEventListener('change',update);return()=>query.removeEventListener('change',update);},[]);
  useEffect(()=>{const shortcut=(event:KeyboardEvent)=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();setSpotlightOpen(value=>!value);}};document.addEventListener('keydown',shortcut);return()=>document.removeEventListener('keydown',shortcut);},[]);
  const [knowledgeOpen, setKnowledgeOpen] = useState(false);
  const [knowledgeAccess, setKnowledgeAccess] = useState({ enabled: false, admin: false, legal_reviewer: false });
  const [legalAsOf, setLegalAsOf] = useState('');
  useEffect(() => { void history.api<typeof knowledgeAccess>('/api/knowledge/access').then(setKnowledgeAccess).catch(() => {}); }, [history.api]);
  const [activeChat, setActiveChat] = useState<string | null>(null);
  const [deletedChatViews,setDeletedChatViews]=useState<string[]>([]);
  const [clearedChatViews,setClearedChatViews]=useState(0);
  const activeChatRef = useRef<string | null>(null);
  const chatLoadVersion = useRef(0);
  const createdChats = useRef(new Set<string>());
  const firstMessages = useRef(new Map<string, object>());
  const [historyNotice, setHistoryNotice] = useState('');
  const [pendingDelete, setPendingDelete] = useState<SavedChat | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState('');
  const deleteFocus = useRef<HTMLElement | null>(null);
  const [resumePending, setResumePending] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [labelOpen, setLabelOpen] = useState(false);
  const [voice, setVoice] = useState(() => voicePreferences(session.user.user_metadata.preferences?.voice));
  const voiceRef = useRef(voice); voiceRef.current = voice;
  const draftKind = useRef<'text' | 'voice'>('text');
  const [mediaNote, setMediaNote] = useState('');
  const [suggesting, setSuggesting] = useState(false);
  const [suggestionNote, setSuggestionNote] = useState('');
  const suggestionController = useRef<AbortController | null>(null);
  function cancelSuggestions() { suggestionController.current?.abort(); suggestionController.current = null; setSuggesting(false); setSuggestionNote(''); }
  useEffect(() => () => suggestionController.current?.abort(), []);
  const [answerLanguage, setAnswerLanguage] = useState<AnswerLanguage>(() => savedLanguage(session.user.user_metadata.preferences?.answer_language));
  const [chatTextSize, setChatTextSize] = useState(() => [16, 18, 20].includes(session.user.user_metadata.preferences?.text_size) ? session.user.user_metadata.preferences.text_size as number : 16);
  const requestController = useRef<AbortController | null>(null);
  useEffect(() => () => requestController.current?.abort(), []);
  async function signOut() {
    const { error } = await authClient.auth.signOut({ scope: 'local' });
    if (error) throw error;
  }
  const [jurisdiction, setJurisdiction] = useState<Jurisdiction>(session.user.user_metadata.preferences?.jurisdiction === 'International' ? 'International' : 'India');
  const [facts, setFacts] = useState<Facts>(emptyFacts);
  const [input, setInput] = useState('');
  // Keep unfinished text in this signed-in session only, scoped to its conversation.
  const drafts = useRef(new Map<string, {text:string; scope:Jurisdiction; language:AnswerLanguage}>());
  const restorePosition = useRef(false);
  useEffect(() => {
    const key = activeChat ?? 'home';
    if (input) drafts.current.set(key, {text:input, scope:jurisdiction, language:answerLanguage});
    else drafts.current.delete(key);
  }, [activeChat, input, jurisdiction, answerLanguage]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [drawer, setDrawer] = useState<Evidence | null>(null);
  const [sourceOpen, setSourceOpen] = useState(false);
  const [sourceNotes, setSourceNotes] = useState<string[]>([]);
  const [sourceQuotes, setSourceQuotes] = useState<string[]>([]);
  const [coverageOpen, setCoverageOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [startingResearch,setStartingResearch]=useState(false);
  const preparedResearch=useRef<{question:string;facts:Facts;jurisdiction:Jurisdiction;language:AnswerLanguage}|null>(null);
  useEffect(()=>{if(platform.destination!=='home'){preparedResearch.current=null;setStartingResearch(false);}},[platform.destination]);
  const sidebar=useSidebarResize();
  const sidebarOpen=sidebar.open;
  const [evidenceOpen, setEvidenceOpen] = useState(true);
  const [mobileEvidenceOpen, setMobileEvidenceOpen] = useState(false);
  const [revealedTurn, setRevealedTurn] = useState<string | null>(null);
  const [researchComplete, setResearchComplete] = useState(false);
  const onRevealComplete = useCallback((id: string) => {setRevealedTurn(id);setResearchComplete(true);}, []);
  useEffect(()=>{if(!researchComplete)return;const timer=setTimeout(()=>setResearchComplete(false),2400);return()=>clearTimeout(timer);},[researchComplete]);
  const [chatSearchOpen, setChatSearchOpen] = useState(false);
  const chatSearchInput = useRef<HTMLInputElement>(null);
  const chatSearchButton = useRef<HTMLButtonElement>(null);
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [questionsOpen, setQuestionsOpen] = useState(false);
  const questionDrafts = useRef<Record<string,QuestionDraft>>({});
  const pendingTurn = turns[turns.length - 1];
  const [showJump, setShowJump] = useState(false);
  const [composerTextHeight, setComposerTextHeight] = useState(49);
  const [theme, setTheme] = useState<Theme>(() => ['light','dark'].includes(session.user.user_metadata.preferences?.theme) ? session.user.user_metadata.preferences.theme as Theme : document.documentElement.classList.contains('dark') ? 'dark' : 'light');
  const viewport = useRef<HTMLDivElement>(null);
  const conversationContent = useRef<HTMLDivElement>(null);
  const followFrame = useRef<number | null>(null);
  const programmaticScroll = useRef(false);
  const previousScrollTop = useRef(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const sourceFocus = useRef<HTMLElement | null>(null);
  const followLatest = useRef(true);
  const themeTransitionRunning = useRef(false);
  const reducedMotion = useReducedMotion();
  const compact = turns.length > 0;
  const chromeTransition = { duration: reducedMotion ? 0 : 0.32, ease: [0.22, 1, 0.36, 1] as const };
  const speech = useSpeech(voice, history.api, session.user.id);
  const recorder = useRecorder(history.api, (text,warnings) => { setInput(previous => (previous ? previous.trimEnd()+' '+text : text).slice(0,3000)); draftKind.current = 'voice'; setMediaNote('Transcript ready. Review or edit it, then send.'+(warnings.length?' '+warnings.join(' '):'')); inputRef.current?.focus({ preventScroll:true }); }, speech.stop);
  const mediaBusy = recorder.state !== 'idle';
  async function suggestFacts() {
    if (!pendingQuestion || busy || suggesting) return;
    const controller = new AbortController(); suggestionController.current = controller;
    const timer = setTimeout(() => controller.abort(), 50000);
    setSuggesting(true); setSuggestionNote('');
    try { const result = await history.api<FactSuggestions>('/api/media/suggest-facts',{ method:'POST',body:JSON.stringify({text:pendingQuestion}),signal:controller.signal }); if (suggestionController.current !== controller) return; setFacts(result.facts); setSuggestionNote('Suggestions filled from explicit wording. Check them before continuing; unknown fields need your input.'); }
    catch (error) { if (suggestionController.current !== controller) return; setSuggestionNote(error instanceof Error ? error.message : 'Select the details manually.'); }
    finally { clearTimeout(timer); if (suggestionController.current === controller) { suggestionController.current = null; setSuggesting(false); } }
  }
  useLayoutEffect(() => { document.documentElement.style.setProperty('--chat-text-size', `${chatTextSize}px`); }, [chatTextSize]);
  async function clearHistory() {
    if (busy) throw new Error('Wait for the current request to finish.');
    setBusy(true);
    try {
      await history.api('/api/conversations', { method: 'DELETE', body: JSON.stringify({ confirmation: 'DELETE ALL CHATS' }) });
      setClearedChatViews(value=>value+1);
      history.clear(); firstMessages.current.clear(); createdChats.current.clear(); drafts.current.clear(); reset();
    } finally { setBusy(false); }
  }

  function selectChat(id: string | null) {
    activeChatRef.current = id; setActiveChat(id);
    const url = new URL(window.location.href);
    url.searchParams.delete('workspace');
    if (id) url.searchParams.set('chat', id); else url.searchParams.delete('chat');
    window.history.replaceState(null, '', url);
  }
  function restoreChat(detail: SavedChatDetail) {
    setTurns(detail.turns.map(turn => ({ id: turn.id, question: turn.question, answer: turn.answer ?? undefined,
      context_notice: turn.context_notice, seconds: turn.seconds ?? undefined, facts: turn.facts, jurisdiction: turn.jurisdiction, language: turn.language ?? 'auto', clarification_reply:turn.clarification_reply, input_type:turn.input_type, label:turn.label, legal_as_of:turn.legal_as_of ?? null, restored: true,
      error: turn.error ?? (!turn.answer ? (turn.status === 'generating' && turn.recent ? 'This response is still being generated…' : 'This response was interrupted. Please retry.') : undefined) })));
    const last = detail.turns.at(-1);
    setFacts((hasPendingQuestion(last?.answer) || last?.answer?.routing?.pipeline === 'answer_rebuild' ? last?.answer?.facts_used : undefined) ?? last?.facts ?? emptyFacts); setJurisdiction(last?.jurisdiction ?? 'India');
    setLegalAsOf(last?.legal_as_of ?? '');
    setAnswerLanguage(last?.language ?? savedLanguage(session.user.user_metadata.preferences?.answer_language));
    const pending = !!last && hasPendingQuestion(last.answer);
    setPendingQuestion(pending ? last.question : null);
    setQuestionsOpen(pending);
    setResumePending(detail.turns.some(turn => turn.status === 'generating' && turn.recent));
  }
  async function openChat(id: string, workspace?: WorkspaceDetail, workspaceId?: string) {
    if (busy) return;
    cancelSuggestions(); speech.stop(); recorder.cancel(); setMediaNote(''); draftKind.current = 'text';
    const version = ++chatLoadVersion.current;
    setBusy(true); setHistoryNotice(''); setMobileMenuOpen(false); setQuestionsOpen(false);
    try {
      const [detail,context] = await Promise.all([
        history.api<SavedChatDetail>(`/api/conversations/${encodeURIComponent(id)}`),
        workspaceId?history.api<WorkspaceDetail>(`/api/research/workspaces/${encodeURIComponent(workspaceId)}`):Promise.resolve(workspace??platform.detail),
      ]);
      if (version !== chatLoadVersion.current) return;
      platform.setDetail(context?.conversations.some(chat=>chat.id===id)?context:null);
      platform.setDestination('conversation');setSourceOpen(false);
      pauseFollowing(); selectChat(id); createdChats.current.add(id);
      const draft = drafts.current.get(id);
      setInput(draft?.text ?? '');
      restorePosition.current = true;
      restoreChat(detail);
      if (draft) setAnswerLanguage(draft.language);
      setShowJump(false);
    } catch (error) { platform.setNotice(error instanceof Error ? error.message : 'Could not open this chat.'); }
    finally { if (version === chatLoadVersion.current) setBusy(false); }
  }
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('chat');
    if (id && /^[0-9a-f-]{36}$/i.test(id)) void openChat(id);
    // Restore once per account mount. Selection is handled by openChat.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (!resumePending || !activeChat) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      try {
        const detail = await history.api<SavedChatDetail>(`/api/conversations/${activeChat}`);
        if (!stopped && activeChatRef.current === activeChat) restoreChat(detail);
      } catch { if (!stopped) setResumePending(false); }
      if (!stopped) timer = setTimeout(() => void check(), 3000);
    }
    timer = setTimeout(() => void check(), 2000);
    return () => { stopped = true; clearTimeout(timer); };
  }, [resumePending, activeChat, history.api]);
  async function deleteChat(chat: SavedChat) {
    if (busy || deleting) return;
    setBusy(true); setDeleting(true); setDeleteError('');
    try {
      await history.api(`/api/conversations/${chat.id}`, { method: 'DELETE' });
      setDeletedChatViews(previous=>[...previous,chat.id]);
      drafts.current.delete(chat.id);
      history.remove(chat.id); if (activeChatRef.current === chat.id) reset();
      setPendingDelete(null);
    } catch (error) { setDeleteError(error instanceof Error ? error.message : 'Could not delete this chat. Please retry.'); }
    finally { setBusy(false); setDeleting(false); }
  }

  useEffect(() => { fetch('/api/health').then(response => { if (!response.ok) throw new Error(); return response.json(); }).then(setHealth).catch(() => setHealth(null)); }, []);
  useLayoutEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    document.documentElement.style.colorScheme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#0b0b0b' : '#ffffff');
    try { localStorage.setItem('ipshakti-theme', theme); } catch { /* Storage may be disabled in a private browser. */ }
  }, [theme]);

  async function toggleTheme(event: React.MouseEvent<HTMLButtonElement>) {
    if (themeTransitionRunning.current) return;
    const next: Theme = theme === 'light' ? 'dark' : 'light';
    const commit = () => { flushSync(() => setTheme(next)); };
    if (reducedMotion || !document.startViewTransition) { commit(); return; }
    const rect = event.currentTarget.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    themeTransitionRunning.current = true;
    try {
      const transition = document.startViewTransition(commit);
      await transition.ready;
      await document.documentElement.animate({
        clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`],
      }, { duration: 520, easing: 'cubic-bezier(.22,1,.36,1)', pseudoElement: '::view-transition-new(root)' }).finished;
      await transition.finished;
    } catch {
      // Unsupported/interrupted transitions must still apply the user's choice.
      commit();
    } finally { themeTransitionRunning.current = false; }
  }
  useLayoutEffect(() => {
    if (restorePosition.current && viewport.current) {
      restorePosition.current = false;
      const region = viewport.current;
      const latest = conversationContent.current?.querySelector('.turn:last-child');
      region.scrollTop = latest && turns.length > 1
        ? region.scrollTop + latest.getBoundingClientRect().top - region.getBoundingClientRect().top - 16
        : 0;
      previousScrollTop.current = region.scrollTop;
      followLatest.current = region.scrollHeight - region.clientHeight - region.scrollTop < 2;
      setShowJump(region.scrollHeight - region.clientHeight - region.scrollTop > 80);
      return;
    }
    if (compact) queueFollow();
  }, [turns, busy]);
  useEffect(() => {
    const content = conversationContent.current;
    if (!content) return;
    const observer = new ResizeObserver(() => {
      if (followLatest.current) queueFollow();
      else {
        const element = viewport.current;
        if (element) setShowJump(element.scrollHeight - element.scrollTop - element.clientHeight > 80);
      }
    });
    observer.observe(content);
    if (viewport.current) observer.observe(viewport.current);
    return () => {
      observer.disconnect();
      if (followFrame.current !== null) cancelAnimationFrame(followFrame.current);
      followFrame.current = null;
      programmaticScroll.current = false;
    };
  }, [compact, reducedMotion, platform.destination]);
  useLayoutEffect(() => {
    const element = inputRef.current;
    if (element) {
      element.style.height = '0px';
      const height = Math.max(compact ? 27 : 49, Math.min(element.scrollHeight, 160));
      element.style.height = `${height}px`;
      setComposerTextHeight(height);
    }
  }, [input, compact, phone, platform.destination]);

  function settleChrome() {
    if (compact && followLatest.current) queueFollow();
  }

  function queueFollow() {
    if (!followLatest.current || followFrame.current !== null) return;
    const tick = () => {
      const element = viewport.current;
      if (!element || !followLatest.current) {
        followFrame.current = null;
        programmaticScroll.current = false;
        return;
      }
      const target = Math.max(0, element.scrollHeight - element.clientHeight);
      const distance = target - element.scrollTop;
      programmaticScroll.current = true;
      element.scrollTop = reducedMotion || Math.abs(distance) < 2 ? target : element.scrollTop + Math.sign(distance) * Math.max(1, Math.abs(distance) * 0.22);
      if (Math.abs(target - element.scrollTop) > 1) followFrame.current = requestAnimationFrame(tick);
      else {
        // Let the final programmatic scroll event run before re-enabling user-scroll detection.
        followFrame.current = requestAnimationFrame(() => {
          followFrame.current = null;
          programmaticScroll.current = false;
          if (followLatest.current) {
            setShowJump(false);
            const current = viewport.current;
            if (current && current.scrollHeight - current.clientHeight - current.scrollTop > 1) queueFollow();
          }
        });
      }
    };
    followFrame.current = requestAnimationFrame(tick);
  }

  function pauseFollowing() {
    followLatest.current = false;
    programmaticScroll.current = false;
    if (followFrame.current !== null) cancelAnimationFrame(followFrame.current);
    followFrame.current = null;
    const element = viewport.current;
    if (element) setShowJump(platform.destination==='conversation' && turns.length>0 && element.scrollHeight - element.scrollTop - element.clientHeight > 4);
  }

  function reset(next: Jurisdiction = session.user.user_metadata.preferences?.jurisdiction === 'International' ? 'International' : 'India', keepWorkspace = false) {
    setLegalAsOf('');
    platform.setDestination('home');
    if(!keepWorkspace)platform.setDetail(null);
    history.setQuery('');
    cancelSuggestions(); speech.stop(); recorder.cancel(); draftKind.current = 'text'; setMediaNote(''); setSuggestionNote('');
    setAnswerLanguage(savedLanguage(session.user.user_metadata.preferences?.answer_language));
    chatLoadVersion.current++;
    selectChat(null); setResumePending(false); setHistoryNotice('');
    pauseFollowing();
    setJurisdiction(next); setTurns([]); setFacts(emptyFacts); setPendingQuestion(null); setQuestionsOpen(false); setInput(''); setSourceOpen(false); setMobileMenuOpen(false);
    followLatest.current = true; setShowJump(false); viewport.current?.scrollTo({ top: 0 });
    inputRef.current?.focus({ preventScroll: true });
  }

  function scrollLatest() {
    followLatest.current = true; setShowJump(false);
    queueFollow();
  }

  function handleScroll() {
    if(platform.destination!=='conversation'||!turns.length){setShowJump(false);return;}
    const element = viewport.current;
    if (!element) return;
    const nearBottom = element.scrollHeight - element.scrollTop - element.clientHeight < 80;
    const movingDown = element.scrollTop > previousScrollTop.current;
    previousScrollTop.current = element.scrollTop;
    if (!programmaticScroll.current) {
      if (!nearBottom) followLatest.current = false;
      else if (movingDown) followLatest.current = true;
    }
    setShowJump(!followLatest.current && !nearBottom);
  }

  async function ask(question: string, selectedFacts = facts, selectedJurisdiction = jurisdiction, existingTurnId?: string, selectedLanguage = answerLanguage, context: InputContext = {input_type:draftKind.current}) {
    const trimmed = question.trim();
    if (busy || mediaBusy || suggesting || (resumePending && activeChatRef.current) || trimmed.length < 1) return;
    context = { ...context, legal_as_of: context.legal_as_of === undefined ? legalAsOf || null : context.legal_as_of };
    speech.stop(); setMediaNote(''); draftKind.current = 'text';
    platform.setDestination('conversation');
    const selectedWorkspace=platform.detail?.id;
    const id = existingTurnId ?? crypto.randomUUID();
    const conversationId = activeChatRef.current ?? crypto.randomUUID();
    if (!activeChatRef.current) {
      drafts.current.delete('home');
      selectChat(conversationId);
      firstMessages.current.set(conversationId, { conversation_id: conversationId, id, question: trimmed, jurisdiction: selectedJurisdiction, facts: selectedFacts, language: selectedLanguage, ...context });
      history.upsert({ id: conversationId, title: trimmed.replace(/\s+/g, ' ').slice(0, 80), title_status: 'pending', updated_at: new Date().toISOString(), local: true });
    }
    followLatest.current = true; setShowJump(false);
    setTurns(previous => existingTurnId === undefined
      ? [...previous, { id, question: trimmed, facts: selectedFacts, jurisdiction: selectedJurisdiction, language: selectedLanguage, ...context }]
      : previous.map(turn => turn.id === id ? { id, question: trimmed, facts: selectedFacts, jurisdiction: selectedJurisdiction, language: selectedLanguage, ...context } : turn));
    setInput(''); setResearchComplete(false); setBusy(true); setPendingQuestion(null); setQuestionsOpen(false);
    const started = performance.now();
    const controller = new AbortController(); const timer = setTimeout(() => controller.abort(), 120000);
    requestController.current = controller;
    try {
      if (!createdChats.current.has(conversationId)) {
        const chat = await history.api<SavedChat>('/api/conversations', { method: 'POST', body: JSON.stringify(firstMessages.current.get(conversationId)), signal: controller.signal });
        createdChats.current.add(conversationId); firstMessages.current.delete(conversationId); history.upsert(chat);

      }
      if(selectedWorkspace)await platform.attach(selectedWorkspace,conversationId);
      const answer = await history.answer<Answer>(`/api/conversations/${conversationId}/turns`, { method: 'POST', body: JSON.stringify({ id, question: trimmed, jurisdiction: selectedJurisdiction, facts: selectedFacts, language: selectedLanguage, ...context }), signal: controller.signal },progress=>setTurns(previous=>previous.map(turn=>turn.id===id?{...turn,progress,trace:turn.trace?.at(-1)===progress?turn.trace:[...(turn.trace??[]),progress]}:turn)));
      setHistoryNotice(''); void history.refresh();
      if(selectedWorkspace)void platform.run(()=>platform.reloadDetail());
      console.info('[IPShakti retrieval]', { request_id: answer.request_id, ...answer.retrieval });
      console.info('[IPShakti model routing]', { request_id: answer.request_id, ...answer.routing, language: answer.language, language_status: answer.language_status });
      setTurns(previous => previous.map(turn => {
        if (turn.id === id) return { ...turn, answer, seconds: (performance.now() - started) / 1000 };
        const priorContext = turn.answer?.context;
        if (answer.context?.product_id && priorContext?.product_id === answer.context.product_id &&
            (JSON.stringify(priorContext.facts) !== JSON.stringify(answer.context.facts) ||
              Object.entries(priorContext.user_statements ?? {}).some(([field, entry]) =>
                answer.context?.user_statements?.[field]?.quote !== entry.quote))) {
          return { ...turn, context_notice: 'Product facts changed later in this chat. This answer reflects the earlier facts; ask again before relying on it.' };
        }
        return turn;
      }));
      if (answer.facts_used) setFacts(answer.facts_used);
      if (hasPendingQuestion(answer)) { setPendingQuestion(trimmed); setQuestionsOpen(true); }
      if (context.input_type === 'voice' && voiceRef.current.auto_speak && answer.language === 'en' && health?.features?.tts!==false) speech.speak(answer,id);
    } catch (error) {
      if (!createdChats.current.has(conversationId)) setHistoryNotice('This chat hasn’t been saved. Retry the message to save it.');
      const message = error instanceof Error && error.name === 'AbortError' ? 'This request timed out. Please retry.' : error instanceof Error ? error.message : 'Could not reach the service.';
      setTurns(previous => previous.map(turn => turn.id === id ? { ...turn, error: message } : turn));
    } finally { clearTimeout(timer); requestController.current = null; setBusy(false); }
  }

  const [showPdf, setShowPdf] = useState(false);
  const readerBody = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const body = readerBody.current;
    if (!sourceOpen || !body) return;
    body.scrollTop = 0;
    const mark = body.querySelector('mark');
    if (mark && mark.getBoundingClientRect().top > body.getBoundingClientRect().bottom - 70)
      body.scrollTop = mark.getBoundingClientRect().top - body.getBoundingClientRect().top - 70;
  }, [drawer, sourceOpen, showPdf, sourceQuotes, wide]);

  function closeReader() {
    setSourceOpen(false);
    sourceFocus.current?.focus({preventScroll:true});
  }
  useEffect(() => {
    if (!wide || !sourceOpen) return;
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !event.defaultPrevented && !document.querySelector('[role="dialog"][data-state="open"]')) closeReader();
    }
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, [wide, sourceOpen]);

  function openSource(source: Evidence, notes: string[] = [], quotes: string[] = [], pdf = false) {
    setShowPdf(pdf);
    sourceFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setDrawer(source);
    setSourceNotes(notes);
    setSourceQuotes([...new Set(quotes.filter(span => span && source.text.includes(span)))]);
    setSourceOpen(true);
  }

  function expandSidebar() {
    sidebar.expand();
    requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('.desktop-sidebar-toggle')?.focus({preventScroll:true}));
  }
  function collapseSidebar() {
    sidebar.collapse();
    requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('.sidebar-rail [aria-label="Expand sidebar"]')?.focus({preventScroll:true}));
  }
  function openChatSearch() { setSpotlightOpen(true); }
  function closeChatSearch() {
    setChatSearchOpen(false); history.setQuery('');
    requestAnimationFrame(() => chatSearchButton.current?.focus({preventScroll:true}));
  }
  const evidenceAnswer = pendingTurn?.id === revealedTurn && pendingTurn.answer?.evidence.length ? pendingTurn.answer : null;
  const showEvidenceRail = compact && evidenceOpen && (!pendingTurn?.answer || pendingTurn.answer.evidence.length > 0);
  const activeTitle = history.chats.find(chat => chat.id === activeChat)?.title || turns[0]?.question || 'Research workspace';
  function navigate(destination:Destination){
    setMobileMenuOpen(false);setSpotlightOpen(false);setSourceOpen(false);
    if(destination==='home'){
      const draft = drafts.current.get('home');
      reset(draft?.scope);
      if(draft) { setInput(draft.text); setAnswerLanguage(draft.language); }
      return;
    }
    platform.setDestination(destination);
  }
  function startWorkspaceQuestion(){
    const selected=platform.detail;
    reset(jurisdiction,true);
    if(selected?.profile?.facts)setFacts(selected.profile.facts);
    setMobileMenuOpen(false);
    requestAnimationFrame(()=>inputRef.current?.focus());
  }
  function insertProfileBrief(){
    const profile=platform.detail?.profile;if(!profile)return;
    const brief=[profile.name&&`Product: ${profile.name}`,profile.description,profile.ingredients&&`Ingredients/materials: ${profile.ingredients}`].filter(Boolean).join('\n');
    setInput((brief+'\n\n'+input).slice(0,3000));setMediaNote('Product brief added. Review or edit it before sending.');inputRef.current?.focus();
  }
  const viewChanges={deletedChats:deletedChatViews,clearedChats:clearedChatViews,deletedWorkspaces:platform.deletedWorkspaceViews};
  const navigation = <PlatformNavigation chats={history.chats} onOpenChat={id=>openChat(id)} sessions={<ResearchSessions changes={viewChanges} platform={platform} chats={history.chats} activeChat={activeChat} onChat={(id,workspace)=>void openChat(id,workspace)}/>} platform={platform} onNavigate={navigate} onSettings={()=>{setSettingsOpen(true);setMobileMenuOpen(false);}} onSearch={()=>setSpotlightOpen(true)} onCollapse={collapseSidebar} account={<AccountMenu user={session.user} onSettings={()=>setSettingsOpen(true)} onSignOut={signOut}/>} admin={(knowledgeAccess.admin||knowledgeAccess.legal_reviewer)?<button onClick={()=>{setMobileMenuOpen(false);setKnowledgeOpen(true);}}><ShieldCheck size={18}/>Source review</button>:undefined}/>;

  const researchTab: ResearchTab = platform.destination==='conversation'&&activeChat
    ? {key:`chat/${activeChat}`,title:activeTitle,destination:'conversation',chatId:activeChat,workspaceId:platform.detail?.id}
    : platform.destination==='workspace'&&platform.detail
    ? {key:`workspace/${platform.detail.id}`,title:platform.detail.title,destination:'workspace',workspaceId:platform.detail.id}
    : platform.destination==='conversation'||platform.destination==='workspace'
    ? {key:'home',title:'Home',destination:'home'}
    : {key:platform.destination,title:destinations.find(item=>item.id===platform.destination)?.label||'Research',destination:platform.destination};
  function openResearchTab(tab:ResearchTab) {
    if(busy || tab.key === researchTab.key)return;
    if(tab.chatId)void openChat(tab.chatId,undefined,tab.workspaceId);
    else if(tab.workspaceId)void platform.openWorkspace(tab.workspaceId);
    else navigate(tab.destination);
  }

  function prepareResearch(){
    if(preparedResearch.current||busy||!input.trim())return;
    preparedResearch.current={question:input,facts:{...facts},jurisdiction,language:answerLanguage};setStartingResearch(true);
  }
  function finishResearchAnimation(){
    const prepared=preparedResearch.current;preparedResearch.current=null;setStartingResearch(false);
    if(prepared)void ask(prepared.question,prepared.facts,prepared.jurisdiction,undefined,prepared.language);
  }
  function submitComposer(){
    if(startingResearch)return;
    if(!compact)inputRef.current?.form?.querySelector<HTMLButtonElement>('.native-start-research')?.click();
    else void ask(input);
  }
  const researchControls = (<div className="topbar-actions">{legalAsOf && <Badge variant="outline">As of {legalAsOf}</Badge>}<div className="answer-language-control"><label id="answer-language-label">Answer language</label><Select value={answerLanguage} disabled={busy||startingResearch} onValueChange={value => setAnswerLanguage(value as AnswerLanguage)}><SelectTrigger className="answer-language-select" aria-label="Answer language"><Languages className="research-control-icon" size={15}/><SelectValue>{answerLanguage === 'auto' ? 'Auto' : languageOptions.find(option => option.value === answerLanguage)?.label}</SelectValue></SelectTrigger><SelectContent>{languageOptions.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}</SelectContent></Select></div><div className="jurisdiction-control"><Globe2 size={16}/><label id="jurisdiction-label">Jurisdiction</label><Select value={jurisdiction} disabled={busy||startingResearch} onValueChange={value => reset(value as Jurisdiction)}><SelectTrigger aria-label="Jurisdiction" className="jurisdiction-select"><Globe2 className="research-control-icon" size={15}/><SelectValue/></SelectTrigger><SelectContent position="popper"><SelectItem value="India">India</SelectItem><SelectItem value="International">International</SelectItem></SelectContent></Select></div><IconButton label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`} onClick={event => void toggleTheme(event)}>{phone && <span>Switch to {theme === 'light' ? 'dark' : 'light'} theme</span>}{theme === 'light' ? <Moon size={19}/> : <Sun size={19}/>}</IconButton></div>);

  const homeComposer=platform.destination==='home';
  const composerTools=(<><IconButton label="Review a product label" disabled={busy || mediaBusy || resumePending} onClick={() => { if(health?.features?.label_review===false){setMediaNote('Packaging review is disabled on this deployment. You can still ask a text question.');return;}recorder.cancel(); speech.stop(); setQuestionsOpen(false); setLabelOpen(true); }}><ImagePlus size={19}/></IconButton><IconButton label={recorder.state === 'recording' ? 'Stop recording' : mediaBusy ? 'Cancel voice input' : recorder.supported ? 'Record a voice question' : 'Voice recording is unavailable in this browser'} disabled={busy || resumePending} onClick={() => { setMediaNote(''); if (recorder.state === 'recording') recorder.stop(); else if (mediaBusy) recorder.cancel(); else if (!recorder.supported) setMediaNote('Recording is unavailable in this browser. Use a recent browser over HTTPS, or type your question.'); else if(health?.features?.voice_input===false)setMediaNote('Voice input is disabled on this deployment. Text chat is available.');else void recorder.start(voice.input_language); }}>{recorder.state === 'recording' ? <Square size={17}/> : mediaBusy ? <LoaderCircle size={18} className="spin"/> : <Mic size={19}/>}</IconButton></>);

  const composerArea = (
      <footer className="composer-area">
        {platform.detail&&<div className="native-composer-context"><button onClick={()=>void platform.openWorkspace(platform.detail!.id)}><BookOpen size={13}/>{platform.detail.title}</button><button onClick={insertProfileBrief} disabled={busy||mediaBusy}>Use product brief</button></div>}
        {compact && evidenceAnswer && <Button variant="outline" className="mobile-source-bar" onClick={() => setMobileEvidenceOpen(true)}><BookOpen size={17}/><span>{evidenceAnswer.evidence.length} sources · Read documents</span><ArrowUp size={15}/></Button>}
        {historyNotice && <p className="history-notice" role="alert">{historyNotice}</p>}
        {resumePending && <p className="history-notice" role="status">Finishing the saved response…</p>}
        {speech.activeId && <div className="voice-status" role="status"><Volume2 size={17}/><span>{speech.status || 'Preparing speech…'}</span><Button variant="outline" size="sm" onClick={()=>void speech.togglePause()}>{speech.paused?<Play size={13}/>:<Pause size={13}/>} {speech.paused?'Resume':'Pause'}</Button><Button variant="outline" size="sm" onClick={speech.stop}><Square size={13}/>Stop</Button></div>}
        {recorder.state !== 'idle' && <div className="voice-status" role="group" aria-label="Voice input"><span className="recording-dot" aria-hidden="true"/><span role="status">{recorder.state === 'recording' ? 'Recording your question…' : recorder.state === 'starting' ? 'Waiting for microphone permission…' : 'Transcribing…'}</span>{recorder.state === 'recording'&&<small aria-hidden="true">{recorder.seconds}s / 60s</small>}{recorder.state === 'recording' && <meter className="microphone-meter" min={0} max={1} value={recorder.level} aria-label="Microphone input level"/>}{recorder.state === 'recording' && <Button variant="outline" size="sm" onClick={recorder.stop}><Square size={13}/>Stop</Button>}<Button variant="ghost" size="sm" onClick={recorder.cancel}>Cancel</Button></div>}
        {recorder.state === 'recording' && <p className="media-notice">Audio goes to Groq for transcription. Only text you send is saved to your chat.</p>}
        {(recorder.error || speech.error || mediaNote) && <div className="media-notice" role={recorder.error || speech.error ? 'alert' : 'status'}><span>{recorder.error || speech.error || mediaNote}</span><button aria-label="Dismiss voice message" onClick={() => { recorder.clearError(); speech.clearError(); setMediaNote(''); }}><X size={14}/></button></div>}
        <AnimatePresence initial={false}>{questionsOpen && !busy && pendingTurn?.answer && hasPendingQuestion(pendingTurn.answer) && pendingQuestion === pendingTurn.question && <ClarificationPanel key={pendingTurn.id} draft={questionDrafts.current[pendingTurn.id]} onDraft={draft => { questionDrafts.current[pendingTurn.id]=draft; }} questions={pendingTurn.answer.clarification_questions} onAnswers={answers => { const summary=clarificationSummary(pendingTurn.answer!.clarification_questions!,answers); delete questionDrafts.current[pendingTurn.id]; setQuestionsOpen(false); void ask(summary,facts,jurisdiction,undefined,answerLanguage,{input_type:"text",clarification_reply:{turn_id:pendingTurn.id,answers}}); }} fields={pendingTurn.answer.retrieval?.policy === 'issues_v1' ? pendingTurn.answer.classification.missing_fields : undefined} language={pendingTurn.answer.language} facts={facts} onChange={setFacts} onSuggest={() => void suggestFacts()} suggesting={suggesting} suggestionNote={suggestionNote} busy={busy} onDismiss={() => { setQuestionsOpen(false); inputRef.current?.focus({ preventScroll: true }); }} onSubmit={() => { setQuestionsOpen(false); void ask(pendingTurn.question, facts, jurisdiction, pendingTurn.id, answerLanguage, {input_type:pendingTurn.input_type,label:pendingTurn.label}); }}/>}</AnimatePresence>
        <AnimatePresence>{platform.destination==='conversation' && turns.length>0 && showJump && <motion.div className="jump-wrapper" initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}><Button variant="outline" className="jump-button" onClick={scrollLatest}><ArrowDown size={16}/>Latest message</Button></motion.div>}</AnimatePresence>
        <motion.form className={`composer ${homeComposer?'home-composer':''}`} onFocusCapture={()=>setComposerFocused(true)} onBlurCapture={event=>{if(!event.currentTarget.contains(event.relatedTarget as Node))setComposerFocused(false);}} initial={false} animate={{ height: compact ? Math.max(composerTextHeight, 38) + 58 : composerTextHeight + 79, paddingTop: compact ? 10 : 17, paddingBottom: compact ? 8 : 12 }} transition={chromeTransition} onAnimationComplete={settleChrome} onSubmit={event => { event.preventDefault(); submitComposer(); }}><label className="sr-only" htmlFor="question">Ask an intellectual property question</label><Textarea ref={inputRef} id="question" maxLength={3000} rows={1} placeholder={compact ? "Ask a follow-up…" : "Describe your product or ask a question…"} value={input} disabled={busy || resumePending || mediaBusy || startingResearch} onChange={event => { setInput(event.target.value); if (!event.target.value.trim()) draftKind.current='text'; }} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); inputRef.current?.form?.requestSubmit(); } }}/><div className="composer-bottom">{!homeComposer&&<span className="privacy-hint"><LockKeyhole size={14}/>Keep confidential formulas private</span>}<div className="composer-actions">{homeComposer?<span className="home-composer-tools">{composerTools}</span>:composerTools}{!homeComposer&&<IconButton label={`Automatic spoken voice replies: ${voice.auto_speak ? 'on' : 'off'}`} onClick={() => { if(health?.features?.tts===false){setMediaNote('English voice playback is disabled on this deployment.');return;}if (voice.auto_speak) speech.stop(); setVoice({...voice,auto_speak:!voice.auto_speak}); }}><Volume2 size={18} className={voice.auto_speak ? 'voice-auto-on' : ''}/></IconButton>}{!homeComposer&&<span className="keyboard-hint">Shift + Enter for a new line</span>}{!compact?<GlassActionButton material="tinted" size="md" className="native-start-research" resetKey={input} onAction={prepareResearch} sweep={{from:'center',colors:['#123d85','#1671e8','#65a4fa','#c7ddff'],change:finishResearchAnimation}} successLabel="Starting research" disabled={busy||resumePending||mediaBusy||suggesting||!input.trim()} pendingLabel="Researching…">Start Research</GlassActionButton>:<Button type="submit" size="icon" className="send-button" aria-label="Send question" disabled={busy || resumePending || mediaBusy || suggesting || input.trim().length < 1}>{busy ? <LoaderCircle size={19} className="spin"/> : <ArrowUp size={21}/>}</Button>}</div></div></motion.form>
        <div className={homeComposer?'home-composer-notes':undefined}>{homeComposer&&<p className="privacy-hint"><LockKeyhole size={12}/>Keep confidential formulas private</p>}<p className="disclaimer">{homeComposer ? 'Information, not legal advice.' : 'Information, not legal advice. Answers depend on the available sources; independent legal review may still be needed.'}</p></div>
      </footer>
  );

  const reader = drawer && <>
    <header className="reader-header">
      <div><BookOpen size={16}/> Supporting evidence
        <button type="button" aria-label="Close evidence" onClick={closeReader}><X size={18}/></button>
      </div>
      <h2>{drawer.title}</h2>
      <p>{drawer.jurisdiction} &middot; {drawer.locator}</p>
    </header>
    <div className="reader-actions">
      <button type="button" aria-pressed={!showPdf} onClick={()=>setShowPdf(false)}>Passage</button>
      {/\.pdf(?:[?#]|$)/i.test(drawer.url) &&
        <button type="button" aria-pressed={showPdf} onClick={()=>setShowPdf(true)}>PDF</button>}
      <a href={drawer.url} target="_blank" rel="noopener noreferrer">Official source <ExternalLink size={14}/></a>
    </div>
    <div ref={readerBody} className="reader-body" tabIndex={0}>
      {showPdf ? <SourcePdf key={JSON.stringify([drawer.id, drawer.url, drawer.version, drawer.checked_on])} source={drawer} quotes={sourceQuotes}/> :
        <>
          <blockquote><SourcePassage text={drawer.text} quotes={sourceQuotes}/></blockquote>
          {sourceNotes.length > 0 && <div className="source-answer-notes"><h3>About this answer</h3><ul>{sourceNotes.map((note, index) => <li key={index}>{note}</li>)}</ul></div>}
          <details key={drawer.id}><summary>Source details</summary>
            <dl className="source-meta"><div><dt>Version</dt><dd>{drawer.version}</dd></div><div><dt>Source checked</dt><dd>{drawer.checked_on}</dd></div>{drawer.provenance?.snapshot_id && <><div><dt>Effective-date review</dt><dd>{drawer.provenance.dates_verified ? `${drawer.provenance.effective_from} to ${drawer.provenance.effective_until || 'open-ended in this reviewed record'}` : 'Unreviewed dates · dated snapshot only'}</dd></div><div><dt>Archived snapshot</dt><dd>{drawer.provenance.snapshot_id.slice(0, 16)}…</dd></div></>}</dl>
            <p className="source-id">Evidence ID: {drawer.id}</p>
          </details>
          <div className="notice"><ShieldCheck size={18}/><p>Citation checks establish provenance. Interpretation and complete current-law coverage still require independent review.</p></div>
        </>}
    </div>
  </>;

  return <IntelligenceSymbolProvider><div className={`app-shell native-app ${sourceOpen&&wide ? 'native-inspector-open' : ''} ${sidebarOpen ? '' : 'sidebar-collapsed'} ${compact ? 'chat-started' : ''}`}>
    <aside ref={sidebar.element} id="research-sidebar" className="sidebar" aria-label="Workspace navigation" style={sidebar.style} data-dragging={sidebar.dragging} data-snapping={sidebar.snapping}>
      <motion.div className="sidebar-inner" aria-hidden={!sidebarOpen} inert={!sidebarOpen} initial={false} animate={{ opacity: sidebarOpen ? 1 : 0, x: sidebarOpen ? 0 : -12 }} transition={sidebar.dragging?{duration:0}:chromeTransition}>{navigation}</motion.div>
      <motion.div className="sidebar-rail" aria-hidden={sidebarOpen} inert={sidebarOpen} initial={false} animate={{opacity:sidebarOpen?0:1}} transition={sidebar.dragging?{duration:0}:chromeTransition}>
        <IconButton className="rail-brand" label="Expand sidebar" onClick={expandSidebar}><BrandMark/><PanelLeftOpen size={21}/></IconButton>
        <IconButton label="New research" onClick={() => platform.setCreateOpen(true)}><Plus size={20}/></IconButton>
        <IconButton label="Search" onClick={() => setSpotlightOpen(true)}><Search size={20}/></IconButton>
        <NavigationLinks compact current={platform.destination} onNavigate={navigate} onSettings={()=>setSettingsOpen(true)} admin={(knowledgeAccess.admin||knowledgeAccess.legal_reviewer)?<IconButton label="Source review" onClick={()=>setKnowledgeOpen(true)}><ShieldCheck size={19}/></IconButton>:undefined}/>
        <div className="rail-account"><AccountMenu compact user={session.user} onSettings={() => setSettingsOpen(true)} onSignOut={signOut}/></div>
      </motion.div>
      <span id="sidebar-resize-help" className="sr-only">Drag to resize. Use Left and Right arrows to resize, Shift for larger steps, Home for minimum width, End for maximum width, and Enter to collapse or expand.</span>
      <div className="sidebar-resize-handle" {...sidebar.handle}/>
    </aside>
    <main className={`main-panel ${platform.destination==='conversation'?'conversation-view':''}`}>
      <div className="desk-toolbar">
        {phone && <button className="phone-action" aria-label="Open navigation" onClick={() => setMobileMenuOpen(true)}><Menu size={21}/></button>}
        <ResearchTabs changes={viewChanges} current={researchTab} onOpen={openResearchTab} busy={busy}
          phoneSummary={phone ? [jurisdiction, languageOptions.find(option => option.value === answerLanguage)?.label || 'Auto', legalAsOf].filter(Boolean).join(' \u00b7 ') : undefined}/>
        {phone ? <>
          <Sheet>
            <SheetTrigger className="phone-action" aria-label="Research settings"><SlidersHorizontal size={20}/></SheetTrigger>
            <SheetContent side="bottom" className="phone-sheet">
              <SheetHeader><SheetTitle>Research settings</SheetTitle>
                <SheetDescription>Changing jurisdiction starts a new conversation.</SheetDescription>
              </SheetHeader>
              {researchControls}
            </SheetContent>
          </Sheet>
          <AccountMenu compact user={session.user} onSettings={() => setSettingsOpen(true)} onSignOut={signOut}/>
        </> : researchControls}
      </div>
      <div className="desk-surface">
      {!phone && <motion.header className="chat-header" initial={false} animate={{ height: 'var(--native-header-height)' }} transition={chromeTransition} onAnimationComplete={settleChrome}>
      <div className="topbar">
        <div className="topbar-title">{platform.destination==='conversation'&&<IntelligenceSymbol small activityKey={input} state={busy||resumePending?'researching':pendingTurn?.error||['service_unavailable','service_failure','unavailable','error'].includes(pendingTurn?.answer?.status??'')?'unavailable':researchComplete?'complete':composerFocused?'focused':'idle'}/>}<IconButton label="Open navigation" className="mobile-menu-button" onClick={() => setMobileMenuOpen(true)}><Menu size={20}/></IconButton><div><h1 title={compact ? activeTitle : undefined}><span className="workspace-mobile-brand"><BrandMark/></span><span className="workspace-title-text">{platform.destination==='conversation'?activeTitle:platform.destination==='workspace'?platform.detail?.title:destinations.find(item=>item.id===platform.destination)?.label||'IPShakti'}</span></h1></div></div><div className="workspace-mobile-account"><AccountMenu compact user={session.user} onSettings={() => setSettingsOpen(true)} onSignOut={signOut}/></div>

      </div>

      </motion.header>}
      {(platform.error||platform.notice)&&<div className="native-platform-notice" role={platform.error?'alert':'status'}><span>{platform.error||platform.notice}</span>{platform.error?<button onClick={()=>void platform.refresh()}>Retry</button>:<button aria-label="Dismiss research notice" onClick={()=>platform.setNotice('')}><X size={14}/></button>}</div>}
      <div className="desk-layout"><div className="desk-thread">
      <div ref={viewport} className="conversation-scroll" data-testid="conversation-scroll" role="region" aria-label="Conversation" onScroll={handleScroll} onWheel={event => { if (event.deltaY < 0) pauseFollowing(); }} onTouchMove={pauseFollowing} onPointerDown={event => { if (event.target === event.currentTarget) pauseFollowing(); }} onKeyDown={event => { if (["ArrowUp", "PageUp", "Home"].includes(event.key) || (event.key === " " && event.shiftKey)) pauseFollowing(); }} tabIndex={0}>
        {platform.destination==='home' ? <NativeHome platform={platform} composer={composerArea} activityKey={input} state={busy?'researching':composerFocused?'focused':researchComplete?'complete':'idle'} onAsk={(question,next)=>{reset(next);void ask(question,emptyFacts,next);}}/> : platform.destination==='research' ? <MyResearch platform={platform} chats={history.chats} onOpenChat={id=>void openChat(id)} chatTools={chat=><ChatTools chat={chat} disabled={busy} onUpdate={change=>history.update(chat.id,change)} onDelete={element=>{deleteFocus.current=element;setPendingDelete(chat);}}/>}/> : platform.destination==='workspace' ? <WorkspaceView platform={platform} onStart={startWorkspaceQuestion} onOpenChat={id=>void openChat(id)} onSource={openSource}/> : platform.destination==='library' ? <SourceLibrary platform={platform} onSource={openSource}/> : platform.destination==='findings' ? <section className="native-page"><PageHeading title="Saved Findings" description="The excerpts you saved, with their original sources and limitations."/><FindingsList platform={platform} findings={platform.findings} onSource={openSource}/></section> : platform.destination==='reports' ? <ReportsView platform={platform}/> : <div ref={conversationContent} className="turn-list"><ResearchContext facts={facts}/>{turns.map((turn, index) => <ChatAnswer key={turn.id} turn={turn} onSaveFinding={index=>void platform.saveFinding(turn.id,index)} savedIndices={platform.findings.filter(item=>item.turn_id===turn.id).map(item=>item.claim_index)} onRevealComplete={index === turns.length - 1 ? onRevealComplete : undefined} onQuestions={() => setQuestionsOpen(true)} onSource={openSource} onRetry={() => void ask(turn.question, turn.facts ?? facts, turn.jurisdiction ?? jurisdiction, turn.id, turn.language ?? answerLanguage, {clarification_reply:turn.clarification_reply,input_type:turn.input_type,label:turn.label,legal_as_of:turn.legal_as_of ?? null})} needsFacts={pendingQuestion === turn.question && index === turns.length - 1} busy={busy || resumePending} speaking={speech.activeId === turn.id} onSpeak={index => { if(health?.features?.tts===false){setMediaNote('English voice playback is disabled on this deployment.');return;}if (speech.activeId === turn.id&&(index===undefined||index===speech.paragraph)) speech.stop(); else if (turn.answer) speech.speak(turn.answer,turn.id,index); }}/>)}</div>}
      </div>
      {platform.destination==='conversation' && composerArea}
      </div>
      {wide && sourceOpen ? <aside className="native-inspector evidence-reader" aria-label="Supporting evidence" style={{width:inspectorWidth}}>
        <div className="native-inspector-resize" role="separator" aria-label="Resize evidence inspector" aria-orientation="vertical" aria-valuenow={inspectorWidth} aria-valuemin={320} aria-valuemax={620} tabIndex={0} onKeyDown={event=>{if(event.key==='ArrowLeft'){event.preventDefault();setInspectorWidth(value=>Math.min(620,value+20));}if(event.key==='ArrowRight'){event.preventDefault();setInspectorWidth(value=>Math.max(320,value-20));}}} onPointerDown={event=>event.currentTarget.setPointerCapture(event.pointerId)} onPointerMove={event=>{if(event.currentTarget.hasPointerCapture(event.pointerId))setInspectorWidth(Math.max(320,Math.min(620,window.innerWidth-event.clientX)));}} onPointerUp={event=>event.currentTarget.releasePointerCapture(event.pointerId)}/>
        {reader}
      </aside> : platform.destination==='conversation' && <ResearchDesk turns={turns} platform={platform} onSource={openSource}/>}
      </div>
      </div>
    </main>
    <WorkspaceCreate platform={platform}/>
    <Spotlight open={spotlightOpen} onOpenChange={setSpotlightOpen} platform={platform} chats={history.chats} onNavigate={navigate} onOpenChat={id=>void openChat(id)} onSettings={()=>setSettingsOpen(true)} onQuery={history.setQuery}/>
    <DeleteChatDialog title={pendingDelete?.title ?? null} busy={deleting} error={deleteError} onCancel={() => setPendingDelete(null)} onDelete={() => { if (pendingDelete) void deleteChat(pendingDelete); }} onReturnFocus={() => { const target = deleteFocus.current; if (target?.isConnected) target.focus(); else inputRef.current?.focus({ preventScroll: true }); }}/>
    <KnowledgeReview open={knowledgeOpen} onOpenChange={setKnowledgeOpen} api={history.api} client={authClient} legalReviewer={knowledgeAccess.legal_reviewer}/><LabelReviewPanel open={labelOpen} onOpenChange={setLabelOpen} api={history.api} onReview={(label, selectedFacts) => { setJurisdiction('India'); setFacts(selectedFacts); void ask(`Review product label: ${label.product_name || 'confirmed packaging details'}`,selectedFacts,'India',undefined,answerLanguage,{input_type:'label',label}); }}/>
    <AccountSettings open={settingsOpen} onOpenChange={setSettingsOpen} theme={theme} onTheme={setTheme} textSize={chatTextSize} onTextSize={setChatTextSize} answerLanguage={answerLanguage} onAnswerLanguage={setAnswerLanguage} voice={voice} onVoice={setVoice} onClearHistory={clearHistory} chatBusy={busy}/>

    <Sheet open={mobileMenuOpen} onOpenChange={setMobileMenuOpen}><SheetContent side="left" className="mobile-sidebar" showCloseButton={false}><SheetHeader className="sr-only"><SheetTitle>Workspace navigation</SheetTitle><SheetDescription>Start a conversation or inspect coverage.</SheetDescription></SheetHeader><div className="mobile-nav-close"><SheetClose asChild><Button variant="ghost" size="icon" aria-label="Close navigation"><X size={19}/></Button></SheetClose></div>{navigation}</SheetContent></Sheet>
    <Sheet open={coverageOpen} onOpenChange={setCoverageOpen}><SheetContent className="information-sheet"><SheetHeader><span className="sheet-eyebrow"><BookOpen size={16}/>Know your sources</span><SheetTitle>Sources & coverage</SheetTitle><SheetDescription>IPShakti explains provisions from its indexed official sources. It does not cover the entire legal or regulatory landscape.</SheetDescription></SheetHeader><div className="sheet-body">{knowledgeAccess.enabled && <section className="knowledge-date"><label>Evidence reviewed as of<input type="date" value={legalAsOf} disabled={busy} onChange={event => setLegalAsOf(event.target.value)}/></label><Button variant="outline" disabled={busy} onClick={() => setLegalAsOf('')}>Use dated snapshots</Button><p>Blank uses the limited dated corpus. Choosing a date requires independently reviewed effective dates; an answer may be withheld where these are missing.</p></section>}<SourceCoverage busy={busy} onAsk={(question, next) => { setCoverageOpen(false); reset(next); void ask(question, emptyFacts, next); }}/><details className="connection-details"><summary>Connection configuration</summary><p>Configuration flags do not certify live readiness.</p><dl><div><dt>Database</dt><dd>{health?.database_configured ? 'Configured' : 'Not configured'}</dd></div><div><dt>Answer model</dt><dd>{health?.generation_configured ? 'Configured' : 'Not configured'}</dd></div><div><dt>Embedding revision</dt><dd>{health?.embedding_pinned ? 'Pinned' : 'Not pinned'}</dd></div></dl></details></div></SheetContent></Sheet>
    {!wide && <Sheet open={sourceOpen} onOpenChange={setSourceOpen}>
      <SheetContent className="native-inspector evidence-reader" showCloseButton={false}
        onCloseAutoFocus={event => { event.preventDefault(); sourceFocus.current?.focus({ preventScroll: true }); }}>
        <SheetTitle className="sr-only">Supporting evidence</SheetTitle>
        <SheetDescription className="sr-only">Review the cited passage and source details.</SheetDescription>
        {reader}
      </SheetContent>
    </Sheet>}
  </div></IntelligenceSymbolProvider>;
}

function SourcePassage({ text, quotes }: { text: string; quotes: string[] }) {
  const intervals = quotes.flatMap(quote => {
    const start = text.indexOf(quote);
    return start < 0 || text.indexOf(quote, start + 1) >= 0 ? [] : [{ start, end: start + quote.length }];
  }).sort((a, b) => a.start - b.start);
  const merged: typeof intervals = [];
  for (const interval of intervals) {
    const previous = merged.at(-1);
    if (previous && interval.start <= previous.end) previous.end = Math.max(previous.end, interval.end);
    else merged.push(interval);
  }
  let cursor = 0;
  return <>{merged.map(({ start, end }) => {
    const prefix = text.slice(cursor, start);
    cursor = end;
    return <span key={start}>{prefix}<mark>{text.slice(start, end)}</mark></span>;
  })}{text.slice(cursor)}</>;
}
