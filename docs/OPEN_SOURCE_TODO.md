# Open Source TODO

This checklist tracks the work needed before publishing YiCase as an open source
project. Priorities are based on the current repository review.

## P0: Must Fix Before Public Release

- [ ] Add a real Alembic initial migration so a fresh database can be created.
- [ ] Fix generated API automation scripts so pytest, Postman, and Java exports
      are runnable.
- [ ] Fix `4xx` status assertions so renderers output valid executable checks.
- [ ] Add smoke tests for script export rendering.
- [ ] Gate `/auth/demo-login` behind an environment flag and keep it disabled by
      default in production.
- [ ] Refuse to start in production with the default `SECRET_KEY`.
- [ ] Remove uploaded SOW files from the repository and move safe samples under
      `examples/`.
- [ ] Run secret scanning with a tool such as gitleaks or trufflehog.

## P1: Product Workflow

- [ ] Add a Job center for generation, optimization, and scenario tasks.
- [ ] Persist generation `job_id` in the SOW wizard so refresh can resume
      polling.
- [ ] Add a "continue generation" path for modules created by "generate later".
- [ ] Allow users to edit parsed modules, requirement points, and priorities
      before confirming SOW import.
- [ ] Add merge/diff behavior for repeated SOW uploads to avoid duplicated
      modules and requirement points.
- [ ] Expose manual endpoint-to-requirement matching in the automation UI.
- [ ] Poll scenario generation by Job status instead of a fixed timer.
- [ ] Clear, replace, or version old business scenarios when regenerating.
- [ ] Return per-item success and failure details for batch execute/delete.
- [ ] Fix empty optional review comments so they are not treated as cancel.
- [ ] Support test case export scopes: selected cases, current filters, and all
      cases.

## P1: Security

- [ ] Add RBAC for AI configuration and other admin-level actions.
- [ ] Encrypt LLM API keys at rest or reference them from environment-managed
      secrets.
- [ ] Add SSRF protection for configurable AI provider `base_url` values.
- [ ] Escape user-generated content in printable HTML/PDF exports.
- [ ] Revisit JWT storage; prefer HttpOnly cookies or add a strict CSP as a
      short-term mitigation.
- [ ] Add login hardening: rate limits, audit events, and password strength
      validation.

## P2: Performance And Architecture

- [ ] Move workbench test case list filtering, sorting, and pagination to the
      backend.
- [ ] Add a dashboard aggregation API to avoid N+1 summary requests.
- [ ] Move SOW text extraction to a background Job.
- [ ] Add controlled module-level concurrency and LLM rate limiting.
- [ ] Rewrite project summary counts with SQL aggregation.
- [ ] Review indexes for common filters and joins.
- [ ] Split domain services more clearly across SOW, test cases, executions,
      interface automation, jobs, and AI configuration.

## P2: Open Source Operations

- [ ] Refresh README with real repository URLs, feature status, known limits, and
      quick-start instructions.
- [ ] Add `CONTRIBUTING.md`, `SECURITY.md`, issue templates, and PR templates.
- [ ] Add GitHub Actions for backend checks, frontend type-check/build, and
      Docker image build.
- [ ] Enable Dependabot, CodeQL, and GitHub secret scanning.
- [ ] Publish the first release as `v0.1.0-developer-preview`.
