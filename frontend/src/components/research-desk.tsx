import { useEffect, useRef, useState } from 'react';
import { BookOpen, ChevronDown, ChevronRight, CircleHelp, FileText, Folder, Home, MessageSquare, X } from 'lucide-react';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet';
import type { Destination, ResearchPlatform, WorkspaceDetail } from '@/lib/research-platform';
import type { SavedChat } from '@/lib/chat-history';
import type { Evidence, Turn } from '@/types';

export type ResearchTab = { key: string; title: string; destination: Destination; chatId?: string; workspaceId?: string };
export type ResearchViewChanges = { deletedChats: string[]; clearedChats: number; deletedWorkspaces: string[] };

/** Open views belong to this browser session. Closing a view never deletes research. */
export function ResearchTabs({current, onOpen, busy, changes, phoneSummary}: {phoneSummary?: string; current: ResearchTab; onOpen: (tab: ResearchTab) => void; busy: boolean; changes: ResearchViewChanges}) {
  const [tabs, setTabs] = useState<ResearchTab[]>([{key:'home',title:'Home',destination:'home'}]);
  const [switching, setSwitching] = useState(false);
  useEffect(() => { if (!phoneSummary) setSwitching(false); }, [phoneSummary]);
  const selected = useRef<HTMLButtonElement>(null);
  const restoreFocus = useRef(false);
  useEffect(() => {
    setTabs(previous => previous.some(tab => tab.key === current.key)
      ? previous.map(tab => tab.key === current.key ? current : tab)
      : [...previous, current]);
  }, [current.key, current.title, current.workspaceId]);
  useEffect(() => {
    setTabs(previous=>previous.filter(tab=>!changes.deletedChats.includes(tab.chatId??'')&&(!!tab.chatId||!changes.deletedWorkspaces.includes(tab.workspaceId??'')))
      .map(tab=>tab.chatId&&changes.deletedWorkspaces.includes(tab.workspaceId??'')?{...tab,workspaceId:undefined}:tab));
  }, [changes.deletedChats,changes.deletedWorkspaces]);
  useEffect(() => { if(changes.clearedChats)setTabs(previous=>previous.filter(tab=>!tab.chatId)); }, [changes.clearedChats]);
  useEffect(() => {
    selected.current?.scrollIntoView({block:'nearest',inline:'nearest'});
    if(restoreFocus.current&&selected.current){selected.current.focus({preventScroll:true});restoreFocus.current=false;}
  }, [current.key,tabs.length]);
  function close(tab: ResearchTab) {
    const index = tabs.findIndex(item => item.key === tab.key);
    restoreFocus.current=true;
    setTabs(previous => previous.filter(item => item.key !== tab.key));
    if (tab.key === current.key) onOpen(tabs[Math.max(0,index - 1)]);
  }
  const views = <nav className="desk-tabs" aria-label="Open research views">{tabs.map(tab => <div className="desk-tab" key={tab.key} data-active={tab.key === current.key}>
    <button ref={tab.key===current.key?selected:undefined} aria-current={tab.key===current.key?'page':undefined} disabled={busy} onClick={() => { setSwitching(false); onOpen(tab); }} title={tab.title}>
      {tab.destination==='home'?<Home size={13}/>:tab.chatId?<MessageSquare size={13}/>:<Folder size={13}/>}<span>{tab.title}</span>
    </button>{tab.key!=='home'&&<button className="desk-tab-close" aria-label={`Close view: ${tab.title}`} disabled={busy} onClick={()=>close(tab)}><X size={12}/></button>}
  </div>)}</nav>;
  if (!phoneSummary) return views;
  return <Sheet open={switching} onOpenChange={setSwitching}>
    <SheetTrigger className="phone-switcher" aria-label={`Switch views: ${current.title}, ${phoneSummary}`}>
      <span><strong>{current.title}</strong><ChevronDown size={15}/></span>
      <small>{phoneSummary}</small>
    </SheetTrigger>
    <SheetContent side="bottom" className="phone-sheet">
      <SheetHeader><SheetTitle>Open views</SheetTitle>
        <SheetDescription>Closing a view keeps your saved research.</SheetDescription>
      </SheetHeader>
      {views}
    </SheetContent>
  </Sheet>;
}

/** Expand workspace conversations on demand, using the existing owner-scoped API. */
export function ResearchSessions({platform,chats,activeChat,onChat,changes}: {platform:ResearchPlatform;chats:SavedChat[];activeChat:string|null;onChat:(id:string,workspace?:WorkspaceDetail)=>void;changes:ResearchViewChanges}) {
  const [expanded,setExpanded]=useState<string|null>(null);
  const [loaded,setLoaded]=useState<WorkspaceDetail|null>(null);
  const [error,setError]=useState('');
  const request=useRef(0);
  useEffect(()=>()=>{request.current++;},[]);
  useEffect(()=>{if(changes.clearedChats){request.current++;setExpanded(null);setLoaded(null);}},[changes.clearedChats]);
  const visibleConversations=loaded?.conversations.filter(chat=>!changes.deletedChats.includes(chat.id))??[];
  async function expand(id:string) {
    const version=++request.current;
    if(expanded===id){setExpanded(null);return;}
    setExpanded(id);setLoaded(null);setError('');
    try {
      const result=await platform.api<WorkspaceDetail>(`/api/research/workspaces/${encodeURIComponent(id)}`);
      if(request.current===version)setLoaded(result);
    } catch { if(request.current===version)setError('Conversations could not load. Try opening the workspace.'); }
  }
  return <div className="desk-sessions native-pinned"><h2>Research workspaces</h2>
    {platform.workspaces.map(workspace=><section className="desk-session-group" key={workspace.id}>
      <div className="desk-session-heading"><button aria-label={`${expanded===workspace.id?'Collapse':'Expand'} ${workspace.title}`} aria-expanded={expanded===workspace.id} onClick={()=>void expand(workspace.id)}>{expanded===workspace.id?<ChevronDown size={13}/>:<ChevronRight size={13}/>}</button>
        <button aria-current={platform.detail?.id===workspace.id&&platform.destination==='workspace'?'page':undefined} onClick={()=>void platform.openWorkspace(workspace.id)}><Folder size={14}/><span>{workspace.title}</span></button>
      </div>
      {expanded===workspace.id&&<div className="desk-session-children">{error?<p role="alert">{error}</p>:loaded?.id===workspace.id?visibleConversations.length?visibleConversations.map(chat=><button key={chat.id} aria-current={activeChat===chat.id&&platform.destination==='conversation'?'page':undefined} onClick={()=>onChat(chat.id,loaded)}><MessageSquare size={12}/><span>{chat.title}</span></button>):<p>No conversations yet.</p>:<p role="status">Loading conversations…</p>}</div>}
    </section>)}
    {!platform.workspaces.length&&<p>Create a workspace to group related questions.</p>}
    <h2 className="desk-recent-heading">Recent conversations</h2>{chats.slice(0,12).map(chat=><button className="desk-recent-chat" key={chat.id} aria-current={activeChat===chat.id&&platform.destination==='conversation'?'page':undefined} onClick={()=>onChat(chat.id)}><MessageSquare size={13}/><span>{chat.title}</span></button>)}
    {!chats.length&&<p>Your conversations will appear here.</p>}
  </div>;
}

export function ResearchDesk({turns,platform,onSource}: {turns:Turn[];platform:ResearchPlatform;onSource:(source:Evidence,notes?:string[],quotes?:string[])=>void}) {
  const answer=turns.at(-1)?.answer;
  const sources=answer?.evidence??[];
  const unresolved=answer?.coverage?.filter(item=>item.status!=='supported_points')??[];
  return <aside className="desk-materials" aria-label="Research materials">
    <section className="desk-material"><header><BookOpen size={15}/><h2>Supporting evidence</h2><span>{sources.length}</span></header>
      {sources.length?<><div className="desk-source-list">{sources.map(source=><button key={source.id} onClick={()=>onSource(source,answer?.limitations,answer?.claims.filter(claim=>claim.evidence_ids.includes(source.id)).flatMap(claim=>claim.citation_spans?.[source.id] ?? [claim.supporting_quote]))}><FileText size={17}/><span><strong>{source.locator}</strong><small>{source.title}</small></span><ChevronRight size={14}/></button>)}</div><p className="desk-material-note">Selected passages, not a complete review of current law.</p></>:<p className="desk-material-empty">Sources appear here when a response retrieves evidence.</p>}
    </section>
    {unresolved.length>0&&<section className="desk-material desk-open-points"><header><CircleHelp size={15}/><h2>Still to check</h2></header>
      {unresolved.map((item,index)=><details key={`${item.id}-${index}`}><summary>{item.title}</summary><p>{item.note}</p></details>)}
    </section>}
    {!!answer?.limitations.length&&<section className="desk-material desk-open-points"><header><CircleHelp size={15}/><h2>Source limitations</h2></header><ul className="desk-limitations">{answer.limitations.map((note,index)=><li key={index}>{note}</li>)}</ul></section>}
    {platform.detail&&<section className="desk-material desk-workspace-note"><header><Folder size={15}/><h2>{platform.detail.title}</h2></header><p>{platform.detail.objective||'Keep related questions and sources together.'}</p><button className="native-text-action" onClick={()=>void platform.openWorkspace(platform.detail!.id)}>Open workspace<ChevronRight size={14}/></button></section>}
  </aside>;
}
