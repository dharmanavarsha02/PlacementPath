import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limiter import rate_limiter
from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.user import User
from app.services.resume_analyzer_service import extract_skills_from_text


def build_minimal_pdf(lines: list[str]) -> bytes:
    """Create a valid, minimal single-page PDF containing selectable text."""
    escaped_lines = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines
    ]
    stream_cmds = ["BT", "/F1 11 Tf", "40 760 Td", "14 TL"]
    for idx, text in enumerate(escaped_lines):
        if idx == 0:
            stream_cmds.append(f"({text}) Tj")
        else:
            stream_cmds.append(f"T* ({text}) Tj")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="ignore")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj)

    xref_pos = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    output.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


class TestResumeAnalyzerAPI(unittest.TestCase):
    """Transactional integration tests for Phase 4 Smart Resume Analyzer."""

    def setUp(self) -> None:
        assert engine is not None, "DATABASE_URL must be configured."
        rate_limiter.reset()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.upload_dir = Path(self.temp_dir.name)

        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )

        def override_get_db():
            yield self.db

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

        self.user_a = User(
            name="Resume Student A",
            email="test_resume_a@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Full Stack Developer",
        )
        self.user_b = User(
            name="Resume Student B",
            email="test_resume_b@example.com",
            hashed_password=hash_password("TestPass123!"),
            target_role="Backend Developer",
        )
        self.db.add_all([self.user_a, self.user_b])
        self.db.commit()

        self.headers_a = {
            "Authorization": f"Bearer {create_access_token(self.user_a.id)}"
        }
        self.headers_b = {
            "Authorization": f"Bearer {create_access_token(self.user_b.id)}"
        }

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        rate_limiter.reset()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()
        self.temp_dir.cleanup()

    @classmethod
    def tearDownClass(cls) -> None:
        if engine is not None:
            engine.dispose()

    def test_requires_authentication(self) -> None:
        self.assertIn(self.client.get("/resume-analyzer/status").status_code, (401, 403))
        self.assertIn(
            self.client.post("/resume-analyzer/analyze", json={}).status_code,
            (401, 403),
        )

    def test_skill_extraction_word_boundaries(self) -> None:
        # JavaScript must not false-match Java; Google must not false-match Go
        skills = extract_skills_from_text(
            "Built responsive web apps with JavaScript, React, HTML5, CSS3 on Google Chrome."
        )
        self.assertIn("JavaScript", skills)
        self.assertIn("React", skills)
        self.assertNotIn("Java", skills)
        self.assertNotIn("Go", skills)

    def test_analyze_requires_uploaded_resume(self) -> None:
        res = self.client.post(
            "/resume-analyzer/analyze",
            headers=self.headers_a,
            json={"target_role": "Full Stack Developer"},
        )
        self.assertEqual(res.status_code, 422)

    def test_full_analyze_compare_isolation_and_integrations(self) -> None:
        jd_text = (
            "We are hiring a Full Stack Software Developer Intern skilled in Python, FastAPI, "
            "React, JavaScript, PostgreSQL, Docker, Git, REST APIs, JWT authentication, and unit testing. "
            "Responsibilities include building scalable backend endpoints, database migrations, and responsive UI."
        )

        pdf_v1 = build_minimal_pdf([
            "Aarav Sharma",
            "aarav@example.com | github.com/aaravsharma",
            "EDUCATION",
            "B.Tech Computer Science, Demo Institute of Technology (2023 - 2027), CGPA 8.6",
            "TECHNICAL SKILLS",
            "Python, JavaScript, React, HTML5, CSS3, Git",
            "PROJECTS",
            "PlacementPath - Built a web application using React and Python for student tracking.",
        ])

        pdf_v2 = build_minimal_pdf([
            "Aarav Sharma",
            "aarav@example.com | github.com/aaravsharma | linkedin.com/in/aaravsharma",
            "EDUCATION",
            "B.Tech Computer Science, Demo Institute of Technology (2023 - 2027), CGPA 8.6",
            "TECHNICAL SKILLS",
            "Python, FastAPI, React, JavaScript, PostgreSQL, SQLAlchemy, Alembic, Docker, Git, REST APIs, JWT, Pytest",
            "EXPERIENCE",
            "Software Developer Intern - Engineered 15 REST API endpoints reducing latency by 35% with 20 automated tests.",
            "PROJECTS",
            "PlacementPath - Architected full-stack SaaS platform with FastAPI, PostgreSQL migrations, Docker, and responsive React UI serving 100+ students.",
            "CERTIFICATIONS",
            "PostgreSQL Database Engineering Certificate - Coursera",
        ])

        with (
            patch("app.routers.portfolio.UPLOAD_DIR", self.upload_dir),
            patch("app.routers.resume_analyzer.UPLOAD_DIR", self.upload_dir),
        ):
            # Upload v1 PDF using existing /portfolio/resume endpoint
            up1 = self.client.post(
                "/portfolio/resume",
                headers=self.headers_a,
                files={"file": ("resume_v1.pdf", pdf_v1, "application/pdf")},
            )
            self.assertEqual(up1.status_code, 200)

            # Analyze v1
            an1 = self.client.post(
                "/resume-analyzer/analyze",
                headers=self.headers_a,
                json={
                    "target_role": "Full Stack Developer",
                    "job_title": "Full Stack SDE Intern",
                    "job_description": jd_text,
                },
            )
            self.assertEqual(an1.status_code, 201)
            v1 = an1.json()
            self.assertEqual(v1["version_number"], 1)
            self.assertIn("Python", v1["matched_skills"])
            self.assertIn("Docker & Linux", v1["missing_skills"])
            self.assertIn("FastAPI", v1["missing_skills"])
            self.assertTrue(v1["sections_detected"]["education"]["present"])
            self.assertTrue(v1["sections_detected"]["projects"]["present"])
            self.assertFalse(v1["sections_detected"]["experience"]["present"])
            self.assertIn("does not guarantee ATS", v1["disclaimer"])

            # Upload improved v2 PDF
            up2 = self.client.post(
                "/portfolio/resume",
                headers=self.headers_a,
                files={"file": ("resume_v2.pdf", pdf_v2, "application/pdf")},
            )
            self.assertEqual(up2.status_code, 200)

            # Analyze v2
            an2 = self.client.post(
                "/resume-analyzer/analyze",
                headers=self.headers_a,
                json={
                    "target_role": "Full Stack Developer",
                    "job_title": "Full Stack SDE Intern",
                    "job_description": jd_text,
                },
            )
            self.assertEqual(an2.status_code, 201)
            v2 = an2.json()
            self.assertEqual(v2["version_number"], 2)
            self.assertGreater(v2["overall_score"], v1["overall_score"])
            self.assertTrue(v2["sections_detected"]["experience"]["present"])
            self.assertTrue(v2["sections_detected"]["certifications"]["present"])

            # Compare v1 vs v2
            cmp_res = self.client.get(
                f"/resume-analyzer/compare?base_id={v1['id']}&target_id={v2['id']}",
                headers=self.headers_a,
            )
            self.assertEqual(cmp_res.status_code, 200)
            cmp_data = cmp_res.json()
            self.assertTrue(cmp_data["resume_file_changed"])
            self.assertGreater(cmp_data["overall_delta"], 0)
            self.assertIn("Docker & Linux", cmp_data["resolved_missing_skills"])
            self.assertIn("Experience", cmp_data["newly_detected_sections"])

            # Strict cross-user isolation: User B gets 404 on User A's analyses
            self.assertEqual(
                self.client.get(f"/resume-analyzer/{v1['id']}", headers=self.headers_b).status_code,
                404,
            )
            self.assertEqual(
                self.client.get(
                    f"/resume-analyzer/compare?base_id={v1['id']}&target_id={v2['id']}",
                    headers=self.headers_b,
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.delete(f"/resume-analyzer/{v1['id']}", headers=self.headers_b).status_code,
                404,
            )

            # Apply missing skill & learning task integrations (idempotent)
            skill_1 = self.client.post(
                "/resume-analyzer/apply-skill",
                headers=self.headers_a,
                json={"skill_name": "Docker & Linux"},
            )
            self.assertEqual(skill_1.status_code, 201)
            self.assertTrue(skill_1.json()["created"])

            skill_2 = self.client.post(
                "/resume-analyzer/apply-skill",
                headers=self.headers_a,
                json={"skill_name": "Docker & Linux"},
            )
            self.assertEqual(skill_2.status_code, 201)
            self.assertFalse(skill_2.json()["created"])

            task_1 = self.client.post(
                "/resume-analyzer/apply-roadmap-task",
                headers=self.headers_a,
                json={
                    "title": "Build foundational competency in Docker & Linux",
                    "description": "Write a multi-stage Dockerfile.",
                    "week_number": 2,
                },
            )
            self.assertEqual(task_1.status_code, 201)
            self.assertTrue(task_1.json()["created"])

            # Delete v1 analysis
            del_res = self.client.delete(
                f"/resume-analyzer/{v1['id']}",
                headers=self.headers_a,
            )
            self.assertEqual(del_res.status_code, 204)

    def test_rejects_empty_text_pdf(self) -> None:
        blank_pdf = build_minimal_pdf([""])
        with (
            patch("app.routers.portfolio.UPLOAD_DIR", self.upload_dir),
            patch("app.routers.resume_analyzer.UPLOAD_DIR", self.upload_dir),
        ):
            self.client.post(
                "/portfolio/resume",
                headers=self.headers_a,
                files={"file": ("blank.pdf", blank_pdf, "application/pdf")},
            )
            res = self.client.post(
                "/resume-analyzer/analyze",
                headers=self.headers_a,
                json={"target_role": "Software Developer"},
            )
            self.assertEqual(res.status_code, 422)
            self.assertIn("No selectable text", res.json()["detail"])


if __name__ == "__main__":
    unittest.main()
