# plan.md — HR Consultancy Management Platform

## 1) Objectives
- Deliver an MVP platform to manage multiple client companies across recruitment → onboarding → training/policies → payroll → offboarding.
- Prove the failure-prone core integrations early: AI drafting, India payroll calculations, and email sending (SMTP baseline + Gmail/Outlook OAuth readiness).
- Ship a clean, role-based HR workflow UI with follow-ups, tasks, analytics, and admin controls.

---

## Phase 1 — Core POC (Isolation) (must pass before app build)

### User Stories (POC)
1. As an HR user, I can generate a recruitment email draft from a stage + candidate context.
2. As an HR user, I can generate an HR policy draft and then edit it.
3. As payroll admin, I can compute PF/ESI/TDS for sample employees and verify totals.
4. As an HR user, I can send a test email via SMTP and see success/failure clearly.
5. As a developer, I can run one command and see deterministic POC outputs and logs.

### Implementation Steps
- Websearch/notes: best practices for (a) Gmail API OAuth installed-app/web-app flow, token refresh, scopes; (b) India PF/ESI rules/caps; (c) TDS slab assumptions + disclaimer.
- Create `test_core.py` (single script) proving:
  - Emergent LLM: prompt templates for (i) stage email, (ii) HR policy, (iii) training module.
  - Payroll engine: salary breakup → PF/ESI eligibility + computation + TDS (simplified slab-based, configurable).
  - Email: SMTP send (and a stubbed interface for OAuth providers; no UI yet).
- Define core data contracts (Pydantic models) used later by FastAPI:
  - Candidate, Company, EmailTemplate, PolicyDoc, TrainingProgram, PayrollEmployee, PayrollRun.
- “Fix until works”: iterate prompts (structure, tone, placeholders), payroll edge cases, SMTP errors.

### Success Criteria
- `test_core.py` runs cleanly, prints:
  - 3 AI outputs with consistent JSON/markdown sections.
  - Payroll totals matching expected fixtures for at least 5 sample employees.
  - SMTP email successfully delivered to a test inbox.

### Next Actions
- Ask user for: SMTP creds for POC (or use local test SMTP), and whether to prioritize Gmail or Outlook OAuth first.

---

## Phase 2 — V1 App Development (MVP, no OAuth/auth yet; core workflows first)

### User Stories (V1)
1. As an HR user, I can create a company and set default CC recipients.
2. As an HR user, I can add candidates, move them across stages, and set next follow-up date.
3. As an HR user, I can generate an email draft from the stage template/AI and send via SMTP.
4. As an HR user, I can convert a “Hired” candidate into an onboarding record with checklist + timestamps.
5. As an HR user, I can view a unified dashboard of follow-ups/tasks across all companies.

### Implementation Steps
**Backend (FastAPI + MongoDB)**
- Core modules + routes:
  - Companies: CRUD, default CC lists, email provider settings placeholders.
  - Recruitment: candidates CRUD, pipeline stage transitions, follow-up scheduling, activity timeline.
  - Templates: per-company editable templates per stage; variables registry.
  - AI service: endpoints wrapping Emergent LLM for draft generation (email/policy/training).
  - Email service: SMTP send endpoint; store sent message metadata.
  - Onboarding: employee profile + checklist items + timestamps; docs list.
  - Files: upload endpoint (object storage adapter + metadata in Mongo).
  - Dashboard: aggregated tasks (follow-ups due/overdue, next action, priority).
- Data model conventions:
  - Multi-tenant by `company_id` on all records; add indexes for (company_id, followup_date, stage).
  - Append-only activity log entries for candidate/onboarding timeline.

**Frontend (React + shadcn/ui + Tailwind)**
- Pages:
  - Company Switcher + Company Settings (CC list, templates, policy categories).
  - Recruitment Pipeline (kanban + table) with quick actions (move stage, set follow-up, draft email).
  - Candidate Profile (timeline, notes, files, email history, AI draft panel).
  - Onboarding (checklist + docs + email draft/send).
  - Dashboard (tasks list, filters, priority).
- UX essentials:
  - Fast search + filters (company, stage, due date, owner).
  - Clear status chips (due today/overdue) and next-action dropdown.

**Testing (end of phase)**
- Run `testing_agent_v3` end-to-end:
  - company → candidate → stage move → AI draft → SMTP send → hire → onboarding checklist → dashboard tasks.

### Success Criteria
- V1 supports multi-company recruitment + onboarding with AI drafts and SMTP sending.
- Dashboard reliably shows due/overdue follow-ups.
- File upload works (upload + view link/preview metadata).

### Next Actions
- Checkpoint with user to confirm UX and templates before adding auth + OAuth.

---

## Phase 3 — Expand to Policies/Training/Offboarding + Payroll MVP + Analytics

### User Stories
1. As an HR manager, I can maintain per-company HR policies with versions and AI-assisted drafting.
2. As an HR user, I can create a training program and email it to all or selected staff.
3. As an HR user, I can manage offboarding with an exit checklist and generated letters.
4. As payroll admin, I can run monthly payroll for a company and generate printable payslips.
5. As a manager, I can see analytics for calls/interviews/onboarding by date range.

### Implementation Steps
- Policies:
  - Policy library by category; AI generate/edit; version history + publish status.
- Training:
  - Programs + assignments to employees; bulk email via SMTP; track completion status.
- Offboarding:
  - Exit workflow + document templates (experience/relieving/no-dues) + timeline.
- Payroll (India MVP):
  - Employee salary structure; PF/ESI eligibility; TDS (configurable); payroll run freeze; payslip PDF/print view.
  - Bank/payment report export (CSV + printable email view).
- Analytics:
  - Event tracking (calls/interviews/emails/onboarding steps); dashboard widgets + date filters.
- Testing:
  - `testing_agent_v3`: policies/training/offboarding/payroll run + exports.

### Success Criteria
- Payroll run produces consistent totals and export artifacts.
- Training and policy emails can be sent in bulk without UI freezes/errors.
- Analytics filters match stored activity events.

---

## Phase 4 — Authentication + Role-Based Access + Gmail/Outlook OAuth Email Sending

### User Stories
1. As an admin, I can create users, assign roles, revoke access, and reset passwords.
2. As HR staff, I only see data for companies I’m assigned to.
3. As a user, I can connect Gmail or Outlook and send emails from my account.
4. As a manager, I can enforce CC rules per company (directors/managers always CC).
5. As admin, I can delete companies/candidates and optionally reset timelines with audit logging.

### Implementation Steps
- Auth:
  - JWT login, bcrypt passwords; RBAC middleware; per-company assignments.
- OAuth email providers:
  - Gmail API + Microsoft Graph: connect, store encrypted tokens, refresh flow, per-user provider selection.
  - Unified email interface: draft → send via SMTP or OAuth provider; store message + thread id.
- Admin:
  - Admin console for user + company lifecycle; soft delete + audit trail.
- Testing:
  - `testing_agent_v3`: auth flows, permissions, OAuth connect (where feasible), fallback to SMTP.

### Success Criteria
- RBAC prevents unauthorized access (verified via tests).
- OAuth email sending works end-to-end in at least one provider (Gmail or Outlook) with token refresh.
- SMTP fallback remains functional.

---

## 3) Immediate Next Actions
1. Confirm which OAuth provider to implement first (Gmail vs Outlook) and obtain app registration details later (client id/secret, redirect URIs).
2. Provide a test SMTP configuration (or approval to use a local/dev SMTP) for Phase 1.
3. Approve simplified TDS approach for MVP (configurable slabs; final payroll compliance may require CA validation).

---

## 4) Overall Success Criteria (Project)
- HR can manage multi-company pipelines with follow-ups, AI drafts, and reliable email sending.
- Hired → onboarding → payroll → offboarding lifecycle is supported with timelines and documents.
- Admin can manage users/roles/companies safely with audit logs.
- Analytics provides actionable productivity metrics with date-range filters.
