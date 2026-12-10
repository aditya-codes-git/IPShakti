import test from 'node:test';
import assert from 'node:assert/strict';
import { renderToStaticMarkup } from 'react-dom/server';
import { SidebarHistory } from '../src/components/sidebar-history';
import { Brand } from '../src/components/brand';
import { AccountMenu } from '../src/components/account-menu';
import type { SavedChat } from '../src/lib/chat-history';
import type { User } from '@supabase/supabase-js';

const chats: SavedChat[]=[{id:'pinned',title:'My pinned research',pinned_at:'2026-12-10T00:00:00Z',updated_at:'2026-12-10T00:00:00Z',title_status:'ready'},
  {id:'recent',title:'My latest question',updated_at:'2026-12-10T01:00:00Z',title_status:'ready'}];
const noop=()=>{};
function render(query='') {
  return renderToStaticMarkup(<SidebarHistory chats={chats} activeId="recent" query={query} busy={false} onOpen={noop} onUpdate={async()=>{}} onDelete={noop}/>);
}

test('pinned and recent conversations have distinct sections and the active chat is accessible',()=>{
  const html=render();
  assert.match(html,/aria-label="Pinned"/);assert.match(html,/aria-label="Recent"/);
  assert.ok(html.indexOf('My pinned research')<html.indexOf('My latest question'));
  assert.match(html,/aria-current="page"/);
  assert.match(html,/Options for My latest question/);
  assert.doesNotMatch(html,/lucide-message-square/);
});

test('search results do not masquerade as separate pinned/recent groups',()=>{
  const html=render('question');
  assert.match(html,/aria-label="Search results"/);
  assert.doesNotMatch(html,/aria-label="Pinned"|aria-label="Recent"/);
});

test('the original product mark replaces the generic leaf and has fixed image dimensions',()=>{
  const html=renderToStaticMarkup(<Brand/>);
  assert.match(html,/\/brand\/ipshakti-mark\.png/);
  assert.match(html,/width="32" height="32"/);
  assert.match(html,/IPShakti home/);assert.doesNotMatch(html,/lucide-leaf/);
});

test('the collapsed rail retains the real account menu instead of a decorative avatar',()=>{
  const user={id:'synthetic',email:'demo@example.test',user_metadata:{full_name:'Demo User'}} as User;
  const html=renderToStaticMarkup(<AccountMenu compact user={user} onSettings={noop} onSignOut={async()=>{}}/>);
  assert.match(html,/account-trigger-compact/);assert.match(html,/Open account menu/);assert.match(html,/DU/);
});
import './research-workspace.test';
