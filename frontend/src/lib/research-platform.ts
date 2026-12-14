import { useCallback, useEffect, useRef, useState } from 'react';
import type { Evidence, Facts } from '@/types';
import type { SavedChat } from './chat-history';

export type Destination = 'home'|'research'|'workspace'|'conversation'|'library'|'findings'|'reports';
export type ProductProfile = {name:string;description:string;ingredients:string;facts:Facts};
export type ResearchWorkspace = {id:string;title:string;objective:string;profile:ProductProfile;pinned_at:string|null;updated_at:string};
export type Finding = {id:string;workspace_id:string|null;turn_id:string;claim_index:number;note:string;created_at:string;snapshot:{claim:{text:string;supporting_quote:string;evidence_ids:string[]};evidence:Evidence[];limitations:string[];status:string;label:string;message?:string;coverage?:{title:string;note:string;status:string}[]}};
export type ResearchTask = {id:string;title:string;done:boolean};
export type WorkspaceDetail = ResearchWorkspace & {conversations:SavedChat[];findings:Finding[];tasks:ResearchTask[];unresolved:{id:string;title:string;note:string;turn_id:string;question:string;status:string}[];evidence:Evidence[];scope:string};
export type SourceDocument = {id:string;title:string;authority:string;url:string;version:string;topic:string};
export type Api = <T>(path:string,init?:RequestInit)=>Promise<T>;
export function useResearchPlatform(api:Api) {
  const [destination,setDestination]=useState<Destination>(()=>new URLSearchParams(location.search).has('workspace')?'workspace':new URLSearchParams(location.search).has('chat')?'conversation':'home');
  const [workspaces,setWorkspaces]=useState<ResearchWorkspace[]>([]),[detail,setDetail]=useState<WorkspaceDetail|null>(null);
  const [findings,setFindings]=useState<Finding[]>([]),[sources,setSources]=useState<SourceDocument[]>([]);
  const [error,setError]=useState(''),[loading,setLoading]=useState(true),[working,setWorking]=useState(false);
  const [notice,setNotice]=useState(''),[createOpen,setCreateOpen]=useState(false);
  const [deletedWorkspaceViews,setDeletedWorkspaceViews]=useState<string[]>([]);
  const alive=useRef(true),selection=useRef(0),current=useRef<WorkspaceDetail|null>(null);current.current=detail;
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;selection.current++;};},[]);
  const refresh=useCallback(async()=>{
    setLoading(true);
    const results=await Promise.allSettled([api<{workspaces:ResearchWorkspace[]}>('/api/research/workspaces'),api<{findings:Finding[]}>('/api/research/findings'),api<{sources:SourceDocument[]}>('/api/sources')]);
    if(!alive.current)return;
    if(results[0].status==='fulfilled')setWorkspaces(results[0].value.workspaces);
    if(results[1].status==='fulfilled')setFindings(results[1].value.findings);
    if(results[2].status==='fulfilled')setSources(results[2].value.sources);
    setError(results.some(result=>result.status==='rejected')?'Some research data could not load. Retry to reconnect.':'');setLoading(false);
  },[api]);
  useEffect(()=>{void refresh();},[refresh]);
  async function openWorkspace(id:string) {
    const version=++selection.current;setWorking(true);setError('');
    try {const row=await api<WorkspaceDetail>(`/api/research/workspaces/${encodeURIComponent(id)}`);if(!alive.current||version!==selection.current)return;setDetail(row);setDestination('workspace');const url=new URL(location.href);url.searchParams.delete('chat');url.searchParams.set('workspace',id);window.history.replaceState(null,'',url);}
    catch(reason){if(alive.current)setError(reason instanceof Error?reason.message:'Research could not open.');}
    finally{if(alive.current&&version===selection.current)setWorking(false);}
  }
  useEffect(()=>{const id=new URLSearchParams(location.search).get('workspace');if(id)void openWorkspace(id);},[]);
  async function reloadDetail(){if(current.current){const row=await api<WorkspaceDetail>(`/api/research/workspaces/${current.current.id}`);if(alive.current)setDetail(row);}}
  async function run<T>(operation:()=>Promise<T>):Promise<T|undefined>{setWorking(true);setError('');try{return await operation();}catch(reason){setError(reason instanceof Error?reason.message:'The change could not be saved. Retry.');return undefined;}finally{if(alive.current)setWorking(false);}}
  async function create(title:string,objective:string){await run(async()=>{const row=await api<ResearchWorkspace>('/api/research/workspaces',{method:'POST',body:JSON.stringify({title,objective})});await refresh();setCreateOpen(false);await openWorkspace(row.id);});}
  async function update(id:string,change:Partial<Pick<ResearchWorkspace,'title'|'objective'|'profile'>>&{pinned?:boolean}){return await run(async()=>{await api(`/api/research/workspaces/${id}`,{method:'PATCH',body:JSON.stringify(change)});await refresh();if(current.current?.id===id)await reloadDetail();return true;});}
  async function remove(id:string){return await run(async()=>{await api(`/api/research/workspaces/${id}`,{method:'DELETE'});setDeletedWorkspaceViews(previous=>[...previous,id]);if(current.current?.id===id){setDetail(null);setDestination('research');}await refresh();return true;});}
  async function attach(workspace:string,conversation:string){await api(`/api/research/workspaces/${workspace}/conversations/${conversation}`,{method:'PUT'});await refresh();if(current.current?.id===workspace)await reloadDetail();}
  async function saveFinding(turn:string,index:number){await run(async()=>{const result=await api<Finding>('/api/research/findings',{method:'POST',body:JSON.stringify({turn_id:turn,claim_index:index,workspace_id:current.current?.id??null})});setFindings(previous=>[result,...previous.filter(item=>item.id!==result.id)]);setNotice('Finding saved with its sources and limitations.');if(current.current)await reloadDetail();});}
  async function removeFinding(id:string){await run(async()=>{await api(`/api/research/findings/${id}`,{method:'DELETE'});setFindings(previous=>previous.filter(item=>item.id!==id));if(current.current)await reloadDetail();});}
  async function note(id:string,text:string){return await run(async()=>{const row=await api<Finding>(`/api/research/findings/${id}`,{method:'PATCH',body:JSON.stringify({note:text})});setFindings(previous=>previous.map(item=>item.id===id?row:item));if(current.current)await reloadDetail();return true;});}
  async function task(title:string){if(!current.current)return;return await run(async()=>{await api(`/api/research/workspaces/${current.current!.id}/tasks`,{method:'POST',body:JSON.stringify({title})});await reloadDetail();return true;});}
  async function toggleTask(task:ResearchTask){if(!current.current)return;await run(async()=>{await api(`/api/research/workspaces/${current.current!.id}/tasks/${task.id}`,{method:'PATCH',body:JSON.stringify({done:!task.done})});await reloadDetail();});}
  async function removeTask(id:string){if(!current.current)return;await run(async()=>{await api(`/api/research/workspaces/${current.current!.id}/tasks/${id}`,{method:'DELETE'});await reloadDetail();});}
  async function exportReport(id:string,format:'markdown'|'html'){
    // Use the authenticated API helper; report text must not be treated as JSON.
    const tokenResponse=await api<{markdown:string}>(`/api/research/workspaces/${id}/report-data`);
    const text=tokenResponse.markdown;
    const safe=text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    const body=format==='html'?`<!doctype html><meta charset="utf-8"><title>IPShakti research report</title><style>body{font:16px/1.7 system-ui;max-width:800px;margin:40px auto;padding:20px}pre{white-space:pre-wrap;font:inherit}</style><pre>${safe}</pre>`:text;
    const url=URL.createObjectURL(new Blob([body],{type:format==='html'?'text/html':'text/markdown'}));const link=document.createElement('a');link.href=url;link.download=`ipshakti-research.${format==='html'?'html':'md'}`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return {api,deletedWorkspaceViews,destination,setDestination,workspaces,detail,setDetail,findings,sources,error,loading,working,notice,setNotice,createOpen,setCreateOpen,refresh,openWorkspace,reloadDetail,run,create,update,remove,attach,saveFinding,removeFinding,note,task,toggleTask,removeTask,exportReport};
}
export type ResearchPlatform = ReturnType<typeof useResearchPlatform>;
