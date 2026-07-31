# plan.md — HR Consultancy Management Platform (Updated)

## 1) Objectives
- Deliver a production-ready platform to manage multiple client companies across **recruitment → onboarding → training/policies → payroll → offboarding**.
- Provide **reliable email workflows** (draft + edit + send) with company-level CC rules and configurable SMTP.
- Enforce **secure role-based access control (RBAC)** so team members see only what they’re assigned, with admin oversight and auditable reassignment.
- Provide actionable **analytics**, including HR efficiency metrics and **recruitment cost analysis**.

**Current status:** Core platform is built and functional on FARM stack (FastAPI + React + MongoDB). Modules delivered: Dashboard, Companies, Recruitment (Kanban), Jobs, Calendar, Onboarding, Policies, Training, Offboarding, Payroll (India PF/ESI/TDS + Excel import + inline edits), File uploads (cloud), SMTP settings, Analytics.

**Phase 5 status:** ✅ **Completed and tested** (Backend 42/42 tests passing; Frontend smoke-verified via screenshots + flows). Includes:
- Training emails to **manually selected newly onboarded** recipients
- Onboarding list aging **Recent (30 days)** → **Active** (dynamic view)
- Admin company assignment + **admin-approved transfer requests**
- RBAC hardened across company-scoped endpoints + UI nav reflects permissions
- Recruitment cost analytics with date/company/team filters

---

## Phase 1 — Core POC (Isolation) (COMPLETED)

### User Stories (POC)
1. Generate recruitment email draft from candidate + stage.
2. Generate HR policy draft and edit it.
3. Compute PF/ESI/TDS for sample employees.
4. Send a test email via SMTP with clear success/failure.
5. Run a single script to validate POC outputs.

### Implementation Steps (Completed)
- Implemented LLM drafting for recruitment emails/policies/training.
- Implemented payroll computation engine and validated sample flows.
- Implemented SMTP sending and stored send metadata.

### Success Criteria (Met)
- POC outputs and SMTP delivery verified.

---

## Phase 2 — V1 App Development (MVP workflows) (COMPLETED)

### User Stories (V1)
1. Create a company and set default CC recipients.
2. Add candidates, move stages, set follow-ups.
3. Generate and send email drafts.
4. Convert “Hired” candidates into onboarding with timestamps + checklists.
5. View unified dashboard tasks.

### Implementation Steps (Completed)
**Backend (FastAPI + MongoDB)**
- Companies CRUD + default CC.
- Candidates CRUD + stage pipeline + follow-up scheduling + timeline.
- Templates module.
- Dashboard aggregated tasks.

**Frontend (React + shadcn/ui + Tailwind)**
- Company management + recruitment workflow + onboarding workflow + dashboard.

### Success Criteria (Met)
- End-to-end recruitment → onboarding → dashboard tasks verified.

---

## Phase 3 — Policies/Training/Offboarding + Payroll + Analytics (COMPLETED)

### User Stories
1. Maintain per-company HR policies with AI drafting and versioning.
2. Create training programs and email them.
3. Manage offboarding with checklist + letters.
4. Run monthly payroll with India rules; export/print/email bank & company reports.
5. Analytics for calls/interviews/emails/onboarding/payroll with date filters.

### Implementation Steps (Completed)
- Policies: create/edit/version history.
- Training: create/edit + bulk email via SMTP; send history tracked.
- Offboarding: workflow + templates and timeline.
- Payroll: employees, Excel import, payroll runs, print views, email reports; inline entry editing.
- Analytics: activity tracking, per-day and per-staff summaries.

### Success Criteria (Met)
- Payroll and training email flows work; analytics filters available.

---

## Phase 4 — Authentication + Role-Based Access + SMTP Settings + Cloud Uploads (COMPLETED)

### User Stories
1. Admin can create users, assign roles, revoke/reset access.
2. HR team members see data for companies they’re assigned.
3. Upload resumes/offer letters to cloud storage.
4. Configure SMTP credentials in admin settings for real emailing.

### Implementation Steps (Completed)
- JWT login + ProtectedRoute.
- Admin user management UI.
- Object storage integration and file uploads.
- SMTP settings UI and dispatch.

### Success Criteria (Met)
- Authentication and company-level access control work end-to-end.

---

## Phase 5 — Team & Cost Intelligence: Training to New Hires, Onboarding Aging, Company Assignment Transfers, RBAC UI Hardening, Recruitment Cost Analytics (COMPLETED ✅)

### 5.1 User Stories (Delivered)
1. As an HR team member, I can **manually pick newly onboarded candidates** and send them a training email.
2. As HR staff, I see newly onboarded employees in a **Recent (30 days)** list, then they move into **Active Employees** (still stored in DB).
3. As Admin, I can **assign companies to team members**; staff can request reassignment to another member; Admin can approve/reject.
4. As staff/manager, I can only view **assigned company details**; Admin can view everything; UI navigation reflects restrictions.
5. As Admin/Manager, I can view **recruitment cost analysis** by company/user/date range based on time spent and hiring outcomes.

---

### 5.2 Backend Implementation Steps (Completed)

#### A) User model extensions (cost analytics inputs)
- Extended `UserCreate/UserUpdate/UserOut` with:
  - `monthly_salary: float` (admin-managed)
  - `working_days_per_month: int` (default 26)
- Stored in `users` collection; exposed via admin CRUD endpoints.

#### B) Company assignment + transfer approval workflow
- Created `transfer_requests` collection:
  - `id`, `company_id`, `from_user_id`, `to_user_id`, `status` (pending|approved|rejected), `reason`, `requested_at`, `reviewed_at`, `reviewed_by`, `review_note`
- Added router: `/api/transfer-requests`
  - `POST /transfer-requests` (staff/manager creates request for an assigned company)
  - `GET /transfer-requests` (admin sees all; non-admin sees own inbound/outbound)
  - `POST /transfer-requests/{id}/approve` (admin only) → updates `assigned_company_ids`
  - `POST /transfer-requests/{id}/reject` (admin only)
  - `DELETE /transfer-requests/{id}` cancel pending
  - `GET /transfer-requests/teammates` helper list for UI selection

#### C) RBAC hardening across all company-scoped endpoints
- Implemented shared helpers:
  - `assert_company_access(user, company_id)`
  - Standardized filtering for non-admin via assigned company list
- Enforced on:
  - `companies`, `candidates` (including POST create), `jobs`, `onboardings`, `policies`, `trainings`, `offboardings`, `payroll` (employees + runs)

#### D) Onboarding aging: Recent vs Active Employees (dynamic)
- Updated onboarding list endpoint:
  - `GET /api/onboardings?company_id=...&view=recent|active|all`
- Added:
  - Derived `onboarded_at` and `employee_status` (`recent` if within last 30 days else `active`)
  - No cron required (computed dynamically from date cutoff)
- Added recipient source endpoint:
  - `GET /api/onboardings/recent-recipients?company_id=...`

#### E) Training: manual selection of “new hires” recipients
- Frontend uses `recent-recipients` to populate a picker; training send endpoint already supports `recipients[]`.

#### F) Recruitment cost analytics
- Added endpoint: `GET /api/analytics/recruitment-cost`
  - Filters: `scope|start|end`, `company_id`, `user_id`
  - Outputs: totals (total_cost, cost_per_hire, hires_count, total_days_spent, activities_count) + per_staff + per_company
- Formula:
  - `daily_cost = monthly_salary / working_days_per_month`
  - `cost = (minutes_spent / 60) * (daily_cost / 8)`
  - `cost_per_hire = total_cost / hires_count`
- MVP time estimation:
  - Uses activity log weights (calls/interviews/emails/stage changes/other events) → minutes → days

---

### 5.3 Frontend Implementation Steps (Completed)

#### A) Training module: manual picker for newly onboarded
- In `Training.jsx`:
  - Added **Pick from recent onboardings** dialog with search + multi-select
  - Selected recipients displayed as removable badges
  - Works alongside **All staff** toggle

#### B) Onboarding page: Recent vs Active tabs
- In `Onboarding.jsx`:
  - Added tabs: **Recent (30 days)** / **Active employees** / **All**
  - Employee status badge displayed

#### C) Admin user management enhancements
- In `AdminUsers.jsx`:
  - Added salary + working-days display column
  - Added dialogs:
    - Salary edit (₹ icon)
    - Assign companies (building icon)

#### D) Transfer approvals UI
- Added `AdminTransfers.jsx`:
  - Pending/Approved/Rejected/All tabs
  - Admin can approve/reject with note
  - Non-admin can see “My Transfer Requests” and cancel pending

#### E) RBAC UI hardening
- Updated `AppShell.jsx` navigation:
  - Admin sees admin section including Transfer Requests
  - Non-admin sees “My Transfer Requests” entry
- Updated `Companies.jsx`:
  - Add company action only for admin
  - Non-admin sees transfer request action on company cards

#### F) Recruitment cost analytics UI
- Updated `Analytics.jsx`:
  - Added team member filter
  - Added “Recruitment cost analysis” section:
    - 4 stat cards (Total cost, Cost/hire, Hires in range, Days spent)
    - Per-staff cost table
    - Per-company hires table

---

### 5.4 Testing (Completed)
- Backend integration tests: ✅ 42/42 passing (includes RBAC + transfers + onboarding views + training send + cost analytics)
- Frontend smoke verification: ✅ screenshots validate AdminUsers, AdminTransfers, Analytics recruitment cost section; core navigation works.
- Post-test fix applied: ✅ Added RBAC enforcement in `POST /api/candidates` using `assert_company_access`.

### 5.5 Success Criteria (Met ✅)
- Training emails can be sent to **manually selected newly onboarded recipients**.
- Onboarding list defaults to **Recent (30 days)** and older entries are available via **Active Employees** view.
- Admin-managed company assignment and **admin-approved transfers** work with audit trail.
- Staff cannot view or operate on non-assigned companies; UI reflects restrictions.
- Recruitment cost analytics produces meaningful totals and breakdowns with filters.

---

## 3) Immediate Next Actions
All requested functionality is implemented and verified.

Optional post-launch improvements (nice-to-have):
1. Make recruitment activity weights admin-configurable via UI (instead of hardcoded defaults).
2. Add optional manual time entry per job/candidate to improve cost precision.
3. Add notifications (email/in-app) for transfer request submitted/approved/rejected.
4. Add background job to snapshot analytics for faster reporting on large datasets.

---

## 4) Overall Success Criteria (Project)
- HR can manage multi-company pipelines with follow-ups, AI drafts, and reliable email sending.
- Hired → onboarding → training/policies → payroll → offboarding lifecycle is supported with timestamps and documents.
- Admin can manage users/roles/companies safely, including assignments and transfers.
- Analytics provides productivity metrics + recruitment cost insights with date-range filters.
