# 13 - Release evaluation report

## Scope

This report covers the deterministic, synthetic-data release baseline. It is an
engineering verification report, not a claim of production model accuracy.
No real recordings, workplace transcripts, or remote model calls are used.

## Verification commands

The release baseline is checked with:

```bash
./scripts/verify_release.sh
```

The script verifies shell syntax, a fresh Alembic migration, backend lint/tests,
and the frontend typecheck/production build. The CI workflow runs the same
categories independently on every push and pull request.

## Current acceptance results

Last verified locally after Milestone 7 Steps 1–3:

| Area | Result | Evidence |
| --- | --- | --- |
| Backend behavior | 58 tests passed | `services/api/.venv/bin/pytest -q` |
| Backend lint | Passed | `services/api/.venv/bin/ruff check .` |
| Schema bootstrap | Passed through migration `0008_project_actions` | Fresh SQLite Alembic upgrade |
| Frontend type safety | Passed | `npm run typecheck` |
| Frontend production build | Passed | `npm run build` |
| Local startup | Passed | `scripts/start_local.sh` on isolated ports/data |
| Demo reset | Passed | `scripts/reset_demo.sh --yes` on isolated paths |

The backend test suite includes checks for:

- workspace-scoped evidence citations;
- deterministic supported and unsupported answers;
- repeated import and proposal acceptance idempotency;
- unknown owner/deadline preservation;
- append-only transcript corrections and project-action history;
- recording deletion and transcript cleanup;
- workspace isolation and invalid action transitions.

## Acceptance gates

For the synthetic baseline, the release must maintain:

1. Every returned citation resolves to a segment in the requested workspace.
2. Unsupported questions abstain rather than inventing an answer.
3. Repeated imports and repeated acceptance do not duplicate records or events.
4. Unknown owners, deadlines, speakers, and causal relationships remain unknown.
5. Recording deletion requires explicit confirmation and does not delete accepted project history.
6. External providers are never called unless a caller injects an authorized transport.

These are deterministic product safeguards, not empirical claims about future
probabilistic providers.

## Known limitations

- The fixture extraction baseline is not a representative language benchmark.
- Speaker diarization is deferred; unsupported speakers remain unlabeled.
- There is no multi-user authentication or role-based authorization yet.
- External integrations such as GitHub, Jira, and Linear are deferred.
- The frontend has no separate browser test runner; UI verification currently
  uses strict TypeScript, production build, and backend API integration tests.
- The current release target is local/self-hosted use, not public hosting.
