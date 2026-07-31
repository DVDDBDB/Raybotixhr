# plan.md — HR Consultancy Management Platform (Updated)

## 1) Objectives
- Deliver a production-ready platform to manage multiple client companies across **recruitment → onboarding → training/policies → payroll → offboarding**.
- Provide **reliable email workflows** (draft + edit + send) with company-level CC rules and configurable SMTP.
- Enforce **secure role-based access control (RBAC)** so staff see only what they’re assigned.
- Provide actionable **analytics**, including HR efficiency metrics and **recruitment cost analysis**.

**Current status:** Core platform is built and functional on FARM stack (FastAPI + React + MongoDB). Modules delivered: Dashboard, Companies, Recruitment (Kanban), Jobs, Calendar, Onboarding, Policies, Training, Offboarding, Payroll (India PF/ESI/TDS + Excel import + inline edits), File uploads (cloud), SMTP settings, Analytics. 

**New scope to implement:** “Phase 5” enhancements around training-to-new-hires emailing, onboarding list aging, company assignment + admin-approved transfer workflow, stricter RBAC UI behavior, and recruitment cost analytics.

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
2. HR staff see data for companies they’re assigned.
3. Upload resumes/offer letters to cloud storage.
4. Configure SMTP credentials in admin settings for real emailing.

### Implementation Steps (Completed)
- JWT login + ProtectedRoute.
- Admin user management UI.
- Company list already filters for staff by `assigned_company_ids`.
- Object storage integration and file uploads.
- SMTP settings UI and dispatch.

### Success Criteria (Met)
- RBAC enforced in core endpoints (companies/candidates/onboarding/dashboard).

---

## Phase 5 — Enhancements: Training to New Hires, Onboarding Aging, Company Assignment Transfers, RBAC UI Hardening, Recruitment Cost Analytics (PLANNED)

### 5.1 User Stories
1. As an HR staff member, I can **manually pick newly onboarded candidates** and send them a training email.
2. As HR staff, I see newly onboarded employees in a **Recent (30 days)** list, then they automatically move into **Active Employees**.
3. As Admin, I can **assign a company to a team member**; staff can request reassignment to another staff member, and Admin can approve/reject.
4. As staff, I can only view **assigned company details**; Admin can view everything; UI navigation should reflect restrictions.
5. As Admin/Manager, I can view **recruitment cost analysis** by company/user/date range based on time spent and hiring outcomes.

---

### 5.2 Backend Implementation Steps

#### A) User model extensions (cost analytics inputs)
- Extend `UserCreate/UserUpdate/UserOut` with:
  - `monthly_salary: float` (admin-managed)
  - `working_days_per_month: int` (default e.g., 26)
- Store in `users` collection; expose via admin endpoints.

#### B) Company assignment + transfer approval workflow
- Create new collection: `transfer_requests`:
  - `id`, `company_id`, `from_user_id`, `to_user_id`, `status` (pending|approved|rejected), `reason`, `requested_at`, `reviewed_at`, `reviewed_by`
- Add router: `/transfer-requests`
  - `POST /transfer-requests` (staff creates request for a company they are assigned)
  - `GET /transfer-requests` (admin sees all; staff sees their own requests)
  - `POST /transfer-requests/{id}/approve` (admin only) → updates company assignment in users (`assigned_company_ids`) accordingly
  - `POST /transfer-requests/{id}/reject` (admin only)
- Ensure all company-scoped endpoints enforce access:
  - For `staff/manager`: `company_id` must be in `assigned_company_ids` (or admin bypass)
  - Apply consistently to: companies detail, candidates, jobs, onboarding, training, policies, payroll, offboarding, files
  - (Note: some routers already filter for staff; Phase 5 will harden and standardize this across all routers.)

#### C) Onboarding aging: Recent vs Active Employees
- Add fields to onboarding docs (if not present):
  - `onboarded_at` (when onboarding becomes completed OR when joining date is set—define consistent rule)
  - `employee_status` (recent|active) OR compute dynamically via date filters
- Modify onboarding list endpoint:
  - `GET /onboardings?company_id=...&view=recent|active|all`
  - `recent`: onboarded/completed within last 30 days
  - `active`: older than 30 days
- Add a lightweight scheduled behavior:
  - Prefer **dynamic query** (no cron needed): recent/active derived by `onboarded_at` and current date.

#### D) Training: manually pick “new hires” recipients
- Add endpoint to fetch eligible onboarding emails:
  - `GET /onboardings/recent-recipients?company_id=...` → returns list of onboarded candidates in recent window
- Update training send endpoint to accept explicit recipient list (already supported via `recipients[]`), and frontend will use the new recipients endpoint.

#### E) Recruitment cost analytics
- Add endpoint: `GET /analytics/recruitment-cost`
  - Filters: `scope|start|end`, `company_id`, `user_id`
  - Inputs:
    - hires count: candidates moved to `stage=hired` within range (or onboardings created in range)
    - time spent: from activity logs (calls/interviews/emails/stage changes) + optional “time tracking” events
  - Output:
    - total_cost, cost_per_hire, hires_count
    - breakdown per staff, per company, per day/week
- Formula (as confirmed):
  - `daily_cost = monthly_salary / working_days_per_month`
  - `cost = daily_cost * days_spent`
  - `total_recruitment_cost = Σ cost` and derive `cost_per_hire = total_recruitment_cost / hires_count`
- Define “days_spent” approach:
  - MVP: convert activity counts into time via configurable weights (e.g., call=10m, interview=45m, email=8m) and then translate minutes→days
  - Optional upgrade: allow manual time entry per job/candidate

---

### 5.3 Frontend Implementation Steps

#### A) Training module: manual picker for newly onboarded
- In `Training.jsx`, replace “New hires (onboarding)” checkbox flow with:
  - “Pick onboarded recipients” button → opens modal
  - Shows onboarding recipients (recent 30 days) with search + multi-select
  - Selected recipients populate `recipients[]` for `/trainings/{id}/send`

#### B) Onboarding page: Recent vs Active tabs
- In `Onboarding.jsx`, add Tabs:
  - **Recent (30 days)** (default)
  - **Active Employees**
- Tab switches call:
  - `/onboardings?company_id=...&view=recent|active`
- Ensure record remains in DB and is visible elsewhere (company details/analytics).

#### C) Admin user management enhancements
- In `AdminUsers.jsx`:
  - Add fields for `monthly_salary` and `working_days_per_month`
  - Allow assigning companies for **manager and staff** (per user)

#### D) Transfer approvals UI
- Add new page: `AdminTransfers.jsx`
  - List pending transfer requests
  - Approve/Reject actions
  - Show history and audit fields
- Add a staff-side action:
  - On Companies page or Company Settings: “Request transfer” dialog

#### E) RBAC UI hardening
- Update `AppShell.jsx` navigation behavior:
  - Hide admin menu for non-admin (already)
  - Hide/disable company navigation items if company not assigned (should not appear because company switcher list is filtered, but enforce anyway)
- Ensure `Companies.jsx` reflects access:
  - Staff only sees assigned companies (already via backend)
  - Admin sees all companies

#### F) Recruitment cost analytics UI
- Extend `Analytics.jsx`:
  - New section: “Recruitment Cost”
  - Filters: company, staff, date range
  - Display: total cost, hires, cost/hire, per-staff table

---

### 5.4 Testing (end of phase)
- Backend API tests (integration):
  - Staff cannot access unassigned company endpoints (companies/candidates/jobs/onboarding/training/payroll/files)
  - Transfer request lifecycle: create → admin approve → assignment updates → access changes
  - Onboarding view=recent/active correctness
  - Recruitment cost endpoint returns consistent aggregates
- Frontend E2E smoke (Playwright / screenshot verification):
  - Staff account sees only assigned companies in switcher and list
  - Transfer request submission UI works
  - Admin approval queue works
  - Onboarding tabs show correct lists
  - Training recipient picker works and sends to selected users
  - Analytics displays recruitment cost section

### 5.5 Success Criteria
- Training emails can be sent to **manually selected newly onboarded recipients**.
- Onboarding list defaults to **Recent (30 days)** and older entries move to **Active Employees** view.
- Admin-managed company assignment and **admin-approved transfers** work with audit trail.
- Staff cannot view or operate on non-assigned companies; UI reflects restrictions.
- Recruitment cost analytics produces meaningful totals and breakdowns with filters.

---

## 3) Immediate Next Actions
1. Confirm the definition of `onboarded_at`:
   - Use onboarding `status=completed` timestamp, or joining date, or both (recommended: completed_at).
2. Confirm time-to-cost conversion weights for recruitment activities (calls/interviews/emails) or approve an MVP default.
3. Approve whether Managers behave like Admin (see all) or like Staff (assigned only). (Current implementation: managers see all companies; Phase 5 can enforce assigned-only if desired.)

---

## 4) Overall Success Criteria (Project)
- HR can manage multi-company pipelines with follow-ups, AI drafts, and reliable email sending.
- Hired → onboarding → training/policies → payroll → offboarding lifecycle is supported with timestamps and documents.
- Admin can manage users/roles/companies safely, including assignments and transfers.
- Analytics provides productivity metrics + recruitment cost insights with date-range filters.
