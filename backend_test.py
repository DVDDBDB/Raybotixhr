"""
Comprehensive Backend API Testing for HR Consultancy Platform

Tests all endpoints:
- Auth (login, get current user)
- Companies (CRUD with directors + default_cc_emails, cascade delete)
- Candidates (CRUD, stage change to 'hired' auto-creates Onboarding, timeline)
- Onboarding (create, checklist toggle with timestamp/actor, follow-up)
- Policies (CRUD with versioning - PATCH snapshots to history)
- Training (CRUD, send with aggregated recipients - SMTP not configured = queued)
- Offboarding (create, checklist toggle, letter save)
- Payroll (employee CRUD, payslip computation, monthly runs with breakdown)
- AI endpoints (draft-email, draft-policy, draft-training, draft-letter)
- Email service (send with auto-CC, timeline update - queued status expected)
- Dashboard (summary with scope filters, candidates list)
- Analytics (summary with scope filters, per_staff, per_day)
- Admin (user CRUD, role changes, password reset, revoke/activate/delete, timeline reset - admin-only)

Run:
    cd /app && python backend_test.py
"""
import requests
import sys
import json
from datetime import datetime, date
from typing import Optional, Dict, Any

# Public endpoint
BASE_URL = "https://hr-command-71.preview.emergentagent.com/api"

# Test credentials (auto-seeded)
ADMIN_EMAIL = "admin@hrcompass.io"
ADMIN_PASSWORD = "Admin@123"


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'


class BackendTester:
    def __init__(self):
        self.token: Optional[str] = None
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.current_user: Optional[Dict] = None
        
        # Store created resources for cleanup and further testing
        self.created_company_id: Optional[str] = None
        self.created_candidate_id: Optional[str] = None
        self.created_onboarding_id: Optional[str] = None
        self.created_policy_id: Optional[str] = None
        self.created_training_id: Optional[str] = None
        self.created_offboarding_id: Optional[str] = None
        self.created_payroll_employee_id: Optional[str] = None
        self.created_payroll_run_id: Optional[str] = None
        self.created_user_id: Optional[str] = None
        self.created_loan_id: Optional[str] = None
        self.acme_company_id: Optional[str] = None

    def log(self, message: str, color: str = Colors.RESET):
        print(f"{color}{message}{Colors.RESET}")

    def test(self, name: str, method: str, endpoint: str, expected_status: int,
             data: Optional[Dict] = None, headers: Optional[Dict] = None,
             validate_fn: Optional[callable] = None, timeout: int = 30) -> tuple[bool, Any]:
        """Run a single API test"""
        url = f"{BASE_URL}/{endpoint}"
        req_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            req_headers['Authorization'] = f'Bearer {self.token}'
        
        if headers:
            req_headers.update(headers)

        self.tests_run += 1
        self.log(f"\n[{self.tests_run}] Testing: {name}", Colors.BLUE)
        self.log(f"    {method} {endpoint}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=req_headers, timeout=timeout)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=req_headers, timeout=timeout)
            elif method == 'PATCH':
                response = requests.patch(url, json=data, headers=req_headers, timeout=timeout)
            elif method == 'DELETE':
                response = requests.delete(url, headers=req_headers, timeout=timeout)
            else:
                raise ValueError(f"Unsupported method: {method}")

            # Check status code
            status_ok = response.status_code == expected_status
            
            # Try to parse JSON response
            try:
                response_data = response.json()
            except Exception:
                response_data = {"raw": response.text}

            # Run custom validation if provided
            validation_ok = True
            validation_msg = ""
            if validate_fn and status_ok:
                validation_ok, validation_msg = validate_fn(response_data)

            success = status_ok and validation_ok
            
            if success:
                self.tests_passed += 1
                self.log(f"    ✅ PASSED - Status: {response.status_code}", Colors.GREEN)
                if validation_msg:
                    self.log(f"    {validation_msg}", Colors.GREEN)
            else:
                self.tests_failed += 1
                self.log(f"    ❌ FAILED", Colors.RED)
                if not status_ok:
                    self.log(f"    Expected status {expected_status}, got {response.status_code}", Colors.RED)
                if not validation_ok:
                    self.log(f"    Validation failed: {validation_msg}", Colors.RED)
                self.log(f"    Response: {json.dumps(response_data, indent=2)[:500]}", Colors.YELLOW)

            return success, response_data

        except Exception as e:
            self.tests_failed += 1
            self.log(f"    ❌ FAILED - Exception: {str(e)}", Colors.RED)
            return False, {}

    # ========================================================================
    # AUTH TESTS
    # ========================================================================
    def test_auth_login_valid(self):
        """Test POST /api/auth/login with valid credentials"""
        success, data = self.test(
            "Auth: Login with valid credentials",
            "POST",
            "auth/login",
            200,
            data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
            validate_fn=lambda d: (
                "access_token" in d and "user" in d,
                f"Got token and user: {d.get('user', {}).get('email')}"
            )
        )
        if success and "access_token" in data:
            self.token = data["access_token"]
            self.current_user = data.get("user")
        return success

    def test_auth_login_invalid(self):
        """Test POST /api/auth/login with invalid credentials"""
        return self.test(
            "Auth: Login with invalid credentials",
            "POST",
            "auth/login",
            401,
            data={"email": ADMIN_EMAIL, "password": "WrongPassword123"}
        )[0]

    def test_auth_get_me(self):
        """Test GET /api/auth/me returns current user profile"""
        return self.test(
            "Auth: Get current user profile",
            "GET",
            "auth/me",
            200,
            validate_fn=lambda d: (
                d.get("email") == ADMIN_EMAIL and d.get("role") == "admin",
                f"User: {d.get('email')} (role: {d.get('role')})"
            )
        )[0]

    # ========================================================================
    # COMPANIES TESTS
    # ========================================================================
    def test_companies_create(self):
        """Test POST /api/companies - create company with directors + default_cc_emails"""
        success, data = self.test(
            "Companies: Create company with directors and default_cc_emails",
            "POST",
            "companies",
            200,  # API returns 200 instead of 201
            data={
                "name": "Test Tech Solutions",
                "industry": "Technology",
                "address": "123 Test Street, Bangalore",
                "gst": "29ABCDE1234F1Z5",
                "pan": "ABCDE1234F",
                "directors": [
                    {"name": "John Doe", "email": "john@testtech.com", "role": "CEO"},
                    {"name": "Jane Smith", "email": "jane@testtech.com", "role": "CTO"}
                ],
                "default_cc_emails": ["hr@testtech.com", "admin@testtech.com"],
                "notes": "Test company for API testing"
            },
            validate_fn=lambda d: (
                "id" in d and len(d.get("directors", [])) == 2 and len(d.get("default_cc_emails", [])) == 2,
                f"Company created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_company_id = data["id"]
        return success

    def test_companies_list(self):
        """Test GET /api/companies - list companies"""
        return self.test(
            "Companies: List all companies",
            "GET",
            "companies",
            200,
            validate_fn=lambda d: (
                isinstance(d, list) and len(d) > 0,
                f"Found {len(d)} companies"
            )
        )[0]

    def test_companies_patch(self):
        """Test PATCH /api/companies/{id} - update company"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        return self.test(
            "Companies: Update company",
            "PATCH",
            f"companies/{self.created_company_id}",
            200,
            data={"industry": "FinTech", "notes": "Updated industry"},
            validate_fn=lambda d: (
                d.get("industry") == "FinTech",
                "Company updated successfully"
            )
        )[0]

    # ========================================================================
    # CANDIDATES TESTS
    # ========================================================================
    def test_candidates_create(self):
        """Test POST /api/candidates - create candidate with all fields"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Candidates: Create candidate with all fields",
            "POST",
            "candidates",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "name": "Rahul Kumar",
                "email": "rahul.kumar@example.com",
                "phone": "+91-9876543210",
                "role_applied": "Senior Backend Engineer",
                "source": "LinkedIn",
                "stage": "sourced",
                "priority": "p1",
                "next_action": "call",
                "next_followup_date": "2025-08-20",
                "expected_ctc": 1800000,
                "current_ctc": 1500000,
                "experience_years": 5.5,
                "notes": "Strong Python and FastAPI experience"
            },
            validate_fn=lambda d: (
                "id" in d and d.get("name") == "Rahul Kumar",
                f"Candidate created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_candidate_id = data["id"]
        return success

    def test_candidates_timeline_log(self):
        """Test POST /api/candidates/{id}/timeline - log call/interview/note"""
        if not self.created_candidate_id:
            self.log("    ⚠️  SKIPPED - No candidate created", Colors.YELLOW)
            return True
        
        return self.test(
            "Candidates: Add timeline event (call)",
            "POST",
            f"candidates/{self.created_candidate_id}/timeline",
            201,
            data={
                "kind": "call",
                "title": "Initial screening call",
                "detail": "Discussed role expectations and candidate background. Positive conversation."
            },
            validate_fn=lambda d: (
                "id" in d,
                "Timeline event added successfully"
            )
        )[0]

    def test_candidates_stage_change_to_hired(self):
        """Test PATCH /api/candidates/{id} - change stage to 'hired' should auto-create Onboarding"""
        if not self.created_candidate_id:
            self.log("    ⚠️  SKIPPED - No candidate created", Colors.YELLOW)
            return True
        
        # First, move through stages
        self.test(
            "Candidates: Move to interview stage",
            "PATCH",
            f"candidates/{self.created_candidate_id}",
            200,
            data={"stage": "interview"}
        )
        
        self.test(
            "Candidates: Move to offer stage",
            "PATCH",
            f"candidates/{self.created_candidate_id}",
            200,
            data={"stage": "offer"}
        )
        
        # Now move to hired - should auto-create onboarding
        success, data = self.test(
            "Candidates: Move to hired stage (should auto-create Onboarding)",
            "PATCH",
            f"candidates/{self.created_candidate_id}",
            200,
            data={"stage": "hired"},
            validate_fn=lambda d: (
                d.get("stage") == "hired",
                "Candidate marked as hired"
            )
        )
        
        # Verify onboarding was created
        if success:
            success2, onboardings = self.test(
                "Candidates: Verify Onboarding auto-created",
                "GET",
                "onboardings",
                200,
                validate_fn=lambda d: (
                    isinstance(d, list) and any(o.get("candidate_id") == self.created_candidate_id for o in d),
                    f"Onboarding auto-created for candidate"
                )
            )
            if success2 and isinstance(onboardings, list):
                for o in onboardings:
                    if o.get("candidate_id") == self.created_candidate_id:
                        self.created_onboarding_id = o.get("id")
                        break
        
        return success

    def test_candidates_delete(self):
        """Test DELETE /api/candidates/{id}"""
        # Create a temporary candidate for deletion test
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Candidates: Create temp candidate for deletion",
            "POST",
            "candidates",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "name": "Temp Candidate",
                "email": "temp@example.com",
                "role_applied": "Test Role",
                "stage": "sourced"
            }
        )
        
        if success and "id" in data:
            temp_id = data["id"]
            return self.test(
                "Candidates: Delete candidate",
                "DELETE",
                f"candidates/{temp_id}",
                200
            )[0]
        
        return False

    # ========================================================================
    # ONBOARDING TESTS
    # ========================================================================
    def test_onboarding_create(self):
        """Test POST /api/onboardings - create onboarding"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Onboarding: Create new onboarding record",
            "POST",
            "onboardings",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "name": "Priya Verma",
                "email": "priya.verma@example.com",
                "role": "Frontend Developer",
                "start_date": "2025-09-01",
                "next_followup_date": "2025-08-25"
            },
            validate_fn=lambda d: (
                "id" in d and d.get("name") == "Priya Verma",
                f"Onboarding created with ID: {d.get('id')}"
            )
        )
        
        # Store this ID if we didn't get one from candidate hire
        if success and "id" in data and not self.created_onboarding_id:
            self.created_onboarding_id = data["id"]
        
        return success

    def test_onboarding_checklist_toggle(self):
        """Test POST /api/onboardings/{id}/checklist/toggle - mark item completed with timestamp and actor_name"""
        if not self.created_onboarding_id:
            self.log("    ⚠️  SKIPPED - No onboarding created", Colors.YELLOW)
            return True
        
        # First get the onboarding to see checklist items
        success, data = self.test(
            "Onboarding: Get onboarding details",
            "GET",
            f"onboardings/{self.created_onboarding_id}",
            200
        )
        
        if not success or not data.get("checklist"):
            self.log("    ⚠️  No checklist items found", Colors.YELLOW)
            return True
        
        # Toggle first checklist item
        first_item = data["checklist"][0]
        item_id = first_item.get("id")
        
        return self.test(
            "Onboarding: Toggle checklist item (mark completed)",
            "POST",
            f"onboardings/{self.created_onboarding_id}/checklist/toggle",
            200,
            data={
                "item_id": item_id,
                "completed": True,
                "note": "Completed by admin during testing"
            },
            validate_fn=lambda d: (
                "checklist" in d and any(
                    item.get("id") == item_id and 
                    item.get("completed") == True and 
                    "completed_at" in item and 
                    "completed_by" in item 
                    for item in d.get("checklist", [])
                ),
                "Checklist item marked completed with timestamp and actor"
            )
        )[0]

    def test_onboarding_update_followup(self):
        """Test PATCH /api/onboardings/{id} - change next_followup_date"""
        if not self.created_onboarding_id:
            self.log("    ⚠️  SKIPPED - No onboarding created", Colors.YELLOW)
            return True
        
        return self.test(
            "Onboarding: Update next_followup_date",
            "PATCH",
            f"onboardings/{self.created_onboarding_id}",
            200,
            data={"next_followup_date": "2025-08-30"},
            validate_fn=lambda d: (
                d.get("next_followup_date") == "2025-08-30",
                "Follow-up date updated successfully"
            )
        )[0]

    # ========================================================================
    # POLICIES TESTS
    # ========================================================================
    def test_policies_create(self):
        """Test POST /api/policies - create policy"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Policies: Create new policy",
            "POST",
            "policies",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "category": "remote_work",
                "title": "Remote Work Policy",
                "content": "# Remote Work Policy\n\n## Eligibility\nAll employees with 6+ months tenure.\n\n## Guidelines\n- Work from home up to 2 days per week\n- Must be available during core hours 10 AM - 4 PM IST",
                "published": False
            },
            validate_fn=lambda d: (
                "id" in d and d.get("title") == "Remote Work Policy",
                f"Policy created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_policy_id = data["id"]
        return success

    def test_policies_patch_with_versioning(self):
        """Test PATCH /api/policies/{id} - content update should snapshot old version to history"""
        if not self.created_policy_id:
            self.log("    ⚠️  SKIPPED - No policy created", Colors.YELLOW)
            return True
        
        # Get current policy
        success1, old_data = self.test(
            "Policies: Get policy before update",
            "GET",
            f"policies/{self.created_policy_id}",
            200
        )
        
        if not success1:
            return False
        
        old_content = old_data.get("content", "")
        
        # Update content
        new_content = "# Remote Work Policy (Updated)\n\n## Eligibility\nAll employees with 3+ months tenure.\n\n## Guidelines\n- Work from home up to 3 days per week\n- Must be available during core hours 10 AM - 4 PM IST"
        
        success2, updated_data = self.test(
            "Policies: Update policy content (should snapshot to history)",
            "PATCH",
            f"policies/{self.created_policy_id}",
            200,
            data={"content": new_content},
            validate_fn=lambda d: (
                d.get("content") == new_content and "history" in d and len(d.get("history", [])) > 0,
                f"Policy updated and old version snapshotted to history (history count: {len(d.get('history', []))})"
            )
        )
        
        return success2

    def test_policies_delete(self):
        """Test DELETE /api/policies/{id}"""
        # Create a temp policy for deletion
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Policies: Create temp policy for deletion",
            "POST",
            "policies",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "category": "temp",
                "title": "Temp Policy",
                "content": "Temporary content"
            }
        )
        
        if success and "id" in data:
            temp_id = data["id"]
            return self.test(
                "Policies: Delete policy",
                "DELETE",
                f"policies/{temp_id}",
                200
            )[0]
        
        return False

    # ========================================================================
    # TRAINING TESTS
    # ========================================================================
    def test_training_create(self):
        """Test POST /api/trainings - create training"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Training: Create new training module",
            "POST",
            "trainings",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "title": "Security Awareness Training",
                "description": "Essential security practices for all employees",
                "content": "# Security Awareness\n\n## Topics\n1. Password hygiene\n2. Phishing detection\n3. Data protection",
                "duration_minutes": 90,
                "audience": "all_staff"
            },
            validate_fn=lambda d: (
                "id" in d and d.get("title") == "Security Awareness Training",
                f"Training created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_training_id = data["id"]
        return success

    def test_training_patch(self):
        """Test PATCH /api/trainings/{id} - update content"""
        if not self.created_training_id:
            self.log("    ⚠️  SKIPPED - No training created", Colors.YELLOW)
            return True
        
        return self.test(
            "Training: Update training content",
            "PATCH",
            f"trainings/{self.created_training_id}",
            200,
            data={"content": "# Security Awareness (Updated)\n\n## Topics\n1. Password hygiene\n2. Phishing detection\n3. Data protection\n4. Social engineering"},
            validate_fn=lambda d: (
                "Social engineering" in d.get("content", ""),
                "Training content updated successfully"
            )
        )[0]

    def test_training_send(self):
        """Test POST /api/trainings/{id}/send - send to staff (SMTP not configured = queued)"""
        if not self.created_training_id:
            self.log("    ⚠️  SKIPPED - No training created", Colors.YELLOW)
            return True
        
        return self.test(
            "Training: Send training to staff (SMTP not configured = queued expected)",
            "POST",
            f"trainings/{self.created_training_id}/send",
            200,
            data={
                "include_all_staff": True,
                "include_new_hires": True,
                "subject": "Mandatory Security Training",
                "body_prefix": "Please complete this training by end of week."
            },
            validate_fn=lambda d: (
                d.get("status") == "queued" and "recipients_count" in d,
                f"Training send queued (SMTP not configured - expected behavior). Recipients: {d.get('recipients_count', 0)}"
            )
        )[0]

    # ========================================================================
    # OFFBOARDING TESTS
    # ========================================================================
    def test_offboarding_create(self):
        """Test POST /api/offboardings - create offboarding"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Offboarding: Create new offboarding record",
            "POST",
            "offboardings",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "name": "Amit Patel",
                "email": "amit.patel@example.com",
                "role": "Senior Developer",
                "exit_date": "2025-09-15",
                "reason": "Better opportunity"
            },
            validate_fn=lambda d: (
                "id" in d and d.get("name") == "Amit Patel",
                f"Offboarding created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_offboarding_id = data["id"]
        return success

    def test_offboarding_checklist_toggle(self):
        """Test POST /api/offboardings/{id}/checklist/toggle - toggle checklist"""
        if not self.created_offboarding_id:
            self.log("    ⚠️  SKIPPED - No offboarding created", Colors.YELLOW)
            return True
        
        # Get offboarding details
        success, data = self.test(
            "Offboarding: Get offboarding details",
            "GET",
            f"offboardings/{self.created_offboarding_id}",
            200
        )
        
        if not success or not data.get("checklist"):
            self.log("    ⚠️  No checklist items found", Colors.YELLOW)
            return True
        
        # Toggle first item
        first_item = data["checklist"][0]
        item_id = first_item.get("id")
        
        return self.test(
            "Offboarding: Toggle checklist item",
            "POST",
            f"offboardings/{self.created_offboarding_id}/checklist/toggle",
            200,
            data={
                "item_id": item_id,
                "completed": True,
                "note": "Completed during testing"
            },
            validate_fn=lambda d: (
                "checklist" in d,
                "Checklist item toggled successfully"
            )
        )[0]

    def test_offboarding_save_letter(self):
        """Test POST /api/offboardings/{id}/letter - save letter"""
        if not self.created_offboarding_id:
            self.log("    ⚠️  SKIPPED - No offboarding created", Colors.YELLOW)
            return True
        
        return self.test(
            "Offboarding: Save relieving letter",
            "POST",
            f"offboardings/{self.created_offboarding_id}/letter",
            200,
            data={
                "kind": "relieving",
                "content": "This is to certify that Mr. Amit Patel worked with Test Tech Solutions from Jan 2023 to Sep 2025..."
            },
            validate_fn=lambda d: (
                "letters" in d and len(d.get("letters", [])) > 0,
                f"Letter saved successfully (total letters: {len(d.get('letters', []))})"
            )
        )[0]

    # ========================================================================
    # PAYROLL TESTS
    # ========================================================================
    def test_payroll_employee_create(self):
        """Test POST /api/payroll/employees - create employee"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Payroll: Create payroll employee",
            "POST",
            "payroll/employees",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "name": "Sneha Reddy",
                "email": "sneha.reddy@example.com",
                "employee_code": "EMP001",
                "role": "Software Engineer",
                "pan": "ABCDE1234F",
                "bank_account": "1234567890",
                "bank_ifsc": "HDFC0001234",
                "bank_name": "HDFC Bank",
                "salary_structure": {
                    "basic": 30000,
                    "hra": 15000,
                    "special_allowance": 12000,
                    "other_allowance": 3000,
                    "bonus": 0
                },
                "annual_ctc": 720000,
                "pf_applicable": True,
                "esi_applicable": False,
                "tds_regime": "new",
                "pt_applicable": True,
                "active": True
            },
            validate_fn=lambda d: (
                "id" in d and d.get("name") == "Sneha Reddy",
                f"Payroll employee created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_payroll_employee_id = data["id"]
        return success

    def test_payroll_employee_payslip(self):
        """Test GET /api/payroll/employees/{id}/payslip - compute breakdown"""
        if not self.created_payroll_employee_id:
            self.log("    ⚠️  SKIPPED - No payroll employee created", Colors.YELLOW)
            return True
        
        return self.test(
            "Payroll: Compute employee payslip",
            "GET",
            f"payroll/employees/{self.created_payroll_employee_id}/payslip",
            200,
            validate_fn=lambda d: (
                "gross" in d and "deductions" in d and "net_pay" in d,
                f"Payslip computed: Gross={d.get('gross')}, Net={d.get('net_pay')}"
            )
        )[0]

    def test_payroll_run_create(self):
        """Test POST /api/payroll/runs - run monthly payroll for company"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Payroll: Run monthly payroll for company",
            "POST",
            "payroll/runs",
            200,  # API returns 200 instead of 201
            data={
                "company_id": self.created_company_id,
                "month": 8,
                "year": 2025
            },
            validate_fn=lambda d: (
                "id" in d and "total_gross" in d and "total_net" in d and "entries" in d,
                f"Payroll run created: ID={d.get('id')}, Total Gross={d.get('total_gross')}, Total Net={d.get('total_net')}, Entries={len(d.get('entries', []))}"
            )
        )
        if success and "id" in data:
            self.created_payroll_run_id = data["id"]
        return success

    def test_payroll_run_get(self):
        """Test GET /api/payroll/runs/{id} - get payroll run details"""
        if not self.created_payroll_run_id:
            self.log("    ⚠️  SKIPPED - No payroll run created", Colors.YELLOW)
            return True
        
        return self.test(
            "Payroll: Get payroll run details",
            "GET",
            f"payroll/runs/{self.created_payroll_run_id}",
            200,
            validate_fn=lambda d: (
                d.get("id") == self.created_payroll_run_id and "entries" in d,
                f"Payroll run retrieved with {len(d.get('entries', []))} entries"
            )
        )[0]

    # ========================================================================
    # LOANS & ADVANCES TESTS
    # ========================================================================
    def test_loans_get_acme_company(self):
        """Get Acme Fintech company ID for loan tests"""
        success, data = self.test(
            "Loans: Get Acme Fintech company",
            "GET",
            "companies",
            200
        )
        if success and isinstance(data, list):
            for company in data:
                if "Acme" in company.get("name", ""):
                    self.acme_company_id = company["id"]
                    self.log(f"    Found Acme company: {self.acme_company_id}", Colors.GREEN)
                    return True
        # If Acme not found, use created company
        if self.created_company_id:
            self.acme_company_id = self.created_company_id
            self.log(f"    Using created company: {self.acme_company_id}", Colors.YELLOW)
            return True
        return False

    def test_loans_create(self):
        """Test POST /api/loans - create loan with auto-computed schedule"""
        if not self.acme_company_id or not self.created_payroll_employee_id:
            self.log("    ⚠️  SKIPPED - No company or employee", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Loans: Create loan with auto-computed schedule",
            "POST",
            "loans",
            200,
            data={
                "company_id": self.acme_company_id,
                "employee_id": self.created_payroll_employee_id,
                "principal": 60000,
                "tenure_months": 6,
                "start_month": "2025-08",
                "notes": "Test loan for employee"
            },
            validate_fn=lambda d: (
                "id" in d and 
                d.get("principal") == 60000 and 
                d.get("tenure_months") == 6 and
                len(d.get("schedule", [])) == 6 and
                d.get("monthly_emi") == 10000,
                f"Loan created with ID: {d.get('id')}, EMI: {d.get('monthly_emi')}, Schedule rows: {len(d.get('schedule', []))}"
            )
        )
        if success and "id" in data:
            self.created_loan_id = data["id"]
        return success

    def test_loans_list(self):
        """Test GET /api/loans?company_id=X - list loans with enrichment"""
        if not self.acme_company_id:
            self.log("    ⚠️  SKIPPED - No company", Colors.YELLOW)
            return True
        
        return self.test(
            "Loans: List loans with employee_name and totals",
            "GET",
            f"loans?company_id={self.acme_company_id}",
            200,
            validate_fn=lambda d: (
                isinstance(d, list) and 
                (len(d) == 0 or ("employee_name" in d[0] and "totals" in d[0])),
                f"Found {len(d)} loans with enrichment"
            )
        )[0]

    def test_loans_summary(self):
        """Test GET /api/loans/summary?company_id=X - summary stats"""
        if not self.acme_company_id:
            self.log("    ⚠️  SKIPPED - No company", Colors.YELLOW)
            return True
        
        return self.test(
            "Loans: Get summary stats",
            "GET",
            f"loans/summary?company_id={self.acme_company_id}",
            200,
            validate_fn=lambda d: (
                "active_loans" in d and 
                "total_principal" in d and 
                "total_deducted" in d and 
                "total_remaining" in d and
                "employees_with_loan" in d,
                f"Summary: {d.get('active_loans')} active, Principal: {d.get('total_principal')}, Remaining: {d.get('total_remaining')}"
            )
        )[0]

    def test_loans_schedule_override(self):
        """Test POST /api/loans/{id}/schedule-override - override EMI for a month"""
        if not self.created_loan_id:
            self.log("    ⚠️  SKIPPED - No loan created", Colors.YELLOW)
            return True
        
        return self.test(
            "Loans: Override EMI for a specific month",
            "POST",
            f"loans/{self.created_loan_id}/schedule-override",
            200,
            data={
                "month": "2025-09",
                "emi_amount": 5000,
                "note": "Reduced EMI for this month"
            },
            validate_fn=lambda d: (
                "schedule" in d and 
                any(r.get("month") == "2025-09" and r.get("emi_amount") == 5000 for r in d.get("schedule", [])),
                "EMI overridden for 2025-09, schedule rebalanced"
            )
        )[0]

    def test_loans_update(self):
        """Test PATCH /api/loans/{id} - update loan (rebuilds future schedule)"""
        if not self.created_loan_id:
            self.log("    ⚠️  SKIPPED - No loan created", Colors.YELLOW)
            return True
        
        return self.test(
            "Loans: Update loan principal (rebuilds future schedule)",
            "PATCH",
            f"loans/{self.created_loan_id}",
            200,
            data={
                "principal": 70000,
                "notes": "Updated principal amount"
            },
            validate_fn=lambda d: (
                d.get("principal") == 70000 and "schedule" in d,
                f"Loan updated, new principal: {d.get('principal')}"
            )
        )[0]

    def test_payroll_preview_with_loans(self):
        """Test POST /api/payroll/preview - includes loan_deduction"""
        if not self.acme_company_id:
            self.log("    ⚠️  SKIPPED - No company", Colors.YELLOW)
            return True
        
        return self.test(
            "Payroll: Preview with loan deductions",
            "POST",
            "payroll/preview",
            200,
            data={
                "company_id": self.acme_company_id,
                "month": 8,
                "year": 2025
            },
            validate_fn=lambda d: (
                "entries" in d and 
                "totals" in d and 
                "loan_deduction" in d.get("totals", {}),
                f"Preview generated with {len(d.get('entries', []))} entries, Total loan deduction: {d.get('totals', {}).get('loan_deduction', 0)}"
            )
        )[0]

    def test_payroll_run_with_loans(self):
        """Test POST /api/payroll/runs - marks loan schedule as deducted"""
        if not self.acme_company_id:
            self.log("    ⚠️  SKIPPED - No company", Colors.YELLOW)
            return True
        
        success, data = self.test(
            "Payroll: Run payroll (marks loan schedule as deducted)",
            "POST",
            "payroll/runs",
            200,
            data={
                "company_id": self.acme_company_id,
                "month": 8,
                "year": 2025
            },
            validate_fn=lambda d: (
                "id" in d and 
                "totals" in d and 
                "loan_deduction" in d.get("totals", {}),
                f"Payroll run created with loan deductions: {d.get('totals', {}).get('loan_deduction', 0)}"
            )
        )
        if success and "id" in data:
            # Store this run ID for later tests
            self.created_payroll_run_id = data["id"]
        return success

    def test_payroll_edit_loan_deduction(self):
        """Test PATCH /api/payroll/runs/{rid}/entry - edit loan_deduction"""
        if not self.created_payroll_run_id or not self.created_payroll_employee_id:
            self.log("    ⚠️  SKIPPED - No payroll run or employee", Colors.YELLOW)
            return True
        
        return self.test(
            "Payroll: Edit loan_deduction in run entry",
            "PATCH",
            f"payroll/runs/{self.created_payroll_run_id}/entry",
            200,
            data={
                "run_id": self.created_payroll_run_id,
                "employee_id": self.created_payroll_employee_id,
                "field": "loan_deduction",
                "value": 8000
            },
            validate_fn=lambda d: (
                "entries" in d and 
                any(e.get("employee_id") == self.created_payroll_employee_id and e.get("loan_deduction") == 8000 for e in d.get("entries", [])),
                "Loan deduction updated in run entry"
            )
        )[0]

    def test_loans_delete(self):
        """Test DELETE /api/loans/{id}"""
        if not self.created_loan_id:
            self.log("    ⚠️  SKIPPED - No loan created", Colors.YELLOW)
            return True
        
        return self.test(
            "Loans: Delete loan",
            "DELETE",
            f"loans/{self.created_loan_id}",
            200,
            validate_fn=lambda d: (
                d.get("ok") == True,
                "Loan deleted successfully"
            )
        )[0]

    # ========================================================================
    # PAYSLIP TEMPLATE TESTS
    # ========================================================================
    def test_payslip_template_get(self):
        """Test GET /api/admin/payslip-template - get template with defaults"""
        return self.test(
            "Payslip Template: Get template (any user)",
            "GET",
            "admin/payslip-template",
            200,
            validate_fn=lambda d: (
                "accent_color" in d and 
                "disclaimer" in d and 
                "signature_label" in d,
                f"Template retrieved with accent: {d.get('accent_color')}"
            )
        )[0]

    def test_payslip_template_save(self):
        """Test POST /api/admin/payslip-template - save template (admin only)"""
        return self.test(
            "Payslip Template: Save template (admin only)",
            "POST",
            "admin/payslip-template",
            200,
            data={
                "accent_color": "#e11d48",
                "disclaimer": "This is a test disclaimer for payslip template",
                "signature_label": "Test Signatory",
                "show_ytd": True,
                "show_employer_contrib": False,
                "show_bank_details": True,
                "show_pan": True
            },
            validate_fn=lambda d: (
                d.get("ok") == True or "success" in str(d).lower(),
                "Payslip template saved successfully"
            )
        )[0]

    def test_payslip_template_verify_saved(self):
        """Test GET /api/admin/payslip-template - verify saved changes"""
        return self.test(
            "Payslip Template: Verify saved changes",
            "GET",
            "admin/payslip-template",
            200,
            validate_fn=lambda d: (
                d.get("accent_color") == "#e11d48" and 
                "test disclaimer" in d.get("disclaimer", "").lower(),
                f"Template changes verified: {d.get('accent_color')}"
            )
        )[0]

    # ========================================================================
    # AI ENDPOINTS TESTS
    # ========================================================================
    def test_ai_draft_email(self):
        """Test POST /api/ai/draft-email - AI drafts recruitment email"""
        if not self.created_candidate_id:
            self.log("    ⚠️  SKIPPED - No candidate created", Colors.YELLOW)
            return True
        
        self.log("    ⏳ AI call - may take a few seconds...", Colors.YELLOW)
        return self.test(
            "AI: Draft recruitment email for candidate stage",
            "POST",
            "ai/draft-email",
            200,
            data={
                "candidate_id": self.created_candidate_id,
                "stage": "interview",
                "kind": "recruitment_stage",
                "tone": "warm-professional"
            },
            validate_fn=lambda d: (
                "body" in d and len(d.get("body", "")) > 40,
                f"AI drafted email (length: {len(d.get('body', ''))} chars)"
            ),
            timeout=60  # Increase timeout for AI calls
        )[0]

    def test_ai_draft_policy(self):
        """Test POST /api/ai/draft-policy - AI drafts policy content in markdown"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        self.log("    ⏳ AI call - may take a few seconds...", Colors.YELLOW)
        return self.test(
            "AI: Draft HR policy in markdown",
            "POST",
            "ai/draft-policy",
            200,
            data={
                "company_id": self.created_company_id,
                "category": "attendance",
                "company_name": "Test Tech Solutions",
                "extra_notes": "Include biometric attendance and flexible hours"
            },
            validate_fn=lambda d: (
                "content" in d and len(d.get("content", "")) > 100,
                f"AI drafted policy (length: {len(d.get('content', ''))} chars)"
            ),
            timeout=60  # Increase timeout for AI calls
        )[0]

    def test_ai_draft_training(self):
        """Test POST /api/ai/draft-training - AI drafts training content"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        self.log("    ⏳ AI call - may take a few seconds...", Colors.YELLOW)
        return self.test(
            "AI: Draft training module content",
            "POST",
            "ai/draft-training",
            200,
            data={
                "company_id": self.created_company_id,
                "topic": "Git and Version Control",
                "audience": "new hires",
                "duration_minutes": 120
            },
            validate_fn=lambda d: (
                "content" in d and len(d.get("content", "")) > 100,
                f"AI drafted training (length: {len(d.get('content', ''))} chars)"
            ),
            timeout=60  # Increase timeout for AI calls
        )[0]

    def test_ai_draft_letter(self):
        """Test POST /api/ai/draft-letter - AI drafts offer/relieving/experience/no_dues letter"""
        self.log("    ⏳ AI call - may take a few seconds...", Colors.YELLOW)
        return self.test(
            "AI: Draft offer letter",
            "POST",
            "ai/draft-letter",
            200,
            data={
                "kind": "offer",
                "employee_name": "Rahul Kumar",
                "role": "Senior Backend Engineer",
                "company_name": "Test Tech Solutions",
                "start_date": "2025-09-01",
                "ctc": 1800000,
                "extra_notes": "Include probation period of 3 months"
            },
            validate_fn=lambda d: (
                "content" in d and len(d.get("content", "")) > 100,
                f"AI drafted letter (length: {len(d.get('content', ''))} chars)"
            ),
            timeout=60  # Increase timeout for AI calls
        )[0]

    # ========================================================================
    # EMAIL SERVICE TESTS
    # ========================================================================
    def test_email_send(self):
        """Test POST /api/emails/send - send email with company default CC (SMTP not configured = queued)"""
        if not self.created_company_id or not self.created_candidate_id:
            self.log("    ⚠️  SKIPPED - No company or candidate created", Colors.YELLOW)
            return True
        
        return self.test(
            "Email: Send email with auto-CC (SMTP not configured = queued expected)",
            "POST",
            "emails/send",
            200,
            data={
                "to": ["rahul.kumar@example.com"],
                "subject": "Interview Invitation",
                "body": "Dear Rahul,\n\nWe would like to invite you for an interview...",
                "company_id": self.created_company_id,
                "entity_type": "candidate",
                "entity_id": self.created_candidate_id
            },
            validate_fn=lambda d: (
                d.get("status") == "queued",
                f"Email queued (SMTP not configured - expected behavior). Reason: {d.get('reason', 'N/A')}"
            )
        )[0]

    # ========================================================================
    # DASHBOARD TESTS
    # ========================================================================
    def test_dashboard_summary(self):
        """Test GET /api/dashboard/summary?scope=week - returns kpis, tasks, pipeline"""
        return self.test(
            "Dashboard: Get summary with scope=week",
            "GET",
            "dashboard/summary?scope=week",
            200,
            validate_fn=lambda d: (
                "kpis" in d and "tasks" in d and "pipeline" in d,
                f"Dashboard summary: {len(d.get('tasks', []))} tasks, {len(d.get('pipeline', []))} pipeline items"
            )
        )[0]

    def test_dashboard_candidates(self):
        """Test GET /api/dashboard/candidates - returns candidates with company_name"""
        return self.test(
            "Dashboard: Get candidates list with company_name",
            "GET",
            "dashboard/candidates",
            200,
            validate_fn=lambda d: (
                isinstance(d, list),
                f"Found {len(d)} candidates"
            )
        )[0]

    # ========================================================================
    # ANALYTICS TESTS
    # ========================================================================
    def test_analytics_summary(self):
        """Test GET /api/analytics/summary?scope=today - returns kpis, per_staff, per_day"""
        return self.test(
            "Analytics: Get summary with scope=today",
            "GET",
            "analytics/summary?scope=today",
            200,
            validate_fn=lambda d: (
                "kpis" in d and "per_staff" in d and "per_day" in d,
                f"Analytics: {d.get('kpis', {}).get('total_calls', 0)} calls, {d.get('kpis', {}).get('total_interviews', 0)} interviews"
            )
        )[0]

    # ========================================================================
    # ADMIN TESTS (admin-only endpoints)
    # ========================================================================
    def test_admin_create_user(self):
        """Test POST /api/admin/users - create manager and staff users"""
        # Use timestamp to ensure unique email
        import time
        unique_email = f"manager{int(time.time())}@testtech.com"
        
        success, data = self.test(
            "Admin: Create HR Manager user",
            "POST",
            "admin/users",
            200,  # API returns 200 instead of 201
            data={
                "name": "Test Manager",
                "email": unique_email,
                "password": "Manager@123",
                "role": "manager",
                "assigned_company_ids": [self.created_company_id] if self.created_company_id else []
            },
            validate_fn=lambda d: (
                "id" in d and d.get("role") == "manager",
                f"Manager user created with ID: {d.get('id')}"
            )
        )
        if success and "id" in data:
            self.created_user_id = data["id"]
        return success

    def test_admin_patch_user_role(self):
        """Test PATCH /api/admin/users/{id} - change role"""
        if not self.created_user_id:
            self.log("    ⚠️  SKIPPED - No user created", Colors.YELLOW)
            return True
        
        return self.test(
            "Admin: Change user role to staff",
            "PATCH",
            f"admin/users/{self.created_user_id}",
            200,
            data={"role": "staff"},
            validate_fn=lambda d: (
                d.get("role") == "staff",
                "User role changed to staff"
            )
        )[0]

    def test_admin_reset_password(self):
        """Test POST /api/admin/users/{id}/password - reset password"""
        if not self.created_user_id:
            self.log("    ⚠️  SKIPPED - No user created", Colors.YELLOW)
            return True
        
        return self.test(
            "Admin: Reset user password",
            "POST",
            f"admin/users/{self.created_user_id}/password",
            200,
            data={"new_password": "NewPassword@123"},
            validate_fn=lambda d: (
                "message" in d or "success" in str(d).lower(),
                "Password reset successfully"
            )
        )[0]

    def test_admin_revoke_user(self):
        """Test POST /api/admin/users/{id}/revoke - revoke user access"""
        if not self.created_user_id:
            self.log("    ⚠️  SKIPPED - No user created", Colors.YELLOW)
            return True
        
        return self.test(
            "Admin: Revoke user access",
            "POST",
            f"admin/users/{self.created_user_id}/revoke",
            200,
            validate_fn=lambda d: (
                d.get("active") == False,
                "User access revoked"
            )
        )[0]

    def test_admin_activate_user(self):
        """Test POST /api/admin/users/{id}/activate - activate user"""
        if not self.created_user_id:
            self.log("    ⚠️  SKIPPED - No user created", Colors.YELLOW)
            return True
        
        return self.test(
            "Admin: Activate user",
            "POST",
            f"admin/users/{self.created_user_id}/activate",
            200,
            validate_fn=lambda d: (
                d.get("active") == True,
                "User activated"
            )
        )[0]

    def test_admin_reset_timeline(self):
        """Test POST /api/admin/reset-timeline/candidate/{id} - reset timeline"""
        if not self.created_candidate_id:
            self.log("    ⚠️  SKIPPED - No candidate created", Colors.YELLOW)
            return True
        
        return self.test(
            "Admin: Reset candidate timeline",
            "POST",
            f"admin/reset-timeline/candidate/{self.created_candidate_id}",
            200,
            validate_fn=lambda d: (
                "timeline" in d and len(d.get("timeline", [])) == 0,
                "Candidate timeline reset successfully"
            )
        )[0]

    def test_admin_delete_user(self):
        """Test DELETE /api/admin/users/{id} - delete user"""
        if not self.created_user_id:
            self.log("    ⚠️  SKIPPED - No user created", Colors.YELLOW)
            return True
        
        return self.test(
            "Admin: Delete user",
            "DELETE",
            f"admin/users/{self.created_user_id}",
            200
        )[0]

    def test_companies_delete_with_cascade(self):
        """Test DELETE /api/companies/{id}?cascade=true - delete company with cascade"""
        if not self.created_company_id:
            self.log("    ⚠️  SKIPPED - No company created", Colors.YELLOW)
            return True
        
        return self.test(
            "Companies: Delete company with cascade=true",
            "DELETE",
            f"companies/{self.created_company_id}?cascade=true",
            200,
            validate_fn=lambda d: (
                d.get("ok") == True or "deleted" in str(d).lower() or "success" in str(d).lower(),
                "Company deleted with cascade"
            )
        )[0]

    # ========================================================================
    # MAIN TEST RUNNER
    # ========================================================================
    def run_all_tests(self):
        """Run all backend API tests in sequence"""
        self.log("\n" + "="*80, Colors.BLUE)
        self.log("HR CONSULTANCY PLATFORM - COMPREHENSIVE BACKEND API TESTING", Colors.BLUE)
        self.log("="*80 + "\n", Colors.BLUE)
        
        # Auth tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("AUTH TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_auth_login_valid()
        self.test_auth_login_invalid()
        self.test_auth_get_me()
        
        # Companies tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("COMPANIES TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_companies_create()
        self.test_companies_list()
        self.test_companies_patch()
        
        # Candidates tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("CANDIDATES TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_candidates_create()
        self.test_candidates_timeline_log()
        self.test_candidates_stage_change_to_hired()
        self.test_candidates_delete()
        
        # Onboarding tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("ONBOARDING TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_onboarding_create()
        self.test_onboarding_checklist_toggle()
        self.test_onboarding_update_followup()
        
        # Policies tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("POLICIES TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_policies_create()
        self.test_policies_patch_with_versioning()
        self.test_policies_delete()
        
        # Training tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("TRAINING TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_training_create()
        self.test_training_patch()
        self.test_training_send()
        
        # Offboarding tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("OFFBOARDING TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_offboarding_create()
        self.test_offboarding_checklist_toggle()
        self.test_offboarding_save_letter()
        
        # Payroll tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("PAYROLL TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_payroll_employee_create()
        self.test_payroll_employee_payslip()
        self.test_payroll_run_create()
        self.test_payroll_run_get()
        
        # Loans & Advances tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("LOANS & ADVANCES TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_loans_get_acme_company()
        self.test_loans_create()
        self.test_loans_list()
        self.test_loans_summary()
        self.test_loans_schedule_override()
        self.test_loans_update()
        self.test_payroll_preview_with_loans()
        self.test_payroll_run_with_loans()
        self.test_payroll_edit_loan_deduction()
        self.test_loans_delete()
        
        # Payslip Template tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("PAYSLIP TEMPLATE TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_payslip_template_get()
        self.test_payslip_template_save()
        self.test_payslip_template_verify_saved()
        
        # AI endpoints tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("AI ENDPOINTS TESTS (Real LLM calls - may take time)", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_ai_draft_email()
        self.test_ai_draft_policy()
        self.test_ai_draft_training()
        self.test_ai_draft_letter()
        
        # Email service tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("EMAIL SERVICE TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_email_send()
        
        # Dashboard tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("DASHBOARD TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_dashboard_summary()
        self.test_dashboard_candidates()
        
        # Analytics tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("ANALYTICS TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_analytics_summary()
        
        # Admin tests
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("ADMIN TESTS (admin-only endpoints)", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_admin_create_user()
        self.test_admin_patch_user_role()
        self.test_admin_reset_password()
        self.test_admin_revoke_user()
        self.test_admin_activate_user()
        self.test_admin_reset_timeline()
        self.test_admin_delete_user()
        
        # Cleanup: Delete company with cascade
        self.log("\n" + "─"*80, Colors.BLUE)
        self.log("CLEANUP TESTS", Colors.BLUE)
        self.log("─"*80, Colors.BLUE)
        self.test_companies_delete_with_cascade()
        
        # Print summary
        self.print_summary()

    def print_summary(self):
        """Print test results summary"""
        self.log("\n" + "="*80, Colors.BLUE)
        self.log("TEST SUMMARY", Colors.BLUE)
        self.log("="*80, Colors.BLUE)
        
        success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
        
        self.log(f"\nTotal Tests Run:    {self.tests_run}", Colors.BLUE)
        self.log(f"Tests Passed:       {self.tests_passed}", Colors.GREEN)
        self.log(f"Tests Failed:       {self.tests_failed}", Colors.RED if self.tests_failed > 0 else Colors.GREEN)
        self.log(f"Success Rate:       {success_rate:.1f}%", Colors.GREEN if success_rate >= 90 else Colors.YELLOW)
        
        if self.tests_failed == 0:
            self.log("\n✅ ALL TESTS PASSED!", Colors.GREEN)
        else:
            self.log(f"\n⚠️  {self.tests_failed} TEST(S) FAILED", Colors.RED)
        
        self.log("\n" + "="*80 + "\n", Colors.BLUE)


def main():
    tester = BackendTester()
    tester.run_all_tests()
    
    # Exit with appropriate code
    sys.exit(0 if tester.tests_failed == 0 else 1)


if __name__ == "__main__":
    main()
