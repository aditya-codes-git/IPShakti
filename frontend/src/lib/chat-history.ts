import { readAnswerStream } from './answer-stream.ts';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { SupabaseClient } from '@supabase/supabase-js';
import type { Answer, AnswerLanguage, ConfirmedLabel, Facts, Jurisdiction, InputContext } from '@/types';

export type SavedChat = { id: string; title: string; title_status: 'pending' | 'ready' | 'fallback'; updated_at: string; pinned_at?: string | null; local?: boolean };
export function sortChats(chats: SavedChat[]) {
  return [...chats].sort((a,b) => Number(!!b.pinned_at)-Number(!!a.pinned_at) ||
    (Date.parse(b.pinned_at || b.updated_at)-Date.parse(a.pinned_at || a.updated_at)) || a.id.localeCompare(b.id));
}
export type SavedChatDetail = SavedChat & { turns: { clarification_reply?: InputContext['clarification_reply']; context_notice?: string; id: string; question: string; jurisdiction: Jurisdiction; facts: Facts; language?: AnswerLanguage; legal_as_of?: string | null; input_type?: 'text' | 'voice' | 'label'; label?: ConfirmedLabel | null; answer: Answer | null; error: string | null; seconds: number | null; status: string; recent: boolean }[] };

export function useChatHistory(client: SupabaseClient) {
  const [chats, setChats] = useState<SavedChat[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const pollUntil = useRef(0);
  const alive = useRef(true);
  const revision = useRef(0);
  const epoch = useRef(0);
  const [query,setQueryState]=useState('');
  const queryRef=useRef('');
  function setQuery(value: string) { const next=value.slice(0,100);if(next===queryRef.current)return;queryRef.current=next;epoch.current++;setQueryState(next);setLoading(true); }
  const request = useCallback(async (path: string, init: RequestInit = {}): Promise<Response> => {
    const { data, error: sessionError } = await client.auth.getSession();
    if (sessionError || !data.session) throw new Error('Your session expired. Please sign in again.');
    const response = await fetch(path, { ...init, cache: 'no-store', headers: { 'Content-Type': 'application/json', ...init.headers, Authorization: `Bearer ${data.session.access_token}` } });
    if (response.status === 401) { await client.auth.signOut({ scope: 'local' }); throw new Error('Your session expired. Please sign in again.'); }
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(typeof body.detail === 'string' ? body.detail : 'Could not save or load this chat. Please retry.');
    }
    return response;
  }, [client]);
  const api=useCallback(async <T,>(path:string,init:RequestInit={}):Promise<T>=>{const response=await request(path,init);return response.status===204?undefined as T:response.json();},[request]);
  const answer=useCallback(async <T,>(path:string,init:RequestInit,onProgress:(text:string)=>void):Promise<T>=>{
    const response=await request(path+'?stream=true',init);return readAnswerStream<T>(response,onProgress,init.signal??undefined);
  },[request]);
  const refresh = useCallback(async (offset = 0) => {
    const startedRevision = revision.current;
    const startedEpoch = epoch.current;
    try {
      const data = await api<{ conversations: SavedChat[]; has_more: boolean }>(`/api/conversations?offset=${offset}&q=${encodeURIComponent(queryRef.current)}`);
      if (!alive.current || startedEpoch !== epoch.current) return;
      setChats(previous => sortChats(offset ? [...previous, ...data.conversations.filter(row => !previous.some(c => c.id === row.id))]
        : [...previous.filter(row => (row.local || startedRevision !== revision.current) && !data.conversations.some(c => c.id === row.id)), ...data.conversations]));
      setHasMore(data.has_more); setError('');
      if (data.conversations.some(row => row.title_status === 'pending') && pollUntil.current === 0) pollUntil.current = Date.now() + 45000;
    } catch { if (alive.current && startedEpoch===epoch.current) setError('Chat history could not load. Retry.'); }
    finally { if (alive.current && startedEpoch===epoch.current) setLoading(false); }
  }, [api]);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => { const timer=setTimeout(()=>void refresh(),query?250:0);return ()=>clearTimeout(timer); }, [query,refresh]);
  const pending = chats.some(chat => chat.title_status === 'pending');
  useEffect(() => {
    if (!pending) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      if (stopped) return;
      if (Date.now() > pollUntil.current) {
        setChats(previous => previous.map(chat => chat.title_status === 'pending' && !chat.local ? { ...chat, title_status: 'fallback' } : chat));
        return;
      }
      await refresh();
      if (!stopped) timer = setTimeout(() => void poll(), 2500);
    }
    timer = setTimeout(() => void poll(), 2500);
    return () => { stopped = true; clearTimeout(timer); };
  }, [pending, refresh]);
  function upsert(chat: SavedChat) {
    revision.current++;
    if (chat.title_status === 'pending') pollUntil.current = Date.now() + 45000;
    setChats(previous => {
      const current=previous.find(row=>row.id===chat.id);
      if(current&&!current.local&&!chat.local&&Date.parse(current.updated_at)>Date.parse(chat.updated_at))return previous;
      return sortChats([chat, ...previous.filter(row => row.id !== chat.id)]);
    });
  }
  async function update(id: string, change: {title?: string; pinned?: boolean}) {
    const chat=await api<SavedChat>(`/api/conversations/${id}`,{method:'PATCH',body:JSON.stringify(change)});
    epoch.current++;upsert(chat);return chat;
  }
  return { chats:chats.filter(chat=>!query || chat.title.toLocaleLowerCase().includes(query.toLocaleLowerCase())), query,setQuery,update,hasMore, loading, error, api, answer, refresh, upsert,
    clear: () => { epoch.current++; setChats([]); setHasMore(false); setError(''); },
    remove: (id: string) => { epoch.current++; setChats(previous => previous.filter(chat => chat.id !== id)); } };
}
