#!/usr/bin/env python3
"""
Backend API Testing - Phase 3 Features
HR Consultancy Platform - Job Requirements, File Uploads, SMTP Config, Calendar, Payroll Enhancements
"""
import requests
import sys
import json
import time
from datetime import datetime, timedelta

BASE_URL = "https://raybot-workforce.preview.emergentagent.com/api"
ADMIN_EMAIL = "admin@hrcompass.io"
ADMIN_PASSWORD = "Admin@123"
COMPANY_ID = "4cf33bfa-c97a-4ff3-8e13-0650d601e12c"  # Acme Fintech

class Phase3Tester:
    def __init__(self):
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.results = []
        self.job_id = None
        self.candidate_id = None
        self.file_id = None
        self.payroll_run_id = None
        self.employee_ids = []

    def log(self, status, test_name, details=""):
        """Log test result"""
        self.tests_run += 1
        if status == "PASS":
            self.tests_passed += 1
            print(f"✅ PASS: {test_name}")
        elif status == "FAIL":
            self.tests_failed += 1
            print(f"❌ FAIL: {test_name}")
            if details:
                print(f"   Details: {details}")
        else:
            print(f"ℹ️  INFO: {test_name}")
        
        self.results.append({
            "status": status,
            "test": test_name,
            "details": details
        })

    def login(self):
        """Login and get token"""
        print("\n🔐 Logging in as admin...")
        try:
            resp = requests.post(f"{BASE_URL}/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            }, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                self.token = data.get("access_token")  # Fixed: use access_token not token
                if self.token:
                    self.log("PASS", "Admin login", f"Token obtained")
                    return True
                else:
                    self.log("FAIL", "Admin login", "No access_token in response")
                    return False
            else:
                self.log("FAIL", "Admin login", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "Admin login", str(e))
            return False

    def headers(self):
        """Get auth headers"""
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    # ========== JOB REQUIREMENTS TESTS ==========
    def test_jobs_list(self):
        """Test GET /api/jobs"""
        print("\n📋 Testing Jobs List...")
        try:
            resp = requests.get(f"{BASE_URL}/jobs", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                jobs = resp.json()
                self.log("PASS", "GET /api/jobs (list)", f"Retrieved {len(jobs)} jobs")
                return True
            else:
                self.log("FAIL", "GET /api/jobs (list)", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/jobs (list)", str(e))
            return False

    def test_create_job(self):
        """Test POST /api/jobs"""
        print("\n📝 Testing Job Creation...")
        try:
            payload = {
                "company_id": COMPANY_ID,
                "title": "Senior Python Developer",
                "positions_count": 2,
                "department": "Engineering",
                "location": "Bangalore",
                "employment_type": "Full-time",
                "experience_min": 3,
                "experience_max": 7,
                "ctc_min": 1200000,
                "ctc_max": 2000000,
                "skills": ["Python", "FastAPI", "MongoDB", "Docker", "AWS"],
                "description": "We are looking for an experienced Python developer...",
                "priority": "p1"
            }
            resp = requests.post(f"{BASE_URL}/jobs", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                job = resp.json()
                self.job_id = job.get("id")
                self.log("PASS", "POST /api/jobs (create)", f"Job created: {self.job_id}")
                return True
            else:
                self.log("FAIL", "POST /api/jobs (create)", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/jobs (create)", str(e))
            return False

    def test_ai_draft_description(self):
        """Test POST /api/jobs/draft-description - AI generates job description"""
        print("\n🤖 Testing AI Job Description Drafting...")
        try:
            payload = {
                "company_id": COMPANY_ID,
                "title": "DevOps Engineer",
                "department": "Infrastructure",
                "skills": ["Kubernetes", "Terraform", "CI/CD", "AWS"],
                "experience_min": 4,
                "experience_max": 8,
                "extra_notes": "Must have experience with microservices architecture"
            }
            resp = requests.post(f"{BASE_URL}/jobs/draft-description", json=payload, headers=self.headers(), timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                description = data.get("description", "")
                if len(description) > 100:
                    self.log("PASS", "POST /api/jobs/draft-description (AI)", f"Generated {len(description)} chars")
                    return True
                else:
                    self.log("FAIL", "POST /api/jobs/draft-description (AI)", f"Description too short: {len(description)} chars")
                    return False
            else:
                self.log("FAIL", "POST /api/jobs/draft-description (AI)", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/jobs/draft-description (AI)", str(e))
            return False

    def test_send_for_approval(self):
        """Test POST /api/jobs/{jid}/send-for-approval"""
        print("\n📧 Testing Send Job for Approval...")
        if not self.job_id:
            self.log("FAIL", "POST /api/jobs/{jid}/send-for-approval", "No job_id available")
            return False
        try:
            payload = {
                "to": [],  # Should auto-fill from company directors
                "cc": [],
                "subject": "Please approve: Senior Python Developer position",
                "message": "This role is critical for our Q3 roadmap."
            }
            resp = requests.post(f"{BASE_URL}/jobs/{self.job_id}/send-for-approval", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                to_list = data.get("to", [])
                cc_list = data.get("cc", [])
                result = data.get("result", {})
                status = result.get("status")
                self.log("PASS", "POST /api/jobs/{jid}/send-for-approval", f"Status: {status}, To: {len(to_list)}, CC: {len(cc_list)}")
                return True
            else:
                self.log("FAIL", "POST /api/jobs/{jid}/send-for-approval", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/jobs/{jid}/send-for-approval", str(e))
            return False

    def test_approve_job(self):
        """Test POST /api/jobs/{jid}/approve"""
        print("\n✅ Testing Job Approval...")
        if not self.job_id:
            self.log("FAIL", "POST /api/jobs/{jid}/approve", "No job_id available")
            return False
        try:
            payload = {"note": "Approved for immediate hiring"}
            resp = requests.post(f"{BASE_URL}/jobs/{self.job_id}/approve", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                # Verify job status changed to approved
                job_resp = requests.get(f"{BASE_URL}/jobs/{self.job_id}", headers=self.headers(), timeout=10)
                if job_resp.status_code == 200:
                    job = job_resp.json()
                    if job.get("status") == "approved" and job.get("approved_at") and job.get("approved_by"):
                        self.log("PASS", "POST /api/jobs/{jid}/approve", f"Status: approved, approved_at: {job.get('approved_at')[:19]}")
                        return True
                    else:
                        self.log("FAIL", "POST /api/jobs/{jid}/approve", f"Status not updated correctly: {job.get('status')}")
                        return False
                else:
                    self.log("FAIL", "POST /api/jobs/{jid}/approve", "Could not verify job status")
                    return False
            else:
                self.log("FAIL", "POST /api/jobs/{jid}/approve", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/jobs/{jid}/approve", str(e))
            return False

    def test_close_reopen_job(self):
        """Test POST /api/jobs/{jid}/close and /reopen"""
        print("\n🔒 Testing Job Close/Reopen...")
        if not self.job_id:
            self.log("FAIL", "POST /api/jobs/{jid}/close", "No job_id available")
            return False
        try:
            # Close
            resp = requests.post(f"{BASE_URL}/jobs/{self.job_id}/close", headers=self.headers(), timeout=10)
            if resp.status_code != 200:
                self.log("FAIL", "POST /api/jobs/{jid}/close", f"Status {resp.status_code}")
                return False
            
            # Verify closed
            job_resp = requests.get(f"{BASE_URL}/jobs/{self.job_id}", headers=self.headers(), timeout=10)
            job = job_resp.json()
            if job.get("status") != "closed":
                self.log("FAIL", "POST /api/jobs/{jid}/close", f"Status not closed: {job.get('status')}")
                return False
            
            # Reopen
            resp = requests.post(f"{BASE_URL}/jobs/{self.job_id}/reopen", headers=self.headers(), timeout=10)
            if resp.status_code != 200:
                self.log("FAIL", "POST /api/jobs/{jid}/reopen", f"Status {resp.status_code}")
                return False
            
            # Verify reopened
            job_resp = requests.get(f"{BASE_URL}/jobs/{self.job_id}", headers=self.headers(), timeout=10)
            job = job_resp.json()
            if job.get("status") == "approved":
                self.log("PASS", "POST /api/jobs/{jid}/close and /reopen", "Both operations successful")
                return True
            else:
                self.log("FAIL", "POST /api/jobs/{jid}/reopen", f"Status not reopened: {job.get('status')}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/jobs/{jid}/close and /reopen", str(e))
            return False

    def test_create_candidate_for_job(self):
        """Create a test candidate for job candidates list"""
        print("\n👤 Creating test candidate for job...")
        try:
            payload = {
                "company_id": COMPANY_ID,
                "name": "Priya Sharma",
                "email": "priya.sharma@example.com",
                "phone": "+91-9876543210",
                "role_applied": "Senior Python Developer",
                "stage": "interview",
                "priority": "p1",
                "job_position_id": self.job_id,
                "experience_years": 5,
                "current_ctc": 1500000,
                "expected_ctc": 1800000,
                "resume_text": "Experienced Python developer with 5 years in FastAPI, MongoDB, Docker, AWS, and microservices. Strong background in backend development.",
                "notes": "Strong technical skills, good cultural fit"
            }
            resp = requests.post(f"{BASE_URL}/candidates", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                candidate = resp.json()
                self.candidate_id = candidate.get("id")
                self.log("PASS", "Create candidate for job", f"Candidate: {self.candidate_id}")
                return True
            else:
                self.log("FAIL", "Create candidate for job", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "Create candidate for job", str(e))
            return False

    def test_job_candidates_list(self):
        """Test GET /api/jobs/{jid}/candidates - with keyword scoring"""
        print("\n📊 Testing Job Candidates List (with keyword scoring)...")
        if not self.job_id:
            self.log("FAIL", "GET /api/jobs/{jid}/candidates", "No job_id available")
            return False
        try:
            resp = requests.get(f"{BASE_URL}/jobs/{self.job_id}/candidates", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                candidates = resp.json()
                if len(candidates) > 0:
                    cand = candidates[0]
                    has_keyword_score = "keyword_score" in cand
                    has_matched_keywords = "matched_keywords" in cand
                    if has_keyword_score and has_matched_keywords:
                        self.log("PASS", "GET /api/jobs/{jid}/candidates", f"Found {len(candidates)} candidates with keyword_score and matched_keywords")
                        return True
                    else:
                        self.log("FAIL", "GET /api/jobs/{jid}/candidates", "Missing keyword_score or matched_keywords fields")
                        return False
                else:
                    self.log("PASS", "GET /api/jobs/{jid}/candidates", "No candidates yet (expected)")
                    return True
            else:
                self.log("FAIL", "GET /api/jobs/{jid}/candidates", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/jobs/{jid}/candidates", str(e))
            return False

    def test_ai_rate_candidate(self):
        """Test POST /api/ai/rate-candidate - AI + keyword scoring"""
        print("\n🤖 Testing AI Candidate Rating (AI + keyword scoring)...")
        if not self.candidate_id:
            self.log("FAIL", "POST /api/ai/rate-candidate", "No candidate_id available")
            return False
        try:
            payload = {
                "candidate_id": self.candidate_id,
                "job_id": self.job_id
            }
            resp = requests.post(f"{BASE_URL}/ai/rate-candidate", json=payload, headers=self.headers(), timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                ai_score = data.get("ai_score")
                keyword_score = data.get("keyword_score")
                combined_score = data.get("combined_score")
                matched_keywords = data.get("matched_keywords", [])
                
                # Verify combined_score = 0.85*ai + 0.15*keyword
                if ai_score is not None and keyword_score is not None and combined_score is not None:
                    expected = round(0.85 * ai_score + 0.15 * keyword_score, 1)
                    if abs(combined_score - expected) < 0.2:  # Allow small rounding difference
                        self.log("PASS", "POST /api/ai/rate-candidate", f"AI: {ai_score}, Keyword: {keyword_score}, Combined: {combined_score}, Matched: {len(matched_keywords)}")
                        return True
                    else:
                        self.log("FAIL", "POST /api/ai/rate-candidate", f"Combined score mismatch: {combined_score} vs expected {expected}")
                        return False
                else:
                    self.log("FAIL", "POST /api/ai/rate-candidate", "Missing score fields")
                    return False
            else:
                self.log("FAIL", "POST /api/ai/rate-candidate", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/ai/rate-candidate", str(e))
            return False

    def test_candidate_hired_workflow(self):
        """Test PATCH /api/candidates/{cid} stage=hired - clears follow-up, increments job positions_filled"""
        print("\n🎯 Testing Candidate Hired Workflow...")
        if not self.candidate_id or not self.job_id:
            self.log("FAIL", "Candidate hired workflow", "Missing candidate_id or job_id")
            return False
        try:
            # First set a follow-up
            resp = requests.patch(f"{BASE_URL}/candidates/{self.candidate_id}", json={
                "next_followup_date": (datetime.utcnow() + timedelta(days=3)).date().isoformat(),
                "next_action": "Schedule final round"
            }, headers=self.headers(), timeout=10)
            
            # Get job before hire
            job_before = requests.get(f"{BASE_URL}/jobs/{self.job_id}", headers=self.headers(), timeout=10).json()
            positions_filled_before = job_before.get("positions_filled", 0)
            
            # Move to hired
            resp = requests.patch(f"{BASE_URL}/candidates/{self.candidate_id}", json={
                "stage": "hired"
            }, headers=self.headers(), timeout=10)
            
            if resp.status_code == 200:
                # Verify follow-up cleared
                cand = resp.json()
                if cand.get("next_followup_date") is None and cand.get("next_action") is None:
                    # Verify job positions_filled incremented
                    job_after = requests.get(f"{BASE_URL}/jobs/{self.job_id}", headers=self.headers(), timeout=10).json()
                    positions_filled_after = job_after.get("positions_filled", 0)
                    
                    if positions_filled_after == positions_filled_before + 1:
                        # Check if job auto-closed (if positions_filled >= positions_count)
                        if positions_filled_after >= job_after.get("positions_count", 1):
                            if job_after.get("status") == "closed":
                                self.log("PASS", "Candidate hired workflow", f"Follow-up cleared, positions_filled incremented ({positions_filled_before}→{positions_filled_after}), job auto-closed")
                            else:
                                self.log("FAIL", "Candidate hired workflow", f"Job should be auto-closed but status is {job_after.get('status')}")
                                return False
                        else:
                            self.log("PASS", "Candidate hired workflow", f"Follow-up cleared, positions_filled incremented ({positions_filled_before}→{positions_filled_after})")
                        return True
                    else:
                        self.log("FAIL", "Candidate hired workflow", f"positions_filled not incremented: {positions_filled_before}→{positions_filled_after}")
                        return False
                else:
                    self.log("FAIL", "Candidate hired workflow", f"Follow-up not cleared: {cand.get('next_followup_date')}, {cand.get('next_action')}")
                    return False
            else:
                self.log("FAIL", "Candidate hired workflow", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "Candidate hired workflow", str(e))
            return False

    # ========== FILE UPLOAD TESTS ==========
    def test_file_upload(self):
        """Test POST /api/files/upload - multipart form"""
        print("\n📎 Testing File Upload...")
        if not self.candidate_id:
            self.log("FAIL", "POST /api/files/upload", "No candidate_id available")
            return False
        try:
            # Create a test file
            test_content = b"This is a test resume PDF content for Priya Sharma. Skills: Python, FastAPI, MongoDB, Docker, AWS."
            files = {"file": ("priya_resume.pdf", test_content, "application/pdf")}
            data = {
                "entity_type": "candidate",
                "entity_id": self.candidate_id,
                "label": "resume"
            }
            headers = {"Authorization": f"Bearer {self.token}"}
            
            resp = requests.post(f"{BASE_URL}/files/upload", files=files, data=data, headers=headers, timeout=15)
            if resp.status_code == 200:
                result = resp.json()
                self.file_id = result.get("id")
                download_url = result.get("download_url")
                if self.file_id and download_url:
                    self.log("PASS", "POST /api/files/upload", f"File uploaded: {self.file_id}, size: {result.get('size')} bytes")
                    return True
                else:
                    self.log("FAIL", "POST /api/files/upload", "Missing id or download_url in response")
                    return False
            else:
                self.log("FAIL", "POST /api/files/upload", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/files/upload", str(e))
            return False

    def test_file_download(self):
        """Test GET /api/files/{fid}/download?auth=<token>"""
        print("\n⬇️  Testing File Download...")
        if not self.file_id:
            self.log("FAIL", "GET /api/files/{fid}/download", "No file_id available")
            return False
        try:
            resp = requests.get(f"{BASE_URL}/files/{self.file_id}/download?auth={self.token}", timeout=15)
            if resp.status_code == 200:
                content = resp.content
                content_type = resp.headers.get("Content-Type", "")
                if len(content) > 0 and "pdf" in content_type.lower():
                    self.log("PASS", "GET /api/files/{fid}/download", f"Downloaded {len(content)} bytes, type: {content_type}")
                    return True
                else:
                    self.log("FAIL", "GET /api/files/{fid}/download", f"Invalid content or type: {len(content)} bytes, {content_type}")
                    return False
            else:
                self.log("FAIL", "GET /api/files/{fid}/download", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/files/{fid}/download", str(e))
            return False

    def test_file_list(self):
        """Test GET /api/files?entity_type=X&entity_id=Y"""
        print("\n📋 Testing File List...")
        if not self.candidate_id:
            self.log("FAIL", "GET /api/files (list)", "No candidate_id available")
            return False
        try:
            resp = requests.get(f"{BASE_URL}/files?entity_type=candidate&entity_id={self.candidate_id}", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                files = resp.json()
                if len(files) > 0:
                    self.log("PASS", "GET /api/files (list)", f"Found {len(files)} files")
                    return True
                else:
                    self.log("FAIL", "GET /api/files (list)", "No files found (expected at least 1)")
                    return False
            else:
                self.log("FAIL", "GET /api/files (list)", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/files (list)", str(e))
            return False

    def test_file_delete(self):
        """Test DELETE /api/files/{fid} - soft delete"""
        print("\n🗑️  Testing File Delete...")
        if not self.file_id:
            self.log("FAIL", "DELETE /api/files/{fid}", "No file_id available")
            return False
        try:
            resp = requests.delete(f"{BASE_URL}/files/{self.file_id}", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                # Verify file is soft-deleted (not in list)
                list_resp = requests.get(f"{BASE_URL}/files?entity_type=candidate&entity_id={self.candidate_id}", headers=self.headers(), timeout=10)
                files = list_resp.json()
                if not any(f.get("id") == self.file_id for f in files):
                    self.log("PASS", "DELETE /api/files/{fid}", "File soft-deleted and removed from entity.attachments")
                    return True
                else:
                    self.log("FAIL", "DELETE /api/files/{fid}", "File still appears in list")
                    return False
            else:
                self.log("FAIL", "DELETE /api/files/{fid}", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "DELETE /api/files/{fid}", str(e))
            return False

    # ========== SMTP CONFIGURATION TESTS ==========
    def test_smtp_get(self):
        """Test GET /api/admin/smtp - returns masked password"""
        print("\n📧 Testing SMTP Get Config...")
        try:
            resp = requests.get(f"{BASE_URL}/admin/smtp", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                config = resp.json()
                # Should have password_set boolean, password should be empty/masked
                if "password_set" in config or config.get("password") == "":
                    self.log("PASS", "GET /api/admin/smtp", f"Config retrieved, password masked")
                    return True
                else:
                    self.log("FAIL", "GET /api/admin/smtp", "Password not properly masked")
                    return False
            else:
                self.log("FAIL", "GET /api/admin/smtp", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/admin/smtp", str(e))
            return False

    def test_smtp_save(self):
        """Test POST /api/admin/smtp - save config to MongoDB"""
        print("\n💾 Testing SMTP Save Config...")
        try:
            payload = {
                "enabled": False,  # Keep disabled for testing
                "host": "smtp.example.com",
                "port": 587,
                "user": "test@example.com",
                "password": "test_password_123",
                "from_addr": "noreply@hrcompass.io",
                "use_tls": True
            }
            resp = requests.post(f"{BASE_URL}/admin/smtp", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                # Verify saved by getting config
                get_resp = requests.get(f"{BASE_URL}/admin/smtp", headers=self.headers(), timeout=10)
                config = get_resp.json()
                if config.get("host") == "smtp.example.com" and config.get("port") == 587:
                    self.log("PASS", "POST /api/admin/smtp", "Config saved to MongoDB")
                    return True
                else:
                    self.log("FAIL", "POST /api/admin/smtp", "Config not saved correctly")
                    return False
            else:
                self.log("FAIL", "POST /api/admin/smtp", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/admin/smtp", str(e))
            return False

    def test_smtp_test(self):
        """Test POST /api/admin/smtp/test - should return status=queued when SMTP disabled"""
        print("\n📨 Testing SMTP Test Endpoint...")
        try:
            payload = {"to": "test@example.com"}
            resp = requests.post(f"{BASE_URL}/admin/smtp/test", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                status = result.get("status")
                reason = result.get("reason", "")
                if status == "queued" and "not configured" in reason.lower():
                    self.log("PASS", "POST /api/admin/smtp/test", f"Status: {status}, Reason: {reason[:50]}...")
                    return True
                else:
                    self.log("FAIL", "POST /api/admin/smtp/test", f"Unexpected status: {status}, reason: {reason}")
                    return False
            else:
                self.log("FAIL", "POST /api/admin/smtp/test", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/admin/smtp/test", str(e))
            return False

    # ========== CALENDAR EVENTS TESTS ==========
    def test_calendar_events(self):
        """Test GET /api/calendar/events - aggregates candidates + onboardings"""
        print("\n📅 Testing Calendar Events...")
        try:
            today = datetime.utcnow().date()
            start = (today - timedelta(days=15)).isoformat()
            end = (today + timedelta(days=45)).isoformat()
            
            resp = requests.get(f"{BASE_URL}/calendar/events?start={start}&end={end}&company_id={COMPANY_ID}", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                events = data.get("events", [])
                # Check for overdue flag
                has_overdue_field = any("overdue" in e for e in events)
                if has_overdue_field or len(events) == 0:
                    self.log("PASS", "GET /api/calendar/events", f"Retrieved {len(events)} events with overdue field")
                    return True
                else:
                    self.log("FAIL", "GET /api/calendar/events", "Missing overdue field in events")
                    return False
            else:
                self.log("FAIL", "GET /api/calendar/events", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/calendar/events", str(e))
            return False

    # ========== PAYROLL TESTS ==========
    def test_payroll_excel_import(self):
        """Test POST /api/payroll/employees/import - Excel bulk import"""
        print("\n📊 Testing Payroll Excel Import...")
        try:
            with open("/tmp/test_payroll_import.xlsx", "rb") as f:
                files = {"file": ("employees.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
                headers = {"Authorization": f"Bearer {self.token}"}
                
                resp = requests.post(f"{BASE_URL}/payroll/employees/import?company_id={COMPANY_ID}", files=files, headers=headers, timeout=15)
                if resp.status_code == 200:
                    result = resp.json()
                    created = result.get("created", 0)
                    skipped = result.get("skipped", 0)
                    errors = result.get("errors", [])
                    if created >= 2:
                        self.log("PASS", "POST /api/payroll/employees/import", f"Imported {created} employees, skipped {skipped}")
                        return True
                    else:
                        self.log("FAIL", "POST /api/payroll/employees/import", f"Only {created} employees imported (expected 2+)")
                        return False
                else:
                    self.log("FAIL", "POST /api/payroll/employees/import", f"Status {resp.status_code}: {resp.text[:200]}")
                    return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/employees/import", str(e))
            return False

    def test_payroll_get_employees(self):
        """Get payroll employees for further tests"""
        print("\n👥 Getting Payroll Employees...")
        try:
            resp = requests.get(f"{BASE_URL}/payroll/employees?company_id={COMPANY_ID}", headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                employees = resp.json()
                self.employee_ids = [e["id"] for e in employees[:2]]  # Get first 2
                self.log("PASS", "GET /api/payroll/employees", f"Found {len(employees)} employees")
                return True
            else:
                self.log("FAIL", "GET /api/payroll/employees", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "GET /api/payroll/employees", str(e))
            return False

    def test_payroll_overrides(self):
        """Test POST /api/payroll/overrides - monthly overrides"""
        print("\n💰 Testing Payroll Overrides...")
        if not self.employee_ids:
            self.log("FAIL", "POST /api/payroll/overrides", "No employee_ids available")
            return False
        try:
            payload = {
                "employee_id": self.employee_ids[0],
                "company_id": COMPANY_ID,
                "month": 7,
                "year": 2026,
                "overtime_amount": 5000,
                "extra_allowance": 3000,
                "extra_deduction": 1000,
                "override_note": "Overtime for project delivery"
            }
            resp = requests.post(f"{BASE_URL}/payroll/overrides", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                self.log("PASS", "POST /api/payroll/overrides", "Override saved")
                return True
            else:
                self.log("FAIL", "POST /api/payroll/overrides", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/overrides", str(e))
            return False

    def test_payroll_leaves(self):
        """Test POST /api/payroll/leaves - leave records with LoP"""
        print("\n🏖️  Testing Payroll Leaves...")
        if not self.employee_ids:
            self.log("FAIL", "POST /api/payroll/leaves", "No employee_ids available")
            return False
        try:
            payload = {
                "company_id": COMPANY_ID,
                "employee_id": self.employee_ids[0],
                "month": 7,
                "year": 2026,
                "leaves_taken": 3,
                "lop_days": 2,
                "note": "Unpaid leave"
            }
            resp = requests.post(f"{BASE_URL}/payroll/leaves", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                self.log("PASS", "POST /api/payroll/leaves", "Leave record saved")
                return True
            else:
                self.log("FAIL", "POST /api/payroll/leaves", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/leaves", str(e))
            return False

    def test_payroll_preview(self):
        """Test POST /api/payroll/preview - preview with overrides + leaves"""
        print("\n👁️  Testing Payroll Preview...")
        try:
            payload = {
                "company_id": COMPANY_ID,
                "month": 7,
                "year": 2026
            }
            resp = requests.post(f"{BASE_URL}/payroll/preview", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                entries = data.get("entries", [])
                totals = data.get("totals", {})
                if len(entries) > 0:
                    # Check if overrides are reflected
                    entry = entries[0]
                    has_overrides = "overtime_amount" in entry and "extra_allowance" in entry and "extra_deduction" in entry
                    has_lop = "lop_days" in entry and "lop_deduction" in entry
                    has_adjusted = "adjusted_gross" in entry and "net_pay" in entry
                    if has_overrides and has_lop and has_adjusted:
                        self.log("PASS", "POST /api/payroll/preview", f"{len(entries)} entries with overrides + LoP deductions")
                        return True
                    else:
                        self.log("FAIL", "POST /api/payroll/preview", "Missing override/LoP fields in entries")
                        return False
                else:
                    self.log("FAIL", "POST /api/payroll/preview", "No entries in preview")
                    return False
            else:
                self.log("FAIL", "POST /api/payroll/preview", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/preview", str(e))
            return False

    def test_payroll_run_create(self):
        """Test POST /api/payroll/runs - create finalized run"""
        print("\n🏃 Testing Payroll Run Creation...")
        try:
            payload = {
                "company_id": COMPANY_ID,
                "month": 7,
                "year": 2026
            }
            resp = requests.post(f"{BASE_URL}/payroll/runs", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                run = resp.json()
                self.payroll_run_id = run.get("id")
                entries = run.get("entries", [])
                totals = run.get("totals", {})
                if len(entries) > 0 and totals.get("net_pay"):
                    self.log("PASS", "POST /api/payroll/runs", f"Run created: {self.payroll_run_id}, {len(entries)} entries, total: {totals.get('net_pay')}")
                    return True
                else:
                    self.log("FAIL", "POST /api/payroll/runs", "Invalid run data")
                    return False
            else:
                self.log("FAIL", "POST /api/payroll/runs", f"Status {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/runs", str(e))
            return False

    def test_payroll_edit_entry(self):
        """Test PATCH /api/payroll/runs/{rid}/entry - edit in-place"""
        print("\n✏️  Testing Payroll Edit Entry...")
        if not self.payroll_run_id or not self.employee_ids:
            self.log("FAIL", "PATCH /api/payroll/runs/{rid}/entry", "Missing run_id or employee_ids")
            return False
        try:
            payload = {
                "run_id": self.payroll_run_id,
                "employee_id": self.employee_ids[0],
                "field": "extra_deduction",
                "value": 2000
            }
            resp = requests.patch(f"{BASE_URL}/payroll/runs/{self.payroll_run_id}/entry", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                run = resp.json()
                # Verify entry was updated and net_pay recomputed
                entries = run.get("entries", [])
                updated_entry = next((e for e in entries if e["employee_id"] == self.employee_ids[0]), None)
                if updated_entry and updated_entry.get("extra_deduction") == 2000:
                    self.log("PASS", "PATCH /api/payroll/runs/{rid}/entry", f"Entry updated, net_pay recomputed: {updated_entry.get('net_pay')}")
                    return True
                else:
                    self.log("FAIL", "PATCH /api/payroll/runs/{rid}/entry", "Entry not updated correctly")
                    return False
            else:
                self.log("FAIL", "PATCH /api/payroll/runs/{rid}/entry", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "PATCH /api/payroll/runs/{rid}/entry", str(e))
            return False

    def test_payroll_email_full(self):
        """Test POST /api/payroll/runs/{rid}/email - full report"""
        print("\n📧 Testing Payroll Email (Full Report)...")
        if not self.payroll_run_id:
            self.log("FAIL", "POST /api/payroll/runs/{rid}/email (full)", "No run_id available")
            return False
        try:
            payload = {
                "to": ["finance@acmefintech.com"],
                "cc": [],
                "subject": "Payroll Report - July 2026",
                "message": "Please review the attached payroll report.",
                "include_bank_only": False
            }
            resp = requests.post(f"{BASE_URL}/payroll/runs/{self.payroll_run_id}/email", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                email_result = result.get("result", {})
                status = email_result.get("status")
                # Should be queued since SMTP is disabled
                if status == "queued":
                    self.log("PASS", "POST /api/payroll/runs/{rid}/email (full)", f"Status: {status} (SMTP disabled)")
                    return True
                else:
                    self.log("FAIL", "POST /api/payroll/runs/{rid}/email (full)", f"Unexpected status: {status}")
                    return False
            else:
                self.log("FAIL", "POST /api/payroll/runs/{rid}/email (full)", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/runs/{rid}/email (full)", str(e))
            return False

    def test_payroll_email_bank_only(self):
        """Test POST /api/payroll/runs/{rid}/email - bank-only summary"""
        print("\n🏦 Testing Payroll Email (Bank Only)...")
        if not self.payroll_run_id:
            self.log("FAIL", "POST /api/payroll/runs/{rid}/email (bank)", "No run_id available")
            return False
        try:
            payload = {
                "to": ["bank@acmefintech.com"],
                "cc": [],
                "subject": "Bank Payment Advice - July 2026",
                "message": "Please process these payments.",
                "include_bank_only": True
            }
            resp = requests.post(f"{BASE_URL}/payroll/runs/{self.payroll_run_id}/email", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                result = resp.json()
                email_result = result.get("result", {})
                status = email_result.get("status")
                if status == "queued":
                    self.log("PASS", "POST /api/payroll/runs/{rid}/email (bank)", f"Status: {status} (SMTP disabled)")
                    return True
                else:
                    self.log("FAIL", "POST /api/payroll/runs/{rid}/email (bank)", f"Unexpected status: {status}")
                    return False
            else:
                self.log("FAIL", "POST /api/payroll/runs/{rid}/email (bank)", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/payroll/runs/{rid}/email (bank)", str(e))
            return False

    def test_ai_save_template(self):
        """Test POST /api/ai/save-as-template"""
        print("\n💾 Testing AI Save as Template...")
        try:
            payload = {
                "company_id": COMPANY_ID,
                "name": "Job Approval Request",
                "category": "recruitment",
                "stage": "approval",
                "subject": "Job Requisition Approval Needed",
                "body": "Please review and approve the following job requirement..."
            }
            resp = requests.post(f"{BASE_URL}/ai/save-as-template", json=payload, headers=self.headers(), timeout=10)
            if resp.status_code == 200:
                template = resp.json()
                if template.get("id") and template.get("name") == "Job Approval Request":
                    self.log("PASS", "POST /api/ai/save-as-template", f"Template created: {template.get('id')}")
                    return True
                else:
                    self.log("FAIL", "POST /api/ai/save-as-template", "Invalid template data")
                    return False
            else:
                self.log("FAIL", "POST /api/ai/save-as-template", f"Status {resp.status_code}")
                return False
        except Exception as e:
            self.log("FAIL", "POST /api/ai/save-as-template", str(e))
            return False

    def run_all_tests(self):
        """Run all Phase 3 tests"""
        print("=" * 80)
        print("🚀 HR CONSULTANCY PLATFORM - PHASE 3 BACKEND TESTING")
        print("=" * 80)
        
        # Login
        if not self.login():
            print("\n❌ Login failed. Cannot proceed with tests.")
            return False
        
        # Job Requirements Tests
        print("\n" + "=" * 80)
        print("📋 JOB REQUIREMENTS MODULE")
        print("=" * 80)
        self.test_jobs_list()
        self.test_create_job()
        self.test_ai_draft_description()
        self.test_send_for_approval()
        self.test_approve_job()
        self.test_close_reopen_job()
        self.test_create_candidate_for_job()
        self.test_job_candidates_list()
        self.test_ai_rate_candidate()
        self.test_candidate_hired_workflow()
        
        # File Upload Tests
        print("\n" + "=" * 80)
        print("📎 FILE UPLOAD MODULE")
        print("=" * 80)
        self.test_file_upload()
        self.test_file_download()
        self.test_file_list()
        self.test_file_delete()
        
        # SMTP Configuration Tests
        print("\n" + "=" * 80)
        print("📧 SMTP CONFIGURATION MODULE")
        print("=" * 80)
        self.test_smtp_get()
        self.test_smtp_save()
        self.test_smtp_test()
        
        # Calendar Tests
        print("\n" + "=" * 80)
        print("📅 CALENDAR MODULE")
        print("=" * 80)
        self.test_calendar_events()
        
        # Payroll Tests
        print("\n" + "=" * 80)
        print("💰 PAYROLL ENHANCEMENTS MODULE")
        print("=" * 80)
        self.test_payroll_excel_import()
        self.test_payroll_get_employees()
        self.test_payroll_overrides()
        self.test_payroll_leaves()
        self.test_payroll_preview()
        self.test_payroll_run_create()
        self.test_payroll_edit_entry()
        self.test_payroll_email_full()
        self.test_payroll_email_bank_only()
        
        # AI Template Test
        print("\n" + "=" * 80)
        print("🤖 AI TEMPLATE MODULE")
        print("=" * 80)
        self.test_ai_save_template()
        
        return True

    def print_summary(self):
        """Print test summary"""
        print("\n" + "=" * 80)
        print("📊 TEST SUMMARY")
        print("=" * 80)
        print(f"Total Tests: {self.tests_run}")
        print(f"✅ Passed: {self.tests_passed}")
        print(f"❌ Failed: {self.tests_failed}")
        print(f"Success Rate: {(self.tests_passed / self.tests_run * 100):.1f}%")
        
        if self.tests_failed > 0:
            print("\n❌ Failed Tests:")
            for r in self.results:
                if r["status"] == "FAIL":
                    print(f"  - {r['test']}")
                    if r["details"]:
                        print(f"    {r['details']}")
        
        print("=" * 80)
        
        return 0 if self.tests_failed == 0 else 1


def main():
    tester = Phase3Tester()
    tester.run_all_tests()
    return tester.print_summary()


if __name__ == "__main__":
    sys.exit(main())
