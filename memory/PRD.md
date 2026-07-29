# HR Compass - HR Consultancy Management Platform

Full-stack SaaS platform (FastAPI + React + MongoDB + Emergent object storage + Emergent LLM) that lets an HR consultancy manage HR services for multiple client companies from one calm workspace.

## Phase 3 additions (latest)

### Job Requirements per company
- Create job requirements (title, positions_count, department, location, experience & CTC ranges, skills, priority)
- AI-drafted job description (Emergent LLM, markdown output)
- Send for approval email (auto-populates directors + company default CC, tracks approval_history)
- Approve / Close / Reopen buttons (status: draft, pending_approval, approved, closed)
- Job requirement drawer with applicant list sorted by AI fit score
- Auto-close when positions_filled >= positions_count
- Candidate registration position dropdown shows only APPROVED (open) job requirements

### AI Candidate Rating
- POST /api/ai/rate-candidate: AI reads resume text + job requirement, returns score, reasoning, strengths, gaps
- Combined_score = 0.85 * AI + 0.15 * keyword coverage (as tiebreaker)
- Persisted on candidate as `ai_rating` + `rating_detail`

### Cloud file storage (Emergent object storage)
- POST /api/files/upload multipart form for candidates / onboarding / offboarding
- GET /api/files/{fid}/download?auth=<token>
- Soft delete + attachments list on parent entity
- Resume uploader in candidate drawer, document uploader in onboarding drawer

### Dynamic SMTP configuration
- Stored in `app_settings.smtp` in MongoDB (no restart, updatable from Admin UI)
- Admin UI: Settings & Templates > Email delivery tab
- Toggle enabled, host/port/user/password/from/TLS
- "Send test" button uses saved config
- All send endpoints (jobs approval, training bulk email, payroll reports, candidate emails) return status='queued' when disabled and status='sent' when active

### Calendar view
- GET /api/calendar/events with start/end/company_id filters
- Aggregates candidate follow-ups + onboarding checkpoints
- Full month grid with overdue highlighting, priority coloring, click-through to entity

### Payroll enhancements
- Excel bulk import (`.xlsx`): POST /api/payroll/employees/import with all standard columns
- Monthly editor UI with per-employee overtime, extra allowance, extra deduction, leaves, LoP days
- LoP auto-deducts as (basic+HRA)/30 * days
- Preview payout live-computes with overrides applied
- Edit run entry endpoint for in-place deductions edit
- Email payroll full report to company (auto CC)
- Email bank-only summary (name, bank details, net amount)

### Hired candidate workflow
- Moving candidate to "hired" clears next_followup_date & next_action so it drops off the follow-up list
- Simultaneously auto-creates Onboarding record (which is already surfaced on the dashboard tasks)
- Auto-increments jobs.positions_filled; job auto-closes when target reached

### AI drafts save-as-template
- Every AI email draft has a "Save as template" button that persists it in `email_templates` for reuse

### UX polish
- Policies and Training close editor after Save, revealing the full list
- Candidate create dialog: job requirement dropdown restricts to approved/open positions; auto-fills role_applied
- Sidebar navigation gained "Calendar" (global) and "Job Requirements" (company workspace)

## Test coverage
- Phase 2 backend: 49 endpoints, both critical bugs fixed after testing.
- Phase 3 backend: 29 endpoints, 100% pass on iteration 1 (see /app/test_reports/iteration_2.json).

## Credentials & data
- Admin: `admin@hrcompass.io` / `Admin@123` (auto-seeded)
- EMERGENT_LLM_KEY set in `backend/.env` for AI drafting + rating
- Object storage auto-initialized at startup via Emergent
- Demo company: Acme Fintech with 2 approved job requirements and 4 payroll employees
