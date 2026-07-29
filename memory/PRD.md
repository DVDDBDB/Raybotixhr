# HR Compass - HR Consultancy Management Platform

Full-stack SaaS platform (FastAPI + React + MongoDB) that lets an HR consultancy manage HR services for multiple client companies from one calm workspace.

## What's built (Phase 1 + Phase 2 complete)

### Core proven in isolation (POC)
- AI drafting (recruitment email, HR policy, training module, letters) via Emergent LLM (`emergentintegrations`)
- India payroll engine: PF (12% of basic, capped at 15k wage ceiling), ESI (0.75% if gross <= 21k), TDS (FY25-26 new + old regime), professional tax
- Fixtures cover: intern, mid-engineer, senior, director. All pass.

### Backend (FastAPI + Motor)
- JWT auth with bcrypt password hashing; roles: `admin`, `manager`, `staff`
- Auto-seeded default admin: `admin@hrcompass.io` / `Admin@123`
- Companies CRUD with cascade delete, directors, default CC recipients
- Candidates with stages (sourced/screening/interview/offer/hired/rejected), priorities (P0/P1/P2), next actions, follow-up dates, timeline, activity log
- Auto-creates Onboarding record when candidate moves to "hired"
- Onboarding + Offboarding with timestamped checklists (default checklists editable in admin settings), timeline, letter storage
- HR Policies with markdown content and version history
- Training programs with bulk-email send (all staff / new hires / custom recipients)
- Payroll India: employees CRUD, payslip compute, monthly payroll runs with totals, printable payslip + bank payment CSV/print
- Dashboard aggregations: KPIs, task list with overdue detection, pipeline distribution
- Analytics: activity per day, per staff efficiency, KPI breakdown, custom date ranges
- Admin: user CRUD, revoke/activate, reset password, delete company/candidate, reset entity timeline
- AI drafting endpoints for emails, policies, training, letters
- Email send with company default CC applied automatically (SMTP-ready; captures drafts when SMTP not configured)

### Frontend (React 19 + Tailwind + shadcn/ui + recharts)
- Beautiful Login page with brand panel and demo creds
- App shell with left sidebar, company switcher, global + workspace navigation, user menu
- Dashboard: 7 KPI cards, upcoming task cards (with overdue detection), pipeline bar chart, full candidate table
- Companies list + create dialog with directors/CC editor + delete with cascade
- Recruitment: Kanban (drag & drop across stages) + list view + AI email drawer per candidate
- Candidate drawer: stage/priority/next-action inline editing, one-click log call/interview/note, timestamped timeline
- Onboarding: timestamped checklist toggles, next follow-up date, AI-drafted offer/experience/relieving/no-dues letters
- HR Policies: sidebar-selected editor with AI draft, save (creates version history), markdown editing
- Training: AI draft, bulk send to all staff / new hires / extra recipients with CC support
- Offboarding: exit checklist, AI-drafted letters saved to record
- Payroll: employee dialog with full salary structure + statutory flags, month/year runner, printable payslip + bank payment advice with CSV download
- Analytics: today/week/month/custom date range, activity-per-day line chart, per-staff bar chart, leaderboard table
- Admin Users: create manager/staff, assign companies, change role/password, revoke/activate, delete
- Admin Settings: global + per-company templates, editable default checklists, SMTP config instructions

## Design system
- Calm, dense enterprise SaaS aesthetic (Linear/Notion vibe)
- Space Grotesk display + Figtree body
- Teal primary, amber accents, subtle wash on page headers
- Sticky headers, responsive sidebar with mobile sheet
- Print-optimised payslip + bank report pages

## Notes
- SMTP intentionally not configured: emails captured as drafts with full recipient logs (surfaced in timeline & analytics). Configure `SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASS/SMTP_FROM/SMTP_TLS` in `backend/.env` to enable actual delivery.
- Emergent LLM key set in `backend/.env`; using `gpt-5.4` for drafting.
- Admin creds are printed in the login card for easy testing; rotate before production.
