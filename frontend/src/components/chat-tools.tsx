import { useEffect, useRef, useState } from 'react';
import { Dialog, DropdownMenu } from 'radix-ui';
import { MoreHorizontal, Pencil, Pin, PinOff, Trash2, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { SavedChat } from '@/lib/chat-history';

export function ChatTools({chat,disabled,onUpdate,onDelete}:{chat:SavedChat;disabled:boolean;
  onUpdate:(change:{title?:string;pinned?:boolean})=>Promise<unknown>;onDelete:(element:HTMLElement)=>void}) {
  const [renaming,setRenaming]=useState(false);
  const [title,setTitle]=useState(chat.title);
  const [error,setError]=useState('');const [saving,setSaving]=useState(false);
  const trigger=useRef<HTMLButtonElement>(null);
  useEffect(()=>{if(!renaming)setTitle(chat.title);},[chat.title,renaming]);
  async function update(change:{title?:string;pinned?:boolean}) {
    if(saving)return;setSaving(true);setError('');
    try{await onUpdate(change);setRenaming(false);}catch(reason){setError(reason instanceof Error?reason.message:'Could not update this chat.');}
    finally{setSaving(false);}
  }
  return <><DropdownMenu.Root><DropdownMenu.Trigger asChild><Button ref={trigger} variant="ghost" size="icon" className="saved-chat-menu" disabled={disabled||saving} aria-label={`Options for ${chat.title}`}><MoreHorizontal size={16}/></Button></DropdownMenu.Trigger>
    <DropdownMenu.Portal><DropdownMenu.Content className="chat-options" sideOffset={5} align="start">
      <DropdownMenu.Item onSelect={()=>{setError('');setRenaming(true);}}><Pencil size={15}/>Rename</DropdownMenu.Item>
      <DropdownMenu.Item onSelect={()=>void update({pinned:!chat.pinned_at})}>{chat.pinned_at?<PinOff size={15}/>:<Pin size={15}/>} {chat.pinned_at?'Unpin':'Pin chat'}</DropdownMenu.Item>
      <DropdownMenu.Item onSelect={()=>onDelete(trigger.current!)}><Trash2 size={15}/>Delete</DropdownMenu.Item>
    </DropdownMenu.Content></DropdownMenu.Portal></DropdownMenu.Root>
    {error&&!renaming&&<span className="chat-tool-error" role="alert">{error}</span>}
    <Dialog.Root open={renaming} onOpenChange={value=>!saving&&setRenaming(value)}><Dialog.Portal><Dialog.Overlay className="settings-overlay"/><Dialog.Content className="chat-rename-dialog" onCloseAutoFocus={event=>{event.preventDefault();trigger.current?.focus();}}>
      <Dialog.Title>Rename conversation</Dialog.Title><Dialog.Description>Choose a title you can find easily later.</Dialog.Description>
      <form onSubmit={event=>{event.preventDefault();if(title.trim())void update({title:title.trim()});}}>
        <label>Chat title<input autoFocus className="auth-input" value={title} maxLength={80} disabled={saving} onChange={event=>setTitle(event.target.value)}/></label>
        {error&&<p role="alert">{error}</p>}<div className="chat-rename-actions"><Button type="button" variant="outline" disabled={saving} onClick={()=>setRenaming(false)}>Cancel</Button><Button type="submit" disabled={saving||!title.trim()}>{saving?'Saving…':'Save'}</Button></div>
      </form><Dialog.Close asChild><Button className="chat-rename-close" size="icon" variant="ghost" disabled={saving} aria-label="Close rename dialog"><X size={18}/></Button></Dialog.Close>
    </Dialog.Content></Dialog.Portal></Dialog.Root></>;
}
