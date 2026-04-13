<!-- SPDX-FileCopyrightText: 2026 Bora Yarkın -->
<!-- SPDX-License-Identifier: GPL-3.0-only -->

# TODO

## Code Improvements (Prioritized)

- [ ] Fix stored XSS risk in live search dropdown rendering (`app/static/js/scripts.js` builds HTML from API strings without escaping).
- [ ] Fix contact form admin notification query (`User.query.filter_by(is_main_admin=True)` uses a property, not a DB column).
- [ ] Fix broken redirect after account deletion (`profile.delete_account` redirects to `main.home`, but the route is `main.index`).
- [ ] Add poll vote integrity: one-user-one-vote, voter tracking, and access/eligibility checks.
- [ ] Prevent category deletion from cascading into event data loss (current model relationships/foreign keys can delete events when deleting a category).
- [ ] Add `create_app(test_config=...)` (or equivalent) and apply config overrides before extension init so tests can use SQLite reliably.
- [ ] Update and expand tests (current tests are stale and fail before setup due to app config ordering; coverage is minimal).
- [ ] Remove `db.session.commit()` from model methods/helpers (`Notification.mark_as_read`, `send_notification`) and batch transactions at route/service boundaries.
- [ ] Make event registration/waitlist capacity checks transactional to prevent race-condition overbooking.
- [ ] Make scheduler execution safe in multi-process deployments (avoid duplicate jobs in debug reloader / multiple workers).
- [ ] Replace in-memory realtime broker with a shared backend for production reliability (cross-worker notifications/chat).
- [ ] Eliminate N+1 queries in notification/chat feeds (`notifications_feed`, `club_unread_counts`, club message feed user lookups).
- [ ] Refactor `report_routes.py` into services/helpers and stop flashing raw exception messages to end users.
- [ ] Validate report export date params consistently (avoid `datetime.strptime(...)` raising before `try` blocks).
- [ ] Filter search results by approval/visibility and add pagination/limits for HTML results.
- [ ] Harden all uploads/resources beyond extension checks (MIME/content validation, size limits, quotas, safer storage policy).
- [ ] Reduce app startup side effects (scheduler start + asset downloads inside app factory complicate tests and deployment startup).
- [ ] Consolidate frontend shared utilities (`toast`, fetch helpers, auth/realtime glue) to reduce duplicated JS logic.
- [ ] Replace legacy SQLAlchemy patterns (`Query.get`) and standardize time handling (`utcnow` vs `now`).
- [ ] Improve dependency reproducibility and DX (pin/lock dependencies, fix/remove missing sqlite seed script path in CLI).

## Feature Ideas (Big Upgrades)

- [ ] Redis-backed realtime notifications/chat (SSE/WebSocket) with multi-worker support and reliable delivery.
- [ ] Background job system + outbox pattern (RQ/Celery) for notifications, reminders, reports, and heavy tasks.
- [ ] Advanced event registration rules engine + automatic waitlist promotion.
- [ ] QR check-in progressive web app (mobile-first staff mode, offline queueing, duplicate-scan prevention).
- [ ] Full-text search/discovery upgrade (ranking, filters, pagination, saved searches, recommendations).
- [ ] Calendar integrations (ICS export/import, Google/Microsoft sync, recurring events).
- [ ] Moderation and workflow automation suite (approvals, escalations, richer audit trails).
- [ ] Public API + webhooks (token-based integrations, mobile/third-party clients).
- [ ] Analytics/BI upgrade (scheduled reports, cohorts, retention, benchmark dashboards, export history).
- [ ] SSO / enterprise identity integration (OIDC/SAML role mapping, optional provisioning).
- [ ] Multi-campus / multi-tenant support with scoped branding, permissions, and reporting.
- [ ] Payments/dues and ticketing support (if needed by clubs/events).

## Done

- [x] Fix SSE unread notification count detached-user crash by querying notifications via `user_id`.
- [x] Reminder notifications for near-term events via APScheduler.
