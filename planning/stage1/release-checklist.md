# Stage 1 release checklist

## Candidate

- Record branch/commit, effective non-secret profile, corpus release and SQL file hashes.
- Pass offline regressions and build. Run database isolation checks with `IPShakti_TEST_DATABASE=1`; the fixture targets `.env.staging` and requires staging identity.
- Run the secret audit. Keep private dotenv files, cached vectors, logs and user content out of git.
- Read the capability registry and failure register; do not expand legal claims to match a demo.
- Use 60 development cases for iteration. Do not inspect the ten held-out cases to tune prompts. Review/approval metadata must describe actual human work.

## Staging deployment

- Deploy `codex/stage1-foundation` to a separate free service. Never change production's service or `main` for this stage.
- Set `APP_ENV=staging`, confirmed staging project/reference, separate DB/Auth public config, team password and intended provider credentials.
- Keep `STAGING_LOCAL_HTTP=false` remotely. The process probe is `/healthz`; readiness remains protected.
- Check unauthorized HTML/API/docs access, `robots.txt`, noindex/no-store, gate login and a protected API without a bearer token.
- Check source release/count, actual embedding mode and private metrics. Provider configuration booleans are not readiness proof.
- Complete real sign-in and two-account UI acceptance separately; no browser automation is authorized in this task.

## Application rollback

- Preserve a known-good **gated staging** deploy/commit before replacing it.
- Roll back only the staging application to that revision and verify gate, health, auth boundary and release/profile.
- Restore the intended candidate and repeat those checks. Record deploy IDs, timestamps and results.
- This stage adds no application schema change beyond initializing existing versioned SQL in a separate database. An image rollback does not revert data or provider settings.
- Before any later database migration, prove compatibility and backup/restore independently. Never delete production records to simulate rollback.

The recorded Stage 1 rehearsal uses ordinary git reverts on the staging branch: verified initial release, verification-only candidate commit, exact previous source tree, then exact candidate tree again. Each selected deployment must be live before the next step; HTTP checks validate the restored gate/profile/index. This proves the source-based release recovery path. It does not simulate a functional failure, test Render's native image-rollback API or restore database data.

## Human acceptance

- Email sign-in/signup/reset delivery and callbacks.
- Google OAuth with the separate staging configuration.
- Create/reopen/rename/delete/export a chat; verify another account cannot see it.
- Confirm disabled optional endpoints fail cleanly. Enable one at a time for acceptance of voice, English speech and packaging review.
- Check keyboard, focus, mobile layout and reduced-motion behaviour.
- Record reviewer, tested build, device and outcome. A checked box without evidence is not a passed gate.
