# Accounts

| Implemented | How |
|---|---|
| Google sign-in | Supabase OAuth with PKCE; Google credentials remain in Supabase. |
| Email signup/login | Supabase password auth; email confirmation is enabled on the team project. |
| Password recovery | Email reset link opens a new-password form at the app root. |
| Session restoration | Supabase JS restores and refreshes the browser session. |
| Sign-out | Clears the current browser session and in-memory chat; other devices remain signed in. |
| API protection | FastAPI validates the bearer token against Supabase `/auth/v1/user` before any chat inference. |

## Configuration

Set these in local `.env` and the Render service environment:

```dotenv
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_your_public_key
```

These two values are public client configuration, served at `/api/auth/config` at runtime. Never substitute a secret/service-role key. No Google client secret belongs in the repository or app environment.

The existing team project is `xommarllszldagpeeija`. API inspection confirmed Google/email providers enabled and email confirmation required. The production Site URL is `https://ipshakti.onrender.com/`.

| Supabase / Google setting | Value |
|---|---|
| Supabase Site URL | `https://ipshakti.onrender.com/` |
| Google authorized redirect URI | `https://xommarllszldagpeeija.supabase.co/auth/v1/callback` |
| Supabase local redirect allowlist, if using local development | `http://127.0.0.1:8000/` and/or `http://127.0.0.1:5173/` |

The app always requests a redirect to its current origin plus `/`. The production root already matches the configured Site URL. Local origins must be added separately before testing OAuth/email links locally. Google consent-screen audience/test-user restrictions and SMTP delivery are provider settings; the public key cannot change them. Email signup/reset needs working Supabase email delivery. Custom SMTP is recommended for a public launch; default email delivery is restricted.

## Request flow

1. Signed-out users see the login page. Google redirects through Supabase; email login returns a session.
2. Supabase JS manages PKCE, browser session persistence and token refresh.
3. Chat requests send `Authorization: Bearer <access token>`.
4. FastAPI checks the session with Supabase. Missing/invalid sessions return **401**; auth outages return **503**, without calling the answer pipeline.
5. Valid requests use the existing retrieval and answer pipeline unchanged.

Public health/readiness and source metadata remain public. The separate [chat history feature](chat-history.md) now stores conversations per account across refreshes and devices. Sign-out clears the displayed state, while saved chats remain in the account. Browser session storage contains auth tokens, never passwords; do not share tokens or log them.

## Evidence and remaining user checks

- Backend tests mock the Supabase transport to cover accepted sessions, malformed/expired tokens, anonymous rejection, provider outages and private-key non-disclosure.
- Full suite: **146 passed**. Frontend TypeScript and production build passed.
- Provider settings and Google authorization redirect were checked through HTTP, without completing personal Google sign-in.
- Verify on the live site: Google sign-in; email confirmation/login; reset link and new password; refresh session restoration; sign-out.
- Real email delivery and completed user OAuth are **not** proven by the automated checks. No test signup or reset email was sent.

Live API scripts now need a valid signed-in bearer token. For `scripts/evaluate_tricky_questions.py --live`, supply `IPShakti_AUTH_ACCESS_TOKEN` through a private process environment, then clear it afterward. Never place it on a command line, in reports, or in Git.
