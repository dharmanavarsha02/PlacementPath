from datetime import date, timedelta
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.database import engine, get_db
from app.main import app
from app.models.ai_chat import AIChatMessage, AIChatSession
from app.models.college import AuditLog, College
from app.models.portfolio import Portfolio
from app.models.user import User


class TestCollegePlatformRBAC(unittest.TestCase):
    """Transactional integration & security tests for Phase 8 College Platform."""

    def setUp(self) -> None:
        assert engine is not None, "DATABASE_URL must be configured."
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

        # Two isolated colleges
        self.college_a = College(name="Alpha Engineering College", code="ALPHA-ENG")
        self.college_b = College(name="Beta Institute of Tech", code="BETA-TECH")
        self.db.add_all([self.college_a, self.college_b])
        self.db.flush()

        self.admin_a = User(
            name="Admin Alpha",
            email="admin_a@alpha.example.com",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            college_id=self.college_a.id,
        )
        self.admin_b = User(
            name="Admin Beta",
            email="admin_b@beta.example.com",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            college_id=self.college_b.id,
        )
        self.faculty_a = User(
            name="Prof. Sharma",
            email="faculty_a@alpha.example.com",
            hashed_password=hash_password("FacultyPass123!"),
            role="faculty",
            college_id=self.college_a.id,
        )
        self.student_1 = User(
            name="=EVIL_CSV_STUDENT",
            email="student1@alpha.example.com",
            hashed_password=hash_password("StudentPass123!"),
            role="student",
            target_role="Backend Developer",
        )
        self.student_2 = User(
            name="Student Two",
            email="student2@alpha.example.com",
            hashed_password=hash_password("StudentPass123!"),
            role="student",
            target_role="Software Developer",
        )
        self.db.add_all([
            self.admin_a,
            self.admin_b,
            self.faculty_a,
            self.student_1,
            self.student_2,
        ])
        self.db.commit()

        self.hdr_admin_a = {"Authorization": f"Bearer {create_access_token(self.admin_a.id)}"}
        self.hdr_admin_b = {"Authorization": f"Bearer {create_access_token(self.admin_b.id)}"}
        self.hdr_faculty_a = {"Authorization": f"Bearer {create_access_token(self.faculty_a.id)}"}
        self.hdr_s1 = {"Authorization": f"Bearer {create_access_token(self.student_1.id)}"}
        self.hdr_s2 = {"Authorization": f"Bearer {create_access_token(self.student_2.id)}"}

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()

    @classmethod
    def tearDownClass(cls) -> None:
        if engine is not None:
            engine.dispose()

    def test_public_registration_cannot_escalate_privileges(self) -> None:
        reg = self.client.post(
            "/auth/register",
            json={
                "name": "Self Escalator",
                "email": "escalate_test@example.com",
                "password": "StrongPassword123!",
                "role": "admin",
                "college_id": self.college_a.id,
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        body = reg.json()
        self.assertEqual(body["role"], "student")
        self.assertIsNone(body["college_id"])

        # Student must receive 403 on all faculty and admin endpoints
        self.assertEqual(
            self.client.get("/college/admin/overview", headers=self.hdr_s1).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/college/faculty/overview", headers=self.hdr_s1).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/college/admin/departments",
                json={"name": "Rogue", "code": "ROG"},
                headers=self.hdr_s1,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/college/faculty/reports/export", headers=self.hdr_s1).status_code,
            403,
        )

    def test_admin_workflow_faculty_scope_privacy_and_isolation(self) -> None:
        # Seed private student data (resume path + AI chat) to verify it NEVER leaks
        self.db.add(
            Portfolio(
                user_id=self.student_1.id,
                resume_name="SECRET_PRIVATE_RESUME.pdf",
                resume_path="/private/path/secret_resume.pdf",
            )
        )
        chat_sess = AIChatSession(
            user_id=self.student_1.id,
            title="PRIVATE_MENTOR_CHAT_SECRET",
        )
        self.db.add(chat_sess)
        self.db.flush()
        self.db.add(
            AIChatMessage(
                session_id=chat_sess.id,
                user_id=self.student_1.id,
                role="user",
                content="TOP_SECRET_STUDENT_CONFESSION",
            )
        )
        self.db.commit()

        # 1. Admin A sets up Department -> Batch -> Section A & Section B
        dept_res = self.client.post(
            "/college/admin/departments",
            json={"name": "Computer Science", "code": "cse"},
            headers=self.hdr_admin_a,
        )
        self.assertEqual(dept_res.status_code, 201, dept_res.text)
        dept_id = dept_res.json()["id"]

        batch_res = self.client.post(
            "/college/admin/batches",
            json={"department_id": dept_id, "name": "B.Tech CSE 2027", "graduation_year": 2027},
            headers=self.hdr_admin_a,
        )
        self.assertEqual(batch_res.status_code, 201, batch_res.text)
        batch_id = batch_res.json()["id"]

        sec_a_id = self.client.post(
            "/college/admin/sections",
            json={"batch_id": batch_id, "name": "Section A"},
            headers=self.hdr_admin_a,
        ).json()["id"]
        sec_b_id = self.client.post(
            "/college/admin/sections",
            json={"batch_id": batch_id, "name": "Section B"},
            headers=self.hdr_admin_a,
        ).json()["id"]

        # 2. Enroll Student 1 in Section A, Student 2 in Section B
        e1 = self.client.post(
            "/college/admin/enrollments",
            json={
                "student_email": self.student_1.email,
                "department_id": dept_id,
                "batch_id": batch_id,
                "section_id": sec_a_id,
                "roll_number": "23CS001",
            },
            headers=self.hdr_admin_a,
        )
        e2 = self.client.post(
            "/college/admin/enrollments",
            json={
                "student_email": self.student_2.email,
                "department_id": dept_id,
                "batch_id": batch_id,
                "section_id": sec_b_id,
                "roll_number": "23CS002",
            },
            headers=self.hdr_admin_a,
        )
        self.assertEqual(e1.status_code, 201, e1.text)
        self.assertEqual(e2.status_code, 201, e2.text)

        # 3. College Isolation: Admin B cannot access or enroll College A's student/dept/batch
        cross_dept = self.client.post(
            "/college/admin/batches",
            json={"department_id": dept_id, "name": "Hijack Batch", "graduation_year": 2027},
            headers=self.hdr_admin_b,
        )
        self.assertEqual(cross_dept.status_code, 404)

        cross_enr = self.client.post(
            "/college/admin/enrollments",
            json={
                "student_email": self.student_1.email,
                "department_id": dept_id,
                "batch_id": batch_id,
            },
            headers=self.hdr_admin_b,
        )
        self.assertEqual(cross_enr.status_code, 403)

        # 4. Before assignment, Faculty A sees 0 students
        fac_empty = self.client.get("/college/faculty/overview", headers=self.hdr_faculty_a)
        self.assertEqual(fac_empty.status_code, 200)
        self.assertEqual(fac_empty.json()["total_authorized_students"], 0)

        # 5. Admin A grants Faculty A explicit scope ONLY for Section A
        grant = self.client.post(
            "/college/admin/faculty-assignments",
            json={
                "faculty_user_id": self.faculty_a.id,
                "batch_id": batch_id,
                "section_id": sec_a_id,
            },
            headers=self.hdr_admin_a,
        )
        self.assertEqual(grant.status_code, 201, grant.text)

        # Faculty A sees ONLY Student 1 (Section A), NEVER Student 2 (Section B)
        fac_view = self.client.get("/college/faculty/overview", headers=self.hdr_faculty_a)
        self.assertEqual(fac_view.status_code, 200, fac_view.text)
        fac_body = fac_view.json()
        self.assertEqual(fac_body["total_authorized_students"], 1)
        self.assertEqual([s["student_id"] for s in fac_body["students"]], [self.student_1.id])

        # Verify zero private data leaked in JSON response
        raw_text = fac_view.text
        self.assertNotIn("SECRET_PRIVATE_RESUME", raw_text)
        self.assertNotIn("TOP_SECRET_STUDENT_CONFESSION", raw_text)
        self.assertNotIn("PRIVATE_MENTOR_CHAT_SECRET", raw_text)
        self.assertNotIn(self.student_1.email, raw_text)

        # Faculty A cannot directly query or assign tasks to Section B (403)
        self.assertEqual(
            self.client.get(
                f"/college/faculty/overview?batch_id={batch_id}&section_id={sec_b_id}",
                headers=self.hdr_faculty_a,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/college/faculty/tasks",
                json={
                    "batch_id": batch_id,
                    "section_id": sec_b_id,
                    "title": "Unauthorized Section B Task",
                    "task_type": "dsa_practice",
                },
                headers=self.hdr_faculty_a,
            ).status_code,
            403,
        )

        # 6. Faculty A assigns a DSA task to Section A -> Student 1 completes it
        task_res = self.client.post(
            "/college/faculty/tasks",
            json={
                "batch_id": batch_id,
                "section_id": sec_a_id,
                "title": "Solve 5 Dynamic Programming Problems",
                "task_type": "dsa_practice",
                "topic": "Dynamic Programming",
                "due_date": (date.today() + timedelta(days=5)).isoformat(),
            },
            headers=self.hdr_faculty_a,
        )
        self.assertEqual(task_res.status_code, 201, task_res.text)
        task_id = task_res.json()["id"]

        # Student 1 sees task and marks Completed; Student 2 (Section B) gets 404
        s1_enr = self.client.get("/college/my-enrollment", headers=self.hdr_s1).json()
        self.assertTrue(s1_enr["enrolled"])
        self.assertEqual(len(s1_enr["tasks"]), 1)

        s2_attempt = self.client.patch(
            f"/college/my-tasks/{task_id}",
            json={"status": "Completed"},
            headers=self.hdr_s2,
        )
        self.assertEqual(s2_attempt.status_code, 404)

        s1_done = self.client.patch(
            f"/college/my-tasks/{task_id}",
            json={"status": "Completed", "submission_note": "Completed all 5 DP problems"},
            headers=self.hdr_s1,
        )
        self.assertEqual(s1_done.status_code, 200)

        fac_after = self.client.get("/college/faculty/overview", headers=self.hdr_faculty_a).json()
        self.assertEqual(fac_after["tasks"][0]["completed_count"], 1)
        self.assertEqual(fac_after["tasks"][0]["completion_rate"], 100)

        # 7. CSV Export: verifies text/csv, formula injection neutralization, no emails/secrets
        csv_res = self.client.get(
            "/college/faculty/reports/export?report_type=students",
            headers=self.hdr_faculty_a,
        )
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.headers.get("content-type", ""))
        self.assertIn("'=EVIL_CSV_STUDENT", csv_res.text)
        self.assertNotIn("SECRET_PRIVATE_RESUME", csv_res.text)
        self.assertNotIn(self.student_1.email, csv_res.text)

        # 8. Student privacy opt-out hides individual student from Faculty A
        opt_out = self.client.patch(
            "/college/my-enrollment/privacy",
            json={"share_progress_with_faculty": False},
            headers=self.hdr_s1,
        )
        self.assertEqual(opt_out.status_code, 200)
        fac_private = self.client.get("/college/faculty/overview", headers=self.hdr_faculty_a).json()
        self.assertEqual(fac_private["privacy_opted_out_count"], 1)
        self.assertEqual(len(fac_private["students"]), 0)

        # 9. Audit logs recorded in College A and completely isolated from College B
        logs_a = self.client.get("/college/admin/audit-logs", headers=self.hdr_admin_a).json()
        actions_a = {log["action"] for log in logs_a}
        self.assertTrue(
            {
                "department_created",
                "batch_created",
                "section_created",
                "student_enrolled",
                "faculty_permission_granted",
                "faculty_task_assigned",
                "export_csv_report",
            }.issubset(actions_a)
        )
        logs_b = self.client.get("/college/admin/audit-logs", headers=self.hdr_admin_b).json()
        self.assertEqual(len(logs_b), 0)


if __name__ == "__main__":
    unittest.main()
