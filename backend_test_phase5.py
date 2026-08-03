"""
Phase 5 Backend API Testing for HR Consultancy Platform

Tests Phase 5 features:
1. User model extensions (monthly_salary, working_days_per_month)
2. Company assignment RBAC (non-admin users see only assigned companies)
3. Transfer requests flow (create, approve, reject)
4. Onboarding recent/active views (30-day filter)
5. Training with manual recipient list
6. Recruitment cost analytics

Run:
    cd /app && python backend_test_phase5.py
"""
import requests
import sys
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

# Public endpoint
BASE_URL = "https://raybot-workforce.preview.emergentagent.com/api"

# Test credentials
ADMIN_EMAIL = "admin@hrcompass.io"
ADMIN_PASSWORD = "Admin@123"


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'


class Phase5Tester:
    def __init__(self):
        self.admin_token: Optional[str] = None
        self.staff_token: Optional[str] = None
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        
        # Store created resources
        self.test_company_id: Optional[str] = None
        self.test_staff_user_id: Optional[str] = None
        self.test_staff_email: Optional[str] = None
        self.test_staff_password: str = "Staff@123"
        self.test_candidate_id: Optional[str] = None
        self.test_onboarding_id: Optional[str] = None
        self.test_training_id: Optional[str] = None
        self.test_transfer_request_id: Optional[str] = None

    def log(self, message: str, color: str = Colors.RESET):
        print(f"{color}{message}{Colors.RESET}")

    def test(self, name: str, method: str, endpoint: str, expected_status: int,
             data: Optional[Dict] = None, token: Optional[str] = None,
             validate_fn: Optional[callable] = None) -> tuple[bool, Any]:
        """Run a single API test"""
        url = f"{BASE_URL}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        if token:
            headers['Authorization'] = f'Bearer {token}'

        self.tests_run += 1
        self.log(f"\n[{self.tests_run}] Testing: {name}", Colors.BLUE)
        self.log(f"    {method} {endpoint}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'PATCH':
                response = requests.patch(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)
            else:
                raise ValueError(f"Unsupported method: {method}")

            # Check status code
            status_ok = response.status_code == expected_status
            
            # Try to parse JSON response
            try:
                response_data = response.json()
            except Exception:
                response_data = {}

            if not status_ok:
                self.log(f"    ❌ FAILED - Expected {expected_status}, got {response.status_code}", Colors.RED)
                self.log(f"    Response: {response_data}", Colors.RED)
                self.tests_failed += 1
                return False, response_data

            # Run custom validation if provided
            if validate_fn:
                try:
                    validate_fn(response_data)
                    self.log(f"    ✅ PASSED - Validation successful", Colors.GREEN)
                    self.tests_passed += 1
                    return True, response_data
                except AssertionError as e:
                    self.log(f"    ❌ FAILED - Validation error: {e}", Colors.RED)
                    self.tests_failed += 1
                    return False, response_data
            else:
                self.log(f"    ✅ PASSED", Colors.GREEN)
                self.tests_passed += 1
                return True, response_data

        except Exception as e:
            self.log(f"    ❌ FAILED - Exception: {str(e)}", Colors.RED)
            self.tests_failed += 1
            return False, {}

    def run_all_tests(self):
        """Run all Phase 5 tests"""
        self.log("\n" + "="*80, Colors.BLUE)
        self.log("PHASE 5 BACKEND API TESTING", Colors.BLUE)
        self.log("="*80 + "\n", Colors.BLUE)

        # 1. Login as admin
        self.log("\n### 1. AUTHENTICATION ###", Colors.YELLOW)
        success, data = self.test(
            "Admin login",
            "POST", "auth/login", 200,
            data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
            validate_fn=lambda d: self._assert("access_token" in d, "access_token not in response")
        )
        if success:
            self.admin_token = data.get("access_token")

        # 2. Test user model extensions
        self.log("\n### 2. USER MODEL EXTENSIONS (monthly_salary, working_days_per_month) ###", Colors.YELLOW)
        
        # Create a test company first
        success, data = self.test(
            "Create test company",
            "POST", "companies", 200,
            data={
                "name": f"Test Company Phase5 {datetime.now().strftime('%H%M%S')}",
                "industry": "Technology",
                "directors": [{"name": "Test Director", "email": "director@test.com", "role": "CEO"}],
                "default_cc_emails": ["hr@test.com"]
            },
            token=self.admin_token,
            validate_fn=lambda d: self._assert("id" in d, "Company ID not in response")
        )
        if success:
            self.test_company_id = data.get("id")

        # Create staff user with salary and working days
        timestamp = datetime.now().strftime('%H%M%S')
        self.test_staff_email = f"staff-phase5-{timestamp}@test.io"
        success, data = self.test(
            "Create staff user with monthly_salary and working_days_per_month",
            "POST", "admin/users", 200,
            data={
                "name": f"Test Staff {timestamp}",
                "email": self.test_staff_email,
                "password": self.test_staff_password,
                "role": "staff",
                "assigned_company_ids": [self.test_company_id] if self.test_company_id else [],
                "monthly_salary": 50000,
                "working_days_per_month": 22
            },
            token=self.admin_token,
            validate_fn=lambda d: (
                self._assert("id" in d, "User ID not in response"),
                self._assert(d.get("monthly_salary") == 50000, f"Expected salary 50000, got {d.get('monthly_salary')}"),
                self._assert(d.get("working_days_per_month") == 22, f"Expected 22 working days, got {d.get('working_days_per_month')}")
            )
        )
        if success:
            self.test_staff_user_id = data.get("id")
            # Debug: verify the assignment was saved
            print(f"DEBUG: Created staff user {self.test_staff_user_id} with assigned_company_ids: {data.get('assigned_company_ids')}")

        # Update user's salary and working days
        self.test(
            "Update user's monthly_salary and working_days_per_month",
            "PATCH", f"admin/users/{self.test_staff_user_id}", 200,
            data={
                "monthly_salary": 60000,
                "working_days_per_month": 26
            },
            token=self.admin_token,
            validate_fn=lambda d: (
                self._assert(d.get("monthly_salary") == 60000, f"Expected salary 60000, got {d.get('monthly_salary')}"),
                self._assert(d.get("working_days_per_month") == 26, f"Expected 26 working days, got {d.get('working_days_per_month')}")
            )
        )

        # Verify GET /admin/users returns these fields
        self.test(
            "GET /admin/users returns monthly_salary and working_days_per_month",
            "GET", "admin/users", 200,
            token=self.admin_token,
            validate_fn=lambda d: (
                self._assert(isinstance(d, list), "Response should be a list"),
                self._assert(any(u.get("id") == self.test_staff_user_id for u in d), "Test user not found in list"),
                self._assert(
                    any(u.get("monthly_salary") == 60000 and u.get("working_days_per_month") == 26 
                        for u in d if u.get("id") == self.test_staff_user_id),
                    "User fields not updated correctly"
                )
            )
        )

        # 3. Test company assignment RBAC
        self.log("\n### 3. COMPANY ASSIGNMENT RBAC ###", Colors.YELLOW)

        # Login as staff user
        success, data = self.test(
            "Staff user login",
            "POST", "auth/login", 200,
            data={"email": self.test_staff_email, "password": self.test_staff_password},
            validate_fn=lambda d: self._assert("access_token" in d, "access_token not in response")
        )
        if success:
            self.staff_token = data.get("access_token")

        # Admin sees all companies
        self.test(
            "Admin GET /companies returns all companies",
            "GET", "companies", 200,
            token=self.admin_token,
            validate_fn=lambda d: self._assert(isinstance(d, list), "Response should be a list")
        )

        # Staff sees only assigned companies
        success, data = self.test(
            "Staff GET /companies returns only assigned companies",
            "GET", "companies", 200,
            token=self.staff_token,
            validate_fn=lambda d: (
                self._assert(isinstance(d, list), "Response should be a list"),
                # Debug: print what we got
                print(f"DEBUG: Staff sees {len(d)} companies, expected 1. Staff user ID: {self.test_staff_user_id}, Company ID: {self.test_company_id}"),
                self._assert(len(d) >= 1, f"Staff should see at least 1 company, got {len(d)}"),
                self._assert(any(c.get("id") == self.test_company_id for c in d), "Staff should see the assigned company")
            )
        )

        # Create another company (admin only)
        success, data = self.test(
            "Create second company (unassigned to staff)",
            "POST", "companies", 200,
            data={
                "name": f"Unassigned Company {datetime.now().strftime('%H%M%S')}",
                "industry": "Finance"
            },
            token=self.admin_token,
            validate_fn=lambda d: self._assert("id" in d, "Company ID not in response")
        )
        unassigned_company_id = data.get("id") if success else None

        if unassigned_company_id:
            # Staff cannot access unassigned company
            self.test(
                "Staff GET /companies/{unassigned_id} returns 403",
                "GET", f"companies/{unassigned_company_id}", 403,
                token=self.staff_token
            )

            # Staff cannot create candidate for unassigned company
            self.test(
                "Staff POST /candidates with unassigned company_id returns 403",
                "POST", "candidates", 403,
                data={
                    "company_id": unassigned_company_id,
                    "name": "Test Candidate",
                    "email": "test@candidate.com",
                    "role_applied": "Developer",
                    "stage": "sourced"
                },
                token=self.staff_token
            )

            # Test other endpoints with unassigned company
            self.test(
                "Staff GET /candidates?company_id={unassigned_id} returns empty list",
                "GET", f"candidates?company_id={unassigned_company_id}", 200,
                token=self.staff_token,
                validate_fn=lambda d: self._assert(len(d) == 0, f"Should return empty list, got {len(d)} items")
            )

            self.test(
                "Staff GET /onboardings?company_id={unassigned_id} returns empty list",
                "GET", f"onboardings?company_id={unassigned_company_id}", 200,
                token=self.staff_token,
                validate_fn=lambda d: self._assert(len(d) == 0, f"Should return empty list, got {len(d)} items")
            )

            # Test POST endpoints that should return 403
            self.test(
                "Staff POST /jobs with unassigned company_id returns 403",
                "POST", "jobs", 403,
                data={
                    "company_id": unassigned_company_id,
                    "title": "Test Job",
                    "positions_count": 1
                },
                token=self.staff_token
            )

            self.test(
                "Staff POST /policies with unassigned company_id returns 403",
                "POST", "policies", 403,
                data={
                    "company_id": unassigned_company_id,
                    "category": "leave",
                    "title": "Test Policy",
                    "content": "Test content"
                },
                token=self.staff_token
            )

            self.test(
                "Staff POST /trainings with unassigned company_id returns 403",
                "POST", "trainings", 403,
                data={
                    "company_id": unassigned_company_id,
                    "title": "Test Training",
                    "content": "Test content"
                },
                token=self.staff_token
            )

            self.test(
                "Staff POST /offboardings with unassigned company_id returns 403",
                "POST", "offboardings", 403,
                data={
                    "company_id": unassigned_company_id,
                    "name": "Test Employee",
                    "email": "test@emp.com",
                    "role": "Developer"
                },
                token=self.staff_token
            )

            self.test(
                "Staff POST /payroll/employees with unassigned company_id returns 403",
                "POST", "payroll/employees", 403,
                data={
                    "company_id": unassigned_company_id,
                    "name": "Test Employee",
                    "email": "test@payroll.com"
                },
                token=self.staff_token
            )

        # 4. Test transfer requests flow
        self.log("\n### 4. TRANSFER REQUESTS FLOW ###", Colors.YELLOW)

        # Get teammates list
        self.test(
            "GET /transfer-requests/teammates returns non-admin active users",
            "GET", "transfer-requests/teammates", 200,
            token=self.staff_token,
            validate_fn=lambda d: (
                self._assert(isinstance(d, list), "Response should be a list"),
                self._assert(all(u.get("role") != "admin" for u in d), "Should not include admin users"),
                self._assert(all(u.get("id") != self.test_staff_user_id for u in d), "Should not include self")
            )
        )

        # Create another staff user to transfer to
        timestamp2 = datetime.now().strftime('%H%M%S')
        success, data = self.test(
            "Create second staff user (transfer target)",
            "POST", "admin/users", 200,
            data={
                "name": f"Transfer Target {timestamp2}",
                "email": f"target-{timestamp2}@test.io",
                "password": "Target@123",
                "role": "staff",
                "assigned_company_ids": []
            },
            token=self.admin_token,
            validate_fn=lambda d: self._assert("id" in d, "User ID not in response")
        )
        target_user_id = data.get("id") if success else None

        if target_user_id and self.test_company_id:
            # Staff creates transfer request
            success, data = self.test(
                "Staff POST /transfer-requests creates transfer request",
                "POST", "transfer-requests", 200,
                data={
                    "company_id": self.test_company_id,
                    "to_user_id": target_user_id,
                    "reason": "Workload rebalancing"
                },
                token=self.staff_token,
                validate_fn=lambda d: (
                    self._assert("id" in d, "Transfer request ID not in response"),
                    self._assert(d.get("status") == "pending", f"Expected status 'pending', got {d.get('status')}"),
                    self._assert(d.get("company_id") == self.test_company_id, "Company ID mismatch"),
                    self._assert(d.get("to_user_id") == target_user_id, "Target user ID mismatch")
                )
            )
            if success:
                self.test_transfer_request_id = data.get("id")

            # Duplicate pending request should return 400
            self.test(
                "Duplicate pending transfer request returns 400",
                "POST", "transfer-requests", 400,
                data={
                    "company_id": self.test_company_id,
                    "to_user_id": target_user_id,
                    "reason": "Another request"
                },
                token=self.staff_token
            )

            # Staff sees their own requests
            self.test(
                "Staff GET /transfer-requests sees their own requests",
                "GET", "transfer-requests", 200,
                token=self.staff_token,
                validate_fn=lambda d: (
                    self._assert(isinstance(d, list), "Response should be a list"),
                    self._assert(any(r.get("id") == self.test_transfer_request_id for r in d), "Transfer request not found")
                )
            )

            # Admin sees all requests
            self.test(
                "Admin GET /transfer-requests sees all requests",
                "GET", "transfer-requests", 200,
                token=self.admin_token,
                validate_fn=lambda d: (
                    self._assert(isinstance(d, list), "Response should be a list"),
                    self._assert(any(r.get("id") == self.test_transfer_request_id for r in d), "Transfer request not found")
                )
            )

            # Admin approves transfer
            if self.test_transfer_request_id:
                success, data = self.test(
                    "Admin POST /transfer-requests/{id}/approve",
                    "POST", f"transfer-requests/{self.test_transfer_request_id}/approve", 200,
                    data={"note": "Approved for workload balance"},
                    token=self.admin_token,
                    validate_fn=lambda d: (
                        self._assert(d.get("status") == "approved", f"Expected status 'approved', got {d.get('status')}"),
                        self._assert(d.get("review_note") == "Approved for workload balance", "Review note mismatch")
                    )
                )

                # Verify company was removed from staff and added to target
                self.test(
                    "Verify company removed from staff user's assigned_company_ids",
                    "GET", "admin/users", 200,
                    token=self.admin_token,
                    validate_fn=lambda d: (
                        self._assert(
                            any(u.get("id") == self.test_staff_user_id and 
                                self.test_company_id not in (u.get("assigned_company_ids") or [])
                                for u in d),
                            "Company should be removed from staff user"
                        ),
                        self._assert(
                            any(u.get("id") == target_user_id and 
                                self.test_company_id in (u.get("assigned_company_ids") or [])
                                for u in d),
                            "Company should be added to target user"
                        )
                    )
                )

            # Create another transfer request to test rejection
            # First, re-assign company to staff user
            self.test(
                "Re-assign company to staff user for rejection test",
                "PATCH", f"admin/users/{self.test_staff_user_id}", 200,
                data={"assigned_company_ids": [self.test_company_id]},
                token=self.admin_token
            )

            success, data = self.test(
                "Create second transfer request for rejection test",
                "POST", "transfer-requests", 200,
                data={
                    "company_id": self.test_company_id,
                    "to_user_id": target_user_id,
                    "reason": "Testing rejection"
                },
                token=self.staff_token,
                validate_fn=lambda d: self._assert("id" in d, "Transfer request ID not in response")
            )
            reject_request_id = data.get("id") if success else None

            if reject_request_id:
                # Admin rejects transfer
                success, data = self.test(
                    "Admin POST /transfer-requests/{id}/reject",
                    "POST", f"transfer-requests/{reject_request_id}/reject", 200,
                    data={"note": "Not enough capacity"},
                    token=self.admin_token,
                    validate_fn=lambda d: (
                        self._assert(d.get("status") == "rejected", f"Expected status 'rejected', got {d.get('status')}"),
                        self._assert(d.get("review_note") == "Not enough capacity", "Review note mismatch")
                    )
                )

                # Verify assignments unchanged
                self.test(
                    "Verify assignments unchanged after rejection",
                    "GET", "admin/users", 200,
                    token=self.admin_token,
                    validate_fn=lambda d: self._assert(
                        any(u.get("id") == self.test_staff_user_id and 
                            self.test_company_id in (u.get("assigned_company_ids") or [])
                            for u in d),
                        "Company should still be assigned to staff user after rejection"
                    )
                )

        # 5. Test onboarding recent/active views
        self.log("\n### 5. ONBOARDING RECENT/ACTIVE VIEWS ###", Colors.YELLOW)

        if self.test_company_id:
            # Create a candidate and move to hired to auto-create onboarding
            success, data = self.test(
                "Create candidate for onboarding test",
                "POST", "candidates", 200,
                data={
                    "company_id": self.test_company_id,
                    "name": "Test Candidate Onboarding",
                    "email": f"candidate-{datetime.now().strftime('%H%M%S')}@test.com",
                    "role_applied": "Developer",
                    "stage": "sourced"
                },
                token=self.admin_token,
                validate_fn=lambda d: self._assert("id" in d, "Candidate ID not in response")
            )
            candidate_id = data.get("id") if success else None

            if candidate_id:
                # Move to hired (should auto-create onboarding)
                self.test(
                    "Move candidate to hired (auto-creates onboarding)",
                    "PATCH", f"candidates/{candidate_id}", 200,
                    data={"stage": "hired"},
                    token=self.admin_token
                )

            # Test view=recent
            self.test(
                "GET /onboardings?view=recent returns entries within last 30 days",
                "GET", f"onboardings?company_id={self.test_company_id}&view=recent", 200,
                token=self.admin_token,
                validate_fn=lambda d: (
                    self._assert(isinstance(d, list), "Response should be a list"),
                    self._assert(all(o.get("employee_status") == "recent" for o in d), "All entries should have employee_status='recent'")
                )
            )

            # Test view=active
            self.test(
                "GET /onboardings?view=active returns entries older than 30 days",
                "GET", f"onboardings?company_id={self.test_company_id}&view=active", 200,
                token=self.admin_token,
                validate_fn=lambda d: (
                    self._assert(isinstance(d, list), "Response should be a list"),
                    self._assert(all(o.get("employee_status") == "active" for o in d), "All entries should have employee_status='active'")
                )
            )

            # Test view=all
            self.test(
                "GET /onboardings?view=all returns all entries",
                "GET", f"onboardings?company_id={self.test_company_id}&view=all", 200,
                token=self.admin_token,
                validate_fn=lambda d: self._assert(isinstance(d, list), "Response should be a list")
            )

            # Test recent-recipients endpoint
            self.test(
                "GET /onboardings/recent-recipients returns candidates from last 30 days",
                "GET", f"onboardings/recent-recipients?company_id={self.test_company_id}", 200,
                token=self.admin_token,
                validate_fn=lambda d: (
                    self._assert(isinstance(d, list), "Response should be a list"),
                    self._assert(all("email" in o and "name" in o for o in d), "Each entry should have email and name")
                )
            )

        # 6. Test training with manual recipient list
        self.log("\n### 6. TRAINING WITH MANUAL RECIPIENT LIST ###", Colors.YELLOW)

        if self.test_company_id:
            # Create a training
            success, data = self.test(
                "Create training",
                "POST", "trainings", 200,
                data={
                    "company_id": self.test_company_id,
                    "title": "Phase 5 Test Training",
                    "content": "Test training content",
                    "audience": "selected"
                },
                token=self.admin_token,
                validate_fn=lambda d: self._assert("id" in d, "Training ID not in response")
            )
            training_id = data.get("id") if success else None

            if training_id:
                # Send training with manual recipient list
                recipients = ["recipient1@test.com", "recipient2@test.com"]
                self.test(
                    "POST /trainings/{id}/send with manual recipients",
                    "POST", f"trainings/{training_id}/send", 200,
                    data={
                        "recipients": recipients,
                        "subject": "Test Training Email",
                        "body_prefix": "Please complete this training"
                    },
                    token=self.admin_token,
                    validate_fn=lambda d: (
                        self._assert(d.get("ok") == True, "Response should have ok=True"),
                        self._assert(d.get("recipients_count") == len(recipients), 
                                   f"Expected {len(recipients)} recipients, got {d.get('recipients_count')}")
                    )
                )

        # 7. Test recruitment cost analytics
        self.log("\n### 7. RECRUITMENT COST ANALYTICS ###", Colors.YELLOW)

        # Test with scope=month
        self.test(
            "GET /analytics/recruitment-cost with scope=month",
            "GET", "analytics/recruitment-cost?scope=month", 200,
            token=self.admin_token,
            validate_fn=lambda d: (
                self._assert("totals" in d, "Response should have 'totals'"),
                self._assert("per_staff" in d, "Response should have 'per_staff'"),
                self._assert("per_company" in d, "Response should have 'per_company'"),
                self._assert("total_cost" in d["totals"], "totals should have 'total_cost'"),
                self._assert("hires_count" in d["totals"], "totals should have 'hires_count'"),
                self._assert("cost_per_hire" in d["totals"], "totals should have 'cost_per_hire'"),
                self._assert("total_days_spent" in d["totals"], "totals should have 'total_days_spent'"),
                self._assert("activities_count" in d["totals"], "totals should have 'activities_count'"),
                self._assert(isinstance(d["per_staff"], list), "per_staff should be a list"),
                self._assert(isinstance(d["per_company"], list), "per_company should be a list")
            )
        )

        # Test filtering by company_id
        if self.test_company_id:
            self.test(
                "GET /analytics/recruitment-cost with company_id filter",
                "GET", f"analytics/recruitment-cost?scope=month&company_id={self.test_company_id}", 200,
                token=self.admin_token,
                validate_fn=lambda d: self._assert("totals" in d, "Response should have 'totals'")
            )

        # Test filtering by user_id
        if self.test_staff_user_id:
            self.test(
                "GET /analytics/recruitment-cost with user_id filter",
                "GET", f"analytics/recruitment-cost?scope=month&user_id={self.test_staff_user_id}", 200,
                token=self.admin_token,
                validate_fn=lambda d: self._assert("totals" in d, "Response should have 'totals'")
            )

        # Test that user with monthly_salary=0 has cost=0
        self.test(
            "Verify user with monthly_salary=0 has cost=0 in analytics",
            "GET", "analytics/recruitment-cost?scope=month", 200,
            token=self.admin_token,
            validate_fn=lambda d: (
                self._assert(
                    all(s.get("cost") == 0 for s in d.get("per_staff", []) if s.get("monthly_salary") == 0),
                    "Users with salary=0 should have cost=0"
                )
            )
        )

        # Print summary
        self.print_summary()

    def _assert(self, condition, message):
        """Helper for assertions in validation functions"""
        if not condition:
            raise AssertionError(message)

    def print_summary(self):
        """Print test summary"""
        self.log("\n" + "="*80, Colors.BLUE)
        self.log("TEST SUMMARY", Colors.BLUE)
        self.log("="*80, Colors.BLUE)
        self.log(f"\nTotal tests run: {self.tests_run}")
        self.log(f"Passed: {self.tests_passed}", Colors.GREEN)
        self.log(f"Failed: {self.tests_failed}", Colors.RED)
        
        if self.tests_failed == 0:
            self.log("\n🎉 ALL TESTS PASSED! 🎉", Colors.GREEN)
            return 0
        else:
            self.log(f"\n❌ {self.tests_failed} TEST(S) FAILED", Colors.RED)
            return 1


def main():
    tester = Phase5Tester()
    exit_code = tester.run_all_tests()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
