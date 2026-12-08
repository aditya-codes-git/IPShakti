import { useCallback, useEffect, useRef, useState } from 'react';
import type { SupabaseClient } from '@supabase/supabase-js';
import type { Answer, AnswerLanguage, ConfirmedLabel, Facts, Jurisdiction } from '@/types';

export type SavedChat = { id: string; title: string; title_status: 'pending' | 'ready' | 'fallback'; updated_at: string; local?: boolean };
export type SavedChatDetail = SavedChat & { turns: { context_notice?: string; id: string; question: string; jurisdiction: Jurisdiction; facts: Facts; language?: AnswerLanguage; legal_as_of?: string | null; input_type?: 'text' | 'voice' | 'label'; label?: ConfirmedLabel | null; answer: Answer | null; error: string | null; seconds: number | null; status: string; recent: boolean }[] };

export function useChatHistory(client: SupabaseClient) {
  const [chats, setChats] = useState<SavedChat[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const pollUntil = useRef(0);
  const alive = useRef(true);
  const revision = useRef(0);
  const epoch = useRef(0);
  const api = useCallback(async <T,>(path: string, init: RequestInit = {}): Promise<T> => {
    const { data, error: sessionError } = await client.auth.getSession();
    if (sessionError || !data.session) throw new Error('Your session expired. Please sign in again.');
    const response = await fetch(path, { ...init, cache: 'no-store', headers: { 'Content-Type': 'application/json', ...init.headers, Authorization: `Bearer ${data.session.access_token}` } });
    if (response.status === 401) { await client.auth.signOut({ scope: 'local' }); throw new Error('Your session expired. Please sign in again.'); }
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(typeof body.detail === 'string' ? body.detail : 'Could not save or load this chat. Please retry.');
    }
    return response.status === 204 ? undefined as T : response.json();
  }, [client]);
  const refresh = useCallback(async (offset = 0) => {
    const startedRevision = revision.current;
    const startedEpoch = epoch.current;
    try {
      const data = await api<{ conversations: SavedChat[]; has_more: boolean }>(`/api/conversations?offset=${offset}`);
      if (!alive.current || startedEpoch !== epoch.current) return;
      setChats(previous => offset ? [...previous, ...data.conversations.filter(row => !previous.some(c => c.id === row.id))]
        : [...previous.filter(row => (row.local || startedRevision !== revision.current) && !data.conversations.some(c => c.id === row.id)), ...data.conversations]);
      setHasMore(data.has_more); setError('');
      if (data.conversations.some(row => row.title_status === 'pending') && pollUntil.current === 0) pollUntil.current = Date.now() + 45000;
    } catch { if (alive.current) setError('Chat history could not load. Retry.'); }
    finally { if (alive.current) setLoading(false); }
  }, [api]);
  useEffect(() => { alive.current = true; void refresh(); return () => { alive.current = false; }; }, [refresh]);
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
    setChats(previous => [chat, ...previous.filter(row => row.id !== chat.id)]);
  }
  return { chats, hasMore, loading, error, api, refresh, upsert,
    clear: () => { epoch.current++; setChats([]); setHasMore(false); setError(''); },
    remove: (id: string) => { epoch.current++; setChats(previous => previous.filter(chat => chat.id !== id)); } };
}
