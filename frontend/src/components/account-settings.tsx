import { useEffect, useRef, useState } from 'react';
import { Dialog } from 'radix-ui';
import { Database, Download, KeyRound, LoaderCircle, Monitor, Palette, ShieldCheck, UserRound, X } from 'lucide-react';
import type { User } from '@supabase/supabase-js';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/auth';
import { accountName } from './account-menu';
import type { AnswerLanguage, Jurisdiction, Theme } from '@/types';
import { languageOptions } from '@/lib/languages';
import { VoiceSettings } from './voice-settings';
import type { VoicePreferences } from '@/lib/use-voice';

type Panel = 'profile' | 'security' | 'appearance' | 'data';
const panels = [ { id: 'profile', label: 'Profile', Icon: UserRound }, { id: 'security', label: 'Security', Icon: ShieldCheck }, { id: 'appearance', label: 'Preferences', Icon: Palette }, { id: 'data', label: 'Data controls', Icon: Database } ] as const;

export function AccountSettings({ open, onOpenChange, theme, onTheme, textSize, onTextSize, answerLanguage, onAnswerLanguage, voice, onVoice, voices, onClearHistory, chatBusy }: {
  open: boolean; onOpenChange: (open: boolean) => void; theme: Theme; onTheme: (theme: Theme) => void;
  textSize: number; onTextSize: (size: number) => void; onClearHistory: () => Promise<void>; chatBusy: boolean;
  answerLanguage: AnswerLanguage; onAnswerLanguage: (language: AnswerLanguage) => void;
  voice: VoicePreferences; onVoice: (value: VoicePreferences) => void; voices: SpeechSynthesisVoice[];
}) {
  const { client, session } = useAuth();
  const [user, setUser] = useState<User>(session.user);
  const [panel, setPanel] = useState<Panel>('profile');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [name, setName] = useState(accountName(session.user));
  const [email, setEmail] = useState(session.user.email ?? '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [nonce, setNonce] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const body = useRef<HTMLElement>(null);
  const [jurisdiction, setJurisdiction] = useState<Jurisdiction>(session.user.user_metadata.preferences?.jurisdiction === 'International' ? 'International' : 'India');
  useEffect(() => { if (error || notice) body.current?.scrollTo({ top: 0, behavior: 'smooth' }); }, [error, notice]);
  useEffect(() => {
    if (!open) return;
    let active = true;
    void client.auth.getUser().then(({ data, error: failure }) => {
      if (!active) return;
      if (failure || !data.user) { setError('Could not refresh your account details. Please reopen settings.'); return; }
      setUser(data.user); setName(accountName(data.user)); setEmail(data.user.email ?? '');
      setJurisdiction(data.user.user_metadata.preferences?.jurisdiction === 'International' ? 'International' : 'India');
    }).catch(() => { if (active) setError('Could not refresh your account details.'); });
    return () => { active = false; };
  }, [open, client]);
  function close(next: boolean) {
    if (busy) return;
    onOpenChange(next); setError(''); setNotice(''); setCurrentPassword(''); setPassword(''); setConfirmPassword(''); setNonce(''); setConfirmation('');
  }
  async function run(action: string, operation: () => Promise<string | void>) {
    if (busy) return;
    setBusy(action); setError(''); setNotice('');
    try { const message = await operation(); if (message) setNotice(message); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'This change could not be completed. Please retry.'); }
    finally { setBusy(''); }
  }
  async function update(attributes: Parameters<typeof client.auth.updateUser>[0]) {
    const result = await client.auth.updateUser(attributes, { emailRedirectTo: window.location.origin + '/' });
    if (result.error) throw result.error;
    if (result.data.user) setUser(result.data.user);
  }
  async function exportChats() {
    const result = await client.auth.getSession();
    if (result.error || !result.data.session) throw new Error('Sign in again to export your chats.');
    const response = await fetch('/api/conversations/export', { cache: 'no-store', headers: { Authorization: `Bearer ${result.data.session.access_token}` } });
    if (!response.ok) throw new Error('Chat export failed. Please retry.');
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a'); link.href = url; link.download = 'ipshakti-chats.json'; document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return 'Your chat export has been downloaded.';
  }
  const disabled = !!busy;
  const date = (value?: string) => value ? new Date(value).toLocaleDateString(undefined, { dateStyle: 'medium' }) : 'Not available';
  const providers = [...new Set(user.identities?.map(identity => identity.provider) ?? [])];
  return <Dialog.Root open={open} onOpenChange={close}><Dialog.Portal><Dialog.Overlay className="settings-overlay"/><Dialog.Content className="settings-dialog" onEscapeKeyDown={event => { if (busy) event.preventDefault(); }} onInteractOutside={event => { if (busy) event.preventDefault(); }}>
    <div className="settings-heading"><div><Dialog.Title>Account settings</Dialog.Title><Dialog.Description>Manage your account and your IPShakti experience.</Dialog.Description></div><Dialog.Close asChild><Button variant="ghost" size="icon" disabled={disabled} aria-label="Close account settings"><X size={19}/></Button></Dialog.Close></div>
    <div className="settings-layout"><nav className="settings-nav" aria-label="Settings sections">{panels.map(item => <button key={item.id} className={panel === item.id ? 'selected' : ''} aria-current={panel === item.id ? 'page' : undefined} disabled={disabled} onClick={() => { setPanel(item.id); setError(''); setNotice(''); setCurrentPassword(''); setPassword(''); setConfirmPassword(''); setNonce(''); setConfirmation(''); }}><item.Icon size={17}/>{item.label}</button>)}</nav>
    <section ref={body} className="settings-body" aria-label={panels.find(item => item.id === panel)?.label}>
    {error && <p className="settings-feedback" role="alert">{error}</p>}{notice && <p className="settings-feedback" role="status">{notice}</p>}
    {panel === 'profile' && <>
      <div className="settings-section-intro"><h2>Your profile</h2><p>Choose how your account appears in IPShakti.</p></div>
      <form className="settings-form" onSubmit={event => { event.preventDefault(); void run('profile', async () => { if (!name.trim()) throw new Error('Enter a display name.'); await update({ data: { display_name: name.trim() } }); return 'Profile updated.'; }); }}><label htmlFor="settings-name">Display name<input id="settings-name" className="auth-input" autoComplete="name" maxLength={80} required value={name} disabled={disabled} onChange={event => setName(event.target.value)}/></label><Button disabled={disabled} type="submit">Save profile</Button></form>
      <div className="settings-section-intro"><h2>Email address</h2><p>Email changes may require confirmation from both addresses.</p></div>
      <form className="settings-form" onSubmit={event => { event.preventDefault(); void run('email', async () => { if (email.trim().toLowerCase() === user.email?.toLowerCase()) throw new Error('Enter a different email address.'); await update({ email: email.trim() }); return 'Email change requested. Check your inboxes for confirmation links.'; }); }}><label htmlFor="settings-email">Email<input id="settings-email" className="auth-input" type="email" autoComplete="email" required maxLength={254} value={email} disabled={disabled} onChange={event => setEmail(event.target.value)}/></label>{user.new_email && <p className="settings-help">Pending change: {user.new_email}</p>}<Button variant="outline" type="submit" disabled={disabled}>Change email</Button></form>
      <dl className="settings-details"><div><dt>Account created</dt><dd>{date(user.created_at)}</dd></div><div><dt>Last sign-in</dt><dd>{date(user.last_sign_in_at)}</dd></div><div><dt>Sign-in methods</dt><dd>{providers.join(', ') || 'Email'}</dd></div><div><dt>Email verified</dt><dd>{user.email_confirmed_at ? 'Yes' : 'Not yet'}</dd></div></dl>
    </>}
    {panel === 'security' && <>
      <div className="settings-section-intro"><h2>Password</h2><p>Change your password, or set one for an account created with Google.</p></div>
      <form className="settings-form" onSubmit={event => { event.preventDefault(); void run('password', async () => { if (password !== confirmPassword) throw new Error('New passwords do not match.'); await update({ password, ...(currentPassword ? { current_password: currentPassword } : {}), ...(nonce.trim() ? { nonce: nonce.trim() } : {}) }); setCurrentPassword(''); setPassword(''); setConfirmPassword(''); setNonce(''); return 'Password updated.'; }); }}>
        <label htmlFor="settings-current-password">Current password <small>(if you already have one)</small><input id="settings-current-password" className="auth-input" type="password" autoComplete="current-password" value={currentPassword} onChange={event => setCurrentPassword(event.target.value)} disabled={disabled}/></label>
        <label htmlFor="settings-password">New password<input id="settings-password" className="auth-input" type="password" autoComplete="new-password" required minLength={8} value={password} onChange={event => setPassword(event.target.value)} disabled={disabled}/></label><label htmlFor="settings-confirm-password">Confirm new password<input id="settings-confirm-password" className="auth-input" type="password" autoComplete="new-password" required minLength={8} value={confirmPassword} onChange={event => setConfirmPassword(event.target.value)} disabled={disabled}/></label>
        <details className="settings-verification"><summary>Need a security verification code?</summary><p className="settings-help">If Supabase requests recent verification, send a code to your account email and enter it here.</p><Button type="button" variant="outline" disabled={disabled} onClick={() => void run('reauth', async () => { const result = await client.auth.reauthenticate(); if (result.error) throw result.error; return 'Verification code sent. Check your email.'; })}>Send verification code</Button><label htmlFor="settings-nonce">Verification code<input id="settings-nonce" className="auth-input" autoComplete="one-time-code" inputMode="numeric" value={nonce} onChange={event => setNonce(event.target.value)} disabled={disabled}/></label></details>
        <Button type="submit" disabled={disabled}><KeyRound size={16}/>Update password</Button>
        <Button type="button" variant="ghost" disabled={disabled} onClick={() => void run('reset-link', async () => { if (!user.email) throw new Error('This account has no email address.'); const result = await client.auth.resetPasswordForEmail(user.email, { redirectTo: window.location.origin + '/' }); if (result.error) throw result.error; return 'Password reset link requested. Check your email.'; })}>Email me a password reset link</Button>
      </form>
      <div className="settings-section-intro"><h2>Sessions</h2><p>Signing out revokes refresh sessions. Existing access tokens expire on their normal schedule.</p></div>
      <div className="settings-action-row"><span><strong>Other devices</strong><small>Keep this browser signed in.</small></span><Button variant="outline" disabled={disabled} onClick={() => void run('others', async () => { const result = await client.auth.signOut({ scope: 'others' }); if (result.error) throw result.error; return 'Other sessions signed out.'; })}>Sign out others</Button></div>
      <div className="settings-action-row"><span><strong>Everywhere</strong><small>Includes your current session.</small></span><Button variant="outline" disabled={disabled} onClick={() => void run('global', async () => { const result = await client.auth.signOut({ scope: 'global' }); if (result.error) throw result.error; })}>Sign out everywhere</Button></div>
    </>}
    {panel === 'appearance' && <>
      <div className="settings-section-intro"><h2>Make it yours</h2><p>Preview changes now. Save preferences to apply them when you sign in on another device.</p></div>
      <fieldset className="settings-choice"><legend>Appearance</legend><div>{(['light','dark'] as const).map(value => <button type="button" key={value} aria-pressed={theme === value} disabled={disabled} className={theme === value ? 'selected' : ''} onClick={() => onTheme(value)}><Monitor size={18}/>{value === 'light' ? 'Light' : 'Dark'}</button>)}</div></fieldset>
      <fieldset className="settings-choice"><legend>Chat text size</legend><div>{[16,18,20].map(size => <button type="button" key={size} aria-pressed={textSize === size} className={textSize === size ? 'selected' : ''} disabled={disabled} onClick={() => onTextSize(size)}>{size === 16 ? 'Standard' : size === 18 ? 'Large' : 'Extra large'}</button>)}</div></fieldset>
      <label className="settings-select-label" htmlFor="settings-jurisdiction">Default jurisdiction<select id="settings-jurisdiction" className="auth-input" disabled={disabled} value={jurisdiction} onChange={event => setJurisdiction(event.target.value as Jurisdiction)}><option>India</option><option>International</option></select></label>
      <label className="settings-select-label" htmlFor="settings-answer-language">Answer language<select id="settings-answer-language" className="auth-input" disabled={disabled} value={answerLanguage} onChange={event => onAnswerLanguage(event.target.value as AnswerLanguage)}>{languageOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
      <VoiceSettings value={voice} onChange={onVoice} voices={voices} disabled={disabled}/>
      <Button disabled={disabled} onClick={() => void run('preferences', async () => { await update({ data: { preferences: { ...user.user_metadata.preferences, theme, text_size: textSize, jurisdiction, answer_language: answerLanguage, voice } } }); return 'Preferences saved to your account.'; })}>Save preferences</Button>
    </>}
    {panel === 'data' && <>
      <div className="settings-section-intro"><h2>Your conversations</h2><p>You control the chat history saved to your account.</p></div>
      <div className="settings-action-row"><span><strong>Export your chats</strong><small>Download prompts, answers, sources and product facts as JSON.</small></span><Button variant="outline" disabled={disabled} onClick={() => void run('export', exportChats)}><Download size={16}/>Export</Button></div>
      <div className="settings-danger"><h3>Delete all saved chats</h3><p>This permanently removes your conversations and their messages. Your account stays active.</p><label htmlFor="clear-history-confirmation">Type DELETE ALL CHATS to confirm<input id="clear-history-confirmation" className="auth-input" autoComplete="off" value={confirmation} onChange={event => setConfirmation(event.target.value)} disabled={disabled || chatBusy}/></label><Button disabled={disabled || chatBusy || confirmation !== 'DELETE ALL CHATS'} onClick={() => void run('clear', async () => { await onClearHistory(); setConfirmation(''); return 'All saved chats deleted.'; })}>Delete all chats</Button>{chatBusy && <p className="settings-help">Wait for the current chat request to finish before clearing history.</p>}</div>
      <p className="settings-help">Clearing history doesn’t delete your account. Profile changes don’t alter the legal sources or how answers are checked.</p>
    </>}
    {busy && <div className="settings-working" role="status"><LoaderCircle size={15} className="spin"/>Working…</div>}
    </section></div>
  </Dialog.Content></Dialog.Portal></Dialog.Root>;
}
