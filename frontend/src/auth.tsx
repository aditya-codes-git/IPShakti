import { Fragment, createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { createClient, type Session, type SupabaseClient } from '@supabase/supabase-js';
import { LoaderCircle } from 'lucide-react';
import { Brand } from '@/components/brand';
import { Button } from '@/components/ui/button';

type AuthContextValue = { client: SupabaseClient; session: Session };
const AuthContext = createContext<AuthContextValue | null>(null);
export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('Sign-in is required.');
  return value;
}

let clientPromise: Promise<SupabaseClient> | undefined;
function getClient() {
  return clientPromise ??= fetch('/api/auth/config', { cache: 'no-store' }).then(async response => {
    if(response.status===401&&response.headers.get('content-type')?.includes('text/html')){
      const gate=await response.clone().text();
      if(gate.includes('action="/staging/access"')){
        window.location.replace('/staging/access');
        return new Promise<SupabaseClient>(()=>{});
      }
    }
    if (!response.ok) throw new Error('Sign-in is temporarily unavailable. Please reload in a moment.');
    const config = await response.json();
    return createClient(config.url, config.publishable_key, {
      auth: { flowType: 'pkce', persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
    });
  });
}

function AuthLayout({ children }: { children: ReactNode }) {
  return <main className="auth-page"><section className="auth-card"><Brand className="auth-brand"/>{children}</section></main>;
}

function recoveryFlag(value?: boolean) {
  try {
    if (value === true) sessionStorage.setItem('ipshakti-password-recovery', 'true');
    if (value === false) sessionStorage.removeItem('ipshakti-password-recovery');
    return sessionStorage.getItem('ipshakti-password-recovery') === 'true';
  } catch { return false; }
}

export function AuthGate({ children }: { children: ReactNode }) {
  const [client, setClient] = useState<SupabaseClient | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState('');
  const [recovery, setRecovery] = useState(() => recoveryFlag());
  useEffect(() => {
    let active = true;
    let unsubscribe: (() => void) | undefined;
    let eventSeen = false;
    const params = new URLSearchParams(window.location.search);
    const hash = new URLSearchParams(window.location.hash.slice(1));
    const callbackError = params.get('error_description') || hash.get('error_description');
    if (callbackError) {
      setError(callbackError);
      window.history.replaceState(null, '', window.location.pathname);
    }
    getClient().then(async authClient => {
      if (!active) return;
      setClient(authClient);
      const subscription = authClient.auth.onAuthStateChange((event, next) => {
        if (!active) return;
        eventSeen = true;
        setSession(next); setReady(true);
        if (event === 'PASSWORD_RECOVERY') {
          recoveryFlag(true); setRecovery(true);
        } else if (event === 'SIGNED_OUT') {
          recoveryFlag(false); setRecovery(false);
        }
      });
      unsubscribe = () => subscription.data.subscription.unsubscribe();
      const result = await authClient.auth.getSession();
      if (!active) return;
      if (result.error) setError(result.error.message);
      if (!eventSeen) setSession(result.data.session);
      setReady(true);
    }).catch(reason => { if (active) { setError(reason instanceof Error ? reason.message : 'Could not load sign-in.'); setReady(true); } });
    return () => { active = false; unsubscribe?.(); };
  }, []);
  if (!ready) return <AuthLayout><div className="auth-loading" role="status"><LoaderCircle className="spin" size={20}/>Restoring your session…</div></AuthLayout>;
  if (!client) return <AuthLayout><h1>Unable to connect</h1><p role="alert">{error}</p><Button onClick={() => window.location.reload()}>Reload</Button></AuthLayout>;
  if (!session || recovery) return <AuthScreen client={client} recovery={recovery && !!session} initialError={error} onRecovered={() => { recoveryFlag(false); setRecovery(false); }}/>;
  return <AuthContext.Provider value={{ client, session }}><Fragment key={session.user.id}>{children}</Fragment></AuthContext.Provider>;
}

function AuthScreen({ client, recovery, initialError, onRecovered }: { client: SupabaseClient; recovery: boolean; initialError: string; onRecovered: () => void }) {
  const [mode, setMode] = useState<'login' | 'signup' | 'forgot'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(initialError);
  const [message, setMessage] = useState('');
  const redirectTo = window.location.origin + '/';
  function switchMode(next: typeof mode) { setMode(next); setError(''); setMessage(''); setPassword(''); setConfirmation(''); }
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true); setError(''); setMessage('');
    try {
      if ((recovery || mode === 'signup') && password !== confirmation) throw new Error('Passwords do not match.');
      if (recovery) {
        const result = await client.auth.updateUser({ password });
        if (result.error) throw result.error;
        setPassword(''); setConfirmation(''); onRecovered();
      } else if (mode === 'forgot') {
        const result = await client.auth.resetPasswordForEmail(email.trim(), { redirectTo });
        if (result.error) throw result.error;
        setMessage('If an account exists for this email, a password reset link has been sent.');
      } else if (mode === 'signup') {
        const result = await client.auth.signUp({ email: email.trim(), password, options: { emailRedirectTo: redirectTo } });
        if (result.error) throw result.error;
        setPassword(''); setConfirmation('');
        setMessage('Check your email to confirm your account, then sign in. If you already have an account, use Sign in.');
      } else {
        const result = await client.auth.signInWithPassword({ email: email.trim(), password });
        if (result.error) throw result.error;
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Sign-in could not be completed. Please retry.'); }
    finally { setBusy(false); }
  }
  async function google() {
    setBusy(true); setError('');
    try {
      const result = await client.auth.signInWithOAuth({ provider: 'google', options: { redirectTo } });
      if (result.error) throw result.error;
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Google sign-in is unavailable.'); setBusy(false); }
  }
  return <AuthLayout><h1>{recovery ? 'Set a new password' : mode === 'signup' ? 'Create your account' : mode === 'forgot' ? 'Reset your password' : 'Welcome to IPShakti'}</h1><p>{recovery ? 'Choose a new password for your account.' : mode === 'forgot' ? 'We’ll email you a secure reset link.' : 'Sign in for source-backed Ayurveda innovation guidance.'}</p>
    {!recovery && mode !== 'forgot' && <><Button variant="outline" className="auth-wide" disabled={busy} onClick={() => void google()}>Continue with Google</Button><div className="auth-divider"><span>or continue with email</span></div></>}
    <form onSubmit={event => void submit(event)} className="auth-form">
      {!recovery && <label htmlFor="auth-email">Email<input className="auth-input" id="auth-email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={event => setEmail(event.target.value)} disabled={busy}/></label>}
      {(recovery || mode !== 'forgot') && <label htmlFor="auth-password">{recovery ? 'New password' : 'Password'}<input className="auth-input" id="auth-password" type="password" autoComplete={recovery || mode === 'signup' ? 'new-password' : 'current-password'} minLength={recovery || mode === 'signup' ? 8 : undefined} required value={password} onChange={event => setPassword(event.target.value)} disabled={busy}/>{(recovery || mode === 'signup') && <small>Use at least 8 characters.</small>}</label>}
      {(recovery || mode === 'signup') && <label htmlFor="auth-confirm">Confirm password<input className="auth-input" id="auth-confirm" type="password" autoComplete="new-password" minLength={8} required value={confirmation} onChange={event => setConfirmation(event.target.value)} disabled={busy}/></label>}
      {error && <p className="auth-notice" role="alert">{error}</p>}{message && <p className="auth-notice" role="status">{message}</p>}
      <Button className="auth-wide" type="submit" disabled={busy}>{busy && <LoaderCircle size={17} className="spin"/>}{recovery ? 'Save password' : mode === 'signup' ? 'Create account' : mode === 'forgot' ? 'Send reset link' : 'Sign in'}</Button>
    </form>
    {recovery ? <Button variant="ghost" className="auth-wide" disabled={busy} onClick={() => void client.auth.signOut({ scope: 'local' })}>Cancel and sign out</Button> : <div className="auth-links">{mode === 'login' && <button disabled={busy} onClick={() => switchMode('forgot')}>Forgot password?</button>}<button disabled={busy} onClick={() => switchMode(mode === 'login' ? 'signup' : 'login')}>{mode === 'login' ? 'New here? Create an account' : 'Already have an account? Sign in'}</button></div>}
    <p className="auth-footnote">Your chats are saved privately to your account.</p>
  </AuthLayout>;
}
