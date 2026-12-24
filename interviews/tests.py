"""End-to-end smoke, security, and API tests for PrepGo."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from .models import InterviewSession, Resume

User = get_user_model()


def build_minimal_pdf(text: str = "Python Django REST API PostgreSQL SQL") -> bytes:
    """Construct a valid minimal single-page PDF containing readable text."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        ),
    ]

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj)

    xref_pos = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    output.extend(
        (
            f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


class PrepGoSmokeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="aarav",
            email="aarav@college.edu",
            password="StrongPassword123!",
            first_name="Aarav",
        )
        self.other_user = User.objects.create_user(
            username="diya",
            email="diya@college.edu",
            password="StrongPassword123!",
            first_name="Diya",
        )

    def test_public_pages_and_health(self):
        self.assertEqual(self.client.get(reverse("landing")).status_code, 200)
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("signup")).status_code, 200)

        health = self.client.get(reverse("api_health"))
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

    def test_auth_required_for_protected_routes(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("api_resume_list")).status_code, 403)
        self.assertEqual(
            self.client.post(reverse("api_session_start"), {"target_role": "SDE-1"}).status_code,
            403,
        )

    def test_pdf_validation_rejects_invalid_uploads(self):
        self.client.force_login(self.user)

        txt_file = SimpleUploadedFile("resume.txt", b"hello", content_type="text/plain")
        r1 = self.client.post(reverse("api_resume_upload"), {"file": txt_file})
        self.assertEqual(r1.status_code, 400)

        fake_pdf = SimpleUploadedFile("fake.pdf", b"not a real pdf", content_type="application/pdf")
        r2 = self.client.post(reverse("api_resume_upload"), {"file": fake_pdf})
        self.assertEqual(r2.status_code, 400)

        empty_pdf = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
        r3 = self.client.post(reverse("api_resume_upload"), {"file": empty_pdf})
        self.assertEqual(r3.status_code, 400)

    def test_full_interview_lifecycle_mock_mode(self):
        self.client.force_login(self.user)

        # 1. Upload a valid PDF resume
        pdf_bytes = build_minimal_pdf("Built Django REST APIs with PostgreSQL and Python testing")
        pdf_file = SimpleUploadedFile(
            "aarav_resume.pdf", pdf_bytes, content_type="application/pdf"
        )
        upload_resp = self.client.post(
            reverse("api_resume_upload"),
            {"file": pdf_file, "title": "Backend Intern Resume"},
        )
        self.assertEqual(upload_resp.status_code, 201, upload_resp.content)
        resume_id = upload_resp.json()["resume"]["id"]
        self.assertIn("Django", Resume.objects.get(id=resume_id).extracted_text)

        # 2. Start a 3-question interview session
        start_resp = self.client.post(
            reverse("api_session_start"),
            data={
                "resume_id": resume_id,
                "target_role": "Django Backend Intern",
                "difficulty": "medium",
                "total_questions": 3,
            },
            content_type="application/json",
        )
        self.assertEqual(start_resp.status_code, 201, start_resp.content)
        start_data = start_resp.json()
        session_id = start_data["session"]["id"]
        self.assertEqual(start_data["audio"]["provider"], "browser")
        self.assertTrue(start_data["audio"]["fallback"])
        self.assertIn("Django", start_data["current_question"]["question_text"])

        # 3. Render live interview room page
        room_resp = self.client.get(reverse("interview_room", args=[session_id]))
        self.assertEqual(room_resp.status_code, 200)

        # 4. Submit empty answer -> rejected with 400
        bad_ans = self.client.post(
            reverse("api_session_answer", args=[session_id]),
            data={"answer": "   "},
            content_type="application/json",
        )
        self.assertEqual(bad_ans.status_code, 400)

        # 5. Answer all 3 questions
        sample_answers = [
            (
                "I built a campus event platform using Django REST Framework and PostgreSQL. "
                "To handle high traffic, I added database indexes and select_related, which reduced "
                "query latency by 45% and kept the API reliable during registration."
            ),
            (
                "The Django request-response lifecycle moves through WSGI/ASGI, middleware layers "
                "like SecurityMiddleware and CsrfViewMiddleware, URL routing, view execution with ORM "
                "queries, and finally response middleware before returning HTTP output."
            ),
            (
                "select_related uses a SQL INNER/LEFT JOIN for ForeignKey and OneToOne relations, "
                "while prefetch_related runs a separate query for ManyToMany or reverse relations "
                "and joins objects in Python to prevent N+1 query issues."
            ),
        ]

        last_data = None
        for idx, ans in enumerate(sample_answers, start=1):
            resp = self.client.post(
                reverse("api_session_answer", args=[session_id]),
                data={"answer": ans},
                content_type="application/json",
            )
            self.assertEqual(resp.status_code, 200, resp.content)
            last_data = resp.json()
            if idx < 3:
                self.assertEqual(last_data["status"], "in_progress")
                self.assertEqual(last_data["current_question"]["order"], idx + 1)
            else:
                self.assertEqual(last_data["status"], "completed")
                self.assertIsNotNone(last_data["overall_score"])

        session = InterviewSession.objects.get(id=session_id)
        self.assertEqual(session.status, InterviewSession.Status.COMPLETED)
        self.assertIsNotNone(session.completed_at)

        # 6. Check JSON report and HTML report page
        report_api = self.client.get(reverse("api_session_report", args=[session_id]))
        self.assertEqual(report_api.status_code, 200)
        report_json = report_api.json()
        self.assertEqual(len(report_json["questions"]), 3)
        self.assertTrue(report_json["summary"]["strengths"])
        self.assertTrue(report_json["summary"]["areas_to_improve"])

        report_page = self.client.get(reverse("interview_report", args=[session_id]))
        self.assertEqual(report_page.status_code, 200)

        # 7. Dashboard renders completed session
        dash = self.client.get(reverse("dashboard"))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, "Django Backend Intern")

        # 8. User isolation: another user cannot read report
        self.client.force_login(self.other_user)
        forbidden = self.client.get(reverse("api_session_report", args=[session_id]))
        self.assertEqual(forbidden.status_code, 404)

    def test_csrf_enforced_on_drf_post(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        resp = csrf_client.post(
            reverse("api_session_start"),
            data={"target_role": "SDE-1", "difficulty": "easy", "total_questions": 3},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_invalid_language_rejected(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "SDE-1",
                "difficulty": "medium",
                "language": "klingon",
                "total_questions": 3,
            },
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_multilingual_hindi_interview_flow(self):
        self.client.force_login(self.user)

        start_resp = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "Django Backend Intern",
                "difficulty": "medium",
                "language": "hi",
                "total_questions": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(start_resp.status_code, 201, start_resp.content)
        data = start_resp.json()
        session_id = data["session"]["id"]

        self.assertEqual(data["language"], "hi")
        self.assertEqual(data["language_label"], "Hindi")
        self.assertEqual(data["speech_locale"], "hi-IN")
        self.assertEqual(data["audio"]["speech_locale"], "hi-IN")
        self.assertEqual(data["audio"]["model_id"], "eleven_multilingual_v2")
        # Confirm Devanagari script is generated
        self.assertTrue(any("\u0900" <= ch <= "\u097F" for ch in data["current_question"]["question_text"]))

        # Verify current endpoint carries language metadata
        curr_resp = self.client.get(reverse("api_session_current", args=[session_id]))
        self.assertEqual(curr_resp.status_code, 200)
        self.assertEqual(curr_resp.json()["speech_locale"], "hi-IN")

        # Verify interview room renders Hindi badge
        room_resp = self.client.get(reverse("interview_room", args=[session_id]))
        self.assertEqual(room_resp.status_code, 200)
        self.assertContains(room_resp, "hi-IN")

        # Answer Q1 -> get Q2 in Hindi
        ans1 = self.client.post(
            reverse("api_session_answer", args=[session_id]),
            data={
                "answer": "मैंने Django REST API और PostgreSQL पर एक प्रोजेक्ट बनाया था क्योंकि मुझे high performance और clean database design चाहिए था। मैंने indexing से latency 40% कम की।"
            },
            content_type="application/json",
        )
        self.assertEqual(ans1.status_code, 200, ans1.content)
        ans1_data = ans1.json()
        self.assertEqual(ans1_data["status"], "in_progress")
        self.assertEqual(ans1_data["language"], "hi")
        self.assertEqual(ans1_data["speech_locale"], "hi-IN")
        self.assertTrue(any("\u0900" <= ch <= "\u097F" for ch in ans1_data["evaluation"]["feedback"]))
        self.assertTrue(any("\u0900" <= ch <= "\u097F" for ch in ans1_data["current_question"]["question_text"]))

        # Answer Q2 -> complete session
        ans2 = self.client.post(
            reverse("api_session_answer", args=[session_id]),
            data={
                "answer": "Django request-response lifecycle में HTTP request WSGI से होकर middleware, URL router, view, ORM queries और फिर response middleware के माध्यम से वापस जाती है।"
            },
            content_type="application/json",
        )
        self.assertEqual(ans2.status_code, 200, ans2.content)
        self.assertEqual(ans2.json()["status"], "completed")
        self.assertEqual(ans2.json()["language"], "hi")

        # Check JSON & HTML reports
        report_api = self.client.get(reverse("api_session_report", args=[session_id]))
        self.assertEqual(report_api.status_code, 200)
        rj = report_api.json()
        self.assertEqual(rj["language"], "hi")
        self.assertEqual(rj["language_label"], "Hindi")
        self.assertEqual(rj["speech_locale"], "hi-IN")
        self.assertTrue(any("\u0900" <= ch <= "\u097F" for ch in rj["summary"]["readiness_summary"]))

        report_page = self.client.get(reverse("interview_report", args=[session_id]))
        self.assertEqual(report_page.status_code, 200)
        self.assertContains(report_page, "hi-IN")

    def test_multilingual_hinglish_interview_flow(self):
        self.client.force_login(self.user)

        start_resp = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "TCS Digital",
                "difficulty": "easy",
                "language": "hinglish",
                "total_questions": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(start_resp.status_code, 201, start_resp.content)
        data = start_resp.json()
        session_id = data["session"]["id"]

        self.assertEqual(data["language"], "hinglish")
        self.assertEqual(data["language_label"], "Hinglish")
        self.assertEqual(data["speech_locale"], "en-IN")
        self.assertEqual(data["audio"]["speech_locale"], "en-IN")
        self.assertEqual(data["audio"]["model_id"], "eleven_multilingual_v2")

        ans1 = self.client.post(
            reverse("api_session_answer", args=[session_id]),
            data={
                "answer": "Maine apna college event portal project banaya tha SQL aur REST API ke saath, jisme indexing se query performance 35% better hui."
            },
            content_type="application/json",
        )
        self.assertEqual(ans1.status_code, 200, ans1.content)
        ans1_data = ans1.json()
        self.assertEqual(ans1_data["status"], "in_progress")
        self.assertEqual(ans1_data["language"], "hinglish")
        self.assertEqual(ans1_data["speech_locale"], "en-IN")
        self.assertTrue(
            "Achha laga" in ans1_data["evaluation"]["feedback"]
            or "Improve kar sakte ho" in ans1_data["evaluation"]["feedback"]
        )

        ans2 = self.client.post(
            reverse("api_session_answer", args=[session_id]),
            data={
                "answer": "OOPs ke four pillars encapsulation, abstraction, inheritance aur polymorphism hain, aur maine inhe apni Python service design mein use kiya tha."
            },
            content_type="application/json",
        )
        self.assertEqual(ans2.status_code, 200, ans2.content)
        self.assertEqual(ans2.json()["status"], "completed")

        report_api = self.client.get(reverse("api_session_report", args=[session_id]))
        self.assertEqual(report_api.status_code, 200)
        rj = report_api.json()
        self.assertEqual(rj["language"], "hinglish")
        self.assertEqual(rj["language_label"], "Hinglish")
        self.assertEqual(rj["speech_locale"], "en-IN")

        dash = self.client.get(reverse("dashboard"))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, "Hinglish")
        self.assertContains(dash, "Interview Language")

    def test_expanded_roles_and_custom_role(self):
        self.client.force_login(self.user)

        # Dashboard renders categorized optgroups and custom option
        dash = self.client.get(reverse("dashboard"))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, '<optgroup label="Data, AI &amp; Analytics">')
        self.assertContains(dash, '<optgroup label="Campus Placements &amp; Service-Based (India)">')
        self.assertContains(dash, "Other / Custom Role")

        # Landing page renders expanded category cards
        landing = self.client.get(reverse("landing"))
        self.assertEqual(landing.status_code, 200)
        self.assertContains(landing, "Cloud, DevOps &amp; Security")
        self.assertContains(landing, "General &amp; Core")

        # Newly added role: Data Analyst Intern (confirm SQL/analytics mock follow-up)
        da_start = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "Data Analyst Intern",
                "difficulty": "medium",
                "language": "en",
                "total_questions": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(da_start.status_code, 201, da_start.content)
        da_sid = da_start.json()["session"]["id"]

        da_ans = self.client.post(
            reverse("api_session_answer", args=[da_sid]),
            data={
                "answer": "I analyzed campus placement metrics using Python and SQL queries, cleaning missing values and building dashboards that helped students track trends accurately."
            },
            content_type="application/json",
        )
        self.assertEqual(da_ans.status_code, 200, da_ans.content)
        self.assertIn("missing values", da_ans.json()["current_question"]["question_text"].lower())

        # Newly added role: Infosys SP / DSE in Hinglish
        inf_start = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "Infosys SP / DSE",
                "difficulty": "easy",
                "language": "hinglish",
                "total_questions": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(inf_start.status_code, 201, inf_start.content)
        self.assertEqual(inf_start.json()["session"]["target_role"], "Infosys SP / DSE")

        # HR & Behavioral Round opening question adapts without asking for a technical project
        hr_start = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "HR & Behavioral Round (General)",
                "difficulty": "medium",
                "language": "en",
                "total_questions": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(hr_start.status_code, 201, hr_start.content)
        self.assertIn("about yourself", hr_start.json()["current_question"]["question_text"].lower())

        # Custom role with extra whitespace gets cleaned and saved
        custom_start = self.client.post(
            reverse("api_session_start"),
            data={
                "target_role": "   Embedded Systems Intern   ",
                "difficulty": "medium",
                "language": "en",
                "total_questions": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(custom_start.status_code, 201, custom_start.content)
        self.assertEqual(
            custom_start.json()["session"]["target_role"],
            "Embedded Systems Intern",
        )

        # Reject sentinel custom placeholder and overlong role strings
        bad_placeholder = self.client.post(
            reverse("api_session_start"),
            data={"target_role": "__custom__", "difficulty": "easy", "total_questions": 2},
            content_type="application/json",
        )
        self.assertEqual(bad_placeholder.status_code, 400)

        too_long = self.client.post(
            reverse("api_session_start"),
            data={"target_role": "X" * 160, "difficulty": "easy", "total_questions": 2},
            content_type="application/json",
        )
        self.assertEqual(too_long.status_code, 400)
