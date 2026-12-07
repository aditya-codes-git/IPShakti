# Account settings

Open the avatar/name menu at the bottom of the sidebar → **Account settings**.

| Section | Working controls |
|---|---|
| Profile | Display name, email change, pending email, account dates, verified-email state and sign-in methods. |
| Security | Set/change password, current-password field, optional email security code, reset email, sign out other sessions or all sessions. |
| Preferences | Light/dark appearance, three chat text sizes, default jurisdiction and answer language. Preview immediately; Save persists preferences to the account. |
| Data | Download all owned chats as JSON; clear owned history after typing `DELETE ALL CHATS`. |

- Profile/preferences use Supabase `auth.updateUser`. Editable metadata affects display/preferences only, never authorisation.
- Email changes, reset links and security codes follow Supabase confirmation and email-delivery policies. They can be subject to provider limits.
- Session sign-out revokes refresh sessions. Already issued access tokens expire on their normal schedule.
- Exports stream owned rows from a PostgreSQL cursor; full history is not loaded into Render memory at once.
- Bulk delete checks the verified user ID, requires exact confirmation and cascades only that user's saved turns. The account itself stays active.
- Account deletion, authenticator MFA and an individual device inventory are not implemented. No incomplete controls for these are shown.

## Validation

Backend tests cover export isolation, Unicode/JSON escaping, saved response completeness, empty exports, confirmation enforcement, no user-ID overrides, cascade deletion and preservation of another account's chats. Database test changes are rolled back.

Full suite with database checks enabled: **157 passed**. Frontend production build passed.

The frontend production build checks TypeScript/SDK compatibility. Real profile/email/password/session changes are not performed against a person's account by the test suite. Email delivery and signed-in UI interaction remain user checks; no browser automation is used.
