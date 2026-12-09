import { LoaderCircle, Pin } from 'lucide-react';
import { ChatTools } from '@/components/chat-tools';
import type { SavedChat } from '@/lib/chat-history';

export function SidebarHistory({ chats, activeId, query, busy, onOpen, onUpdate, onDelete }: {
  chats: SavedChat[]; activeId: string | null; query: string; busy: boolean;
  onOpen: (id: string) => void;
  onUpdate: (id: string, change: { title?: string; pinned?: boolean }) => Promise<unknown>;
  onDelete: (chat: SavedChat, element: HTMLElement) => void;
}) {
  const groups = query ? [{ label: 'Search results', chats }] : [
    { label: 'Pinned', chats: chats.filter(chat => chat.pinned_at) },
    { label: 'Recent', chats: chats.filter(chat => !chat.pinned_at) },
  ];
  return <>{groups.filter(group => group.chats.length).map(group => <section className="sidebar-chat-group" key={group.label} aria-label={group.label}>
    <h2 className="sidebar-group-label">{group.label}</h2>
    {group.chats.map(chat => <div className={`saved-chat ${activeId === chat.id ? 'selected' : ''}`} key={chat.id}>
      <button className="saved-chat-open" disabled={busy} onClick={() => onOpen(chat.id)} title={chat.title} aria-current={activeId === chat.id ? 'page' : undefined}>
        {chat.pinned_at && <Pin size={13} aria-hidden="true"/>}<span>{chat.title}</span>
        {chat.local && <small>Unsaved</small>}{!chat.local && chat.title_status === 'pending' && <LoaderCircle size={12} className="spin"/>}
      </button>
      <ChatTools chat={chat} disabled={busy || !!chat.local} onUpdate={change => onUpdate(chat.id, change)} onDelete={element => onDelete(chat, element)}/>
    </div>)}
  </section>)}</>;
}
