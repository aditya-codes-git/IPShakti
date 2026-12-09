import { useState } from 'react';
import { DropdownMenu } from 'radix-ui';
import { Ellipsis, LoaderCircle, LogOut, Settings } from 'lucide-react';
import type { User } from '@supabase/supabase-js';

export function accountName(user: User) {
  for (const value of [user.user_metadata.display_name, user.user_metadata.full_name, user.user_metadata.name]) {
    if (typeof value === 'string' && value.trim()) return value.trim();
  }
  return user.email?.split('@')[0] || 'Your account';
}

export function AccountMenu({ user, onSettings, onSignOut, compact = false }: { user: User; onSettings: () => void; onSignOut: () => Promise<void>; compact?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const name = accountName(user);
  const initials = name.split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase();
  return <div className="account-menu-wrapper">
    <DropdownMenu.Root><DropdownMenu.Trigger className={`account-trigger ${compact ? 'account-trigger-compact' : ''}`} aria-label="Open account menu" title={compact ? name : undefined} aria-busy={busy} disabled={busy}>
      <span className="account-avatar" aria-hidden="true">{initials}</span><span className="account-identity"><strong>{name}</strong><small>{user.email}</small></span>{busy ? <LoaderCircle size={17} className="spin"/> : <Ellipsis size={18}/>}
    </DropdownMenu.Trigger><DropdownMenu.Portal><DropdownMenu.Content side="top" align="start" sideOffset={8} className="account-dropdown">
      <DropdownMenu.Label className="account-menu-label">{user.email}</DropdownMenu.Label><DropdownMenu.Separator className="account-menu-separator"/>
      <DropdownMenu.Item className="account-menu-item" onSelect={onSettings}><Settings size={17}/>Account settings</DropdownMenu.Item>
      <DropdownMenu.Item className="account-menu-item" onSelect={() => { setBusy(true); setError(''); void onSignOut().catch(reason => setError(reason instanceof Error ? reason.message : 'Could not sign out. Please retry.')).finally(() => setBusy(false)); }}><LogOut size={17}/>Sign out</DropdownMenu.Item>
    </DropdownMenu.Content></DropdownMenu.Portal></DropdownMenu.Root>
    {error && <p className="account-menu-error" role="alert">{error}</p>}
  </div>;
}
