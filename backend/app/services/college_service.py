from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import io
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.college import (
    AcademicBatch,
    AuditLog,
    College,
    Department,
    FacultyAssignedTask,
    FacultyAssignment,
    Section,
    StudentEnrollment,
    StudentTaskCompletion,
)
from app.models.user import User
from app.schemas.college import (
    AdminOverviewResponse,
    AdminUserSummary,
    AuditLogItem,
    AuthorizedScopeBatch,
    BatchAnalyticsSummary,
    BatchResponse,
    CollegeSummary,
    DepartmentResponse,
    EnrollmentResponse,
    FacultyAssignmentResponse,
    FacultyOverviewResponse,
    FacultyStudentProgressRow,
    FacultyTaskResponse,
    GapFrequencyItem,
    ReadinessDistributionItem,
    SectionResponse,
    StudentAssignedTaskItem,
    StudentCollegeOverviewResponse,
)
from app.services.ai_assistant_service import analyze_skill_gaps, build_student_context
from app.services.interview_prep_service import build_interview_analytics
from app.services.readiness_service import compute_placement_readiness


PRIVACY_NOTICE = (
    "Privacy-aware academic analytics only: faculty views are strictly restricted to explicitly "
    "assigned batches/sections and exclude private resume PDFs, AI mentor chats, interview transcripts, "
    "and students who opt out of faculty progress sharing."
)

READINESS_BANDS_ORDER = (
    "Getting Started",
    "Building Foundation",
    "Interview-Capable",
    "Placement-Ready Momentum",
)


def log_audit(
    db: Session,
    actor: User,
    action: str,
    target_type: str,
    target_id: str | int | None = None,
    details: dict[str, Any] | None = None,
    college_id: int | None = None,
) -> AuditLog:
    entry = AuditLog(
        college_id=college_id if college_id is not None else actor.college_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        actor_role=actor.role,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        details=details or {},
    )
    db.add(entry)
    return entry


def _csv_safe(value: Any) -> str:
    text_val = "" if value is None else str(value)
    if text_val and text_val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text_val}"
    return text_val


def is_faculty_authorized_for_scope(
    db: Session,
    actor: User,
    batch_id: int,
    section_id: int | None = None,
) -> bool:
    if actor.college_id is None:
        return False

    batch = db.get(AcademicBatch, batch_id)
    if batch is None or batch.college_id != actor.college_id:
        return False

    if section_id is not None:
        sec = db.get(Section, section_id)
        if sec is None or sec.batch_id != batch_id or sec.college_id != actor.college_id:
            return False

    if actor.role == "admin":
        return True

    if actor.role != "faculty":
        return False

    assignments = list(
        db.scalars(
            select(FacultyAssignment).where(
                FacultyAssignment.college_id == actor.college_id,
                FacultyAssignment.faculty_id == actor.id,
                FacultyAssignment.batch_id == batch_id,
            )
        ).all()
    )
    if not assignments:
        return False

    # Whole-batch assignment (section_id IS NULL) covers all sections & batch-level tasks
    if any(a.section_id is None for a in assignments):
        return True

    # Otherwise must match the specific authorized section
    if section_id is not None:
        return any(a.section_id == section_id for a in assignments)

    return False


def get_authorized_enrollments_and_scope(
    db: Session,
    actor: User,
    batch_id: int | None = None,
    section_id: int | None = None,
) -> tuple[list[AuthorizedScopeBatch], list[StudentEnrollment]]:
    assert actor.college_id is not None

    all_enrollments = list(
        db.scalars(
            select(StudentEnrollment)
            .where(StudentEnrollment.college_id == actor.college_id)
            .options(
                selectinload(StudentEnrollment.student),
                selectinload(StudentEnrollment.department),
                selectinload(StudentEnrollment.batch),
                selectinload(StudentEnrollment.section),
            )
            .order_by(StudentEnrollment.id.asc())
        ).all()
    )

    if actor.role == "admin":
        batches = list(
            db.scalars(
                select(AcademicBatch)
                .where(AcademicBatch.college_id == actor.college_id)
                .options(selectinload(AcademicBatch.department))
                .order_by(AcademicBatch.graduation_year.desc(), AcademicBatch.name.asc())
            ).all()
        )
        scope = [
            AuthorizedScopeBatch(
                batch_id=b.id,
                batch_name=b.name,
                department_name=b.department.name if b.department else "",
                section_id=None,
                section_name=None,
            )
            for b in batches
        ]
        filtered = all_enrollments
    else:
        assignments = list(
            db.scalars(
                select(FacultyAssignment).where(
                    FacultyAssignment.college_id == actor.college_id,
                    FacultyAssignment.faculty_id == actor.id,
                )
            ).all()
        )
        batch_ids = {a.batch_id for a in assignments}
        dept_map = {
            d.id: d.name
            for d in db.scalars(
                select(Department).where(Department.college_id == actor.college_id)
            ).all()
        }
        batch_map = {
            b.id: b
            for b in db.scalars(
                select(AcademicBatch).where(AcademicBatch.id.in_(batch_ids))
            ).all()
        } if batch_ids else {}
        section_ids = {a.section_id for a in assignments if a.section_id is not None}
        section_map = {
            s.id: s.name
            for s in db.scalars(
                select(Section).where(Section.id.in_(section_ids))
            ).all()
        } if section_ids else {}

        scope = [
            AuthorizedScopeBatch(
                batch_id=a.batch_id,
                batch_name=batch_map[a.batch_id].name if a.batch_id in batch_map else f"Batch #{a.batch_id}",
                department_name=dept_map.get(a.department_id, ""),
                section_id=a.section_id,
                section_name=section_map.get(a.section_id) if a.section_id else None,
            )
            for a in assignments
        ]

        filtered = []
        for enr in all_enrollments:
            if any(
                a.batch_id == enr.batch_id
                and (a.section_id is None or a.section_id == enr.section_id)
                for a in assignments
            ):
                filtered.append(enr)

    if batch_id is not None:
        filtered = [e for e in filtered if e.batch_id == batch_id]
    if section_id is not None:
        filtered = [e for e in filtered if e.section_id == section_id]

    return scope, filtered


def _serialize_faculty_tasks(
    db: Session,
    actor: User,
    enrollments: list[StudentEnrollment],
    batch_id: int | None = None,
    section_id: int | None = None,
) -> tuple[list[FacultyTaskResponse], dict[int, tuple[int, int]]]:
    assert actor.college_id is not None

    stmt = (
        select(FacultyAssignedTask)
        .where(FacultyAssignedTask.college_id == actor.college_id)
        .options(selectinload(FacultyAssignedTask.completions))
        .order_by(FacultyAssignedTask.created_at.desc())
    )
    if batch_id is not None:
        stmt = stmt.where(FacultyAssignedTask.batch_id == batch_id)
    if section_id is not None:
        stmt = stmt.where(
            or_(
                FacultyAssignedTask.section_id.is_(None),
                FacultyAssignedTask.section_id == section_id,
            )
        )

    raw_tasks = list(db.scalars(stmt).all())

    # Filter tasks to those inside actor's authorized scope
    if actor.role == "faculty":
        raw_tasks = [
            t
            for t in raw_tasks
            if is_faculty_authorized_for_scope(db, actor, t.batch_id, t.section_id)
        ]

    batch_map = {
        b.id: b.name
        for b in db.scalars(
            select(AcademicBatch).where(AcademicBatch.college_id == actor.college_id)
        ).all()
    }
    section_map = {
        s.id: s.name
        for s in db.scalars(
            select(Section).where(Section.college_id == actor.college_id)
        ).all()
    }
    creator_ids = {t.assigned_by_id for t in raw_tasks}
    creator_map = {
        u.id: u.name
        for u in db.scalars(select(User).where(User.id.in_(creator_ids))).all()
    } if creator_ids else {}

    student_task_totals: dict[int, list[int]] = defaultdict(lambda: [0, 0])  # [completed, total]
    serialized: list[FacultyTaskResponse] = []

    for task in raw_tasks:
        eligible_student_ids = {
            e.student_id
            for e in enrollments
            if e.batch_id == task.batch_id
            and (task.section_id is None or e.section_id == task.section_id)
        }
        comp_by_student = {
            c.student_id: c.status
            for c in task.completions
            if c.student_id in eligible_student_ids
        }

        completed_cnt = sum(1 for st in comp_by_student.values() if st == "Completed")
        in_prog_cnt = sum(1 for st in comp_by_student.values() if st == "In Progress")
        total_eligible = len(eligible_student_ids)
        pending_cnt = max(0, total_eligible - completed_cnt - in_prog_cnt)
        rate = round((completed_cnt / total_eligible) * 100) if total_eligible > 0 else 0

        for sid in eligible_student_ids:
            student_task_totals[sid][1] += 1
            if comp_by_student.get(sid) == "Completed":
                student_task_totals[sid][0] += 1

        serialized.append(
            FacultyTaskResponse(
                id=task.id,
                batch_id=task.batch_id,
                batch_name=batch_map.get(task.batch_id, f"Batch #{task.batch_id}"),
                section_id=task.section_id,
                section_name=section_map.get(task.section_id) if task.section_id else None,
                assigned_by_name=creator_map.get(task.assigned_by_id, "Faculty"),
                title=task.title,
                description=task.description,
                task_type=task.task_type,
                topic=task.topic,
                resource_url=task.resource_url,
                due_date=task.due_date,
                assigned_students_count=total_eligible,
                completed_count=completed_cnt,
                in_progress_count=in_prog_cnt,
                pending_count=pending_cnt,
                completion_rate=rate,
                created_at=task.created_at,
            )
        )

    student_task_map = {sid: (vals[0], vals[1]) for sid, vals in student_task_totals.items()}
    return serialized, student_task_map


def build_faculty_overview(
    db: Session,
    actor: User,
    batch_id: int | None = None,
    section_id: int | None = None,
) -> FacultyOverviewResponse:
    assert actor.college_id is not None
    college = db.get(College, actor.college_id)
    assert college is not None

    scope, authorized_enrollments = get_authorized_enrollments_and_scope(
        db, actor, batch_id=batch_id, section_id=section_id
    )
    consented = [e for e in authorized_enrollments if e.share_progress_with_faculty]
    opted_out_count = len(authorized_enrollments) - len(consented)

    tasks_list, student_task_map = _serialize_faculty_tasks(
        db, actor, consented, batch_id=batch_id, section_id=section_id
    )

    band_counts: Counter[str] = Counter()
    topic_gap_counter: Counter[str] = Counter()
    skill_gap_counter: Counter[str] = Counter()

    student_rows: list[FacultyStudentProgressRow] = []
    batch_bucket: dict[int, list[FacultyStudentProgressRow]] = defaultdict(list)
    batch_meta: dict[int, tuple[str, str, int, int]] = {}

    for enr in authorized_enrollments:
        if enr.batch_id not in batch_meta:
            batch_meta[enr.batch_id] = (
                enr.batch.name if enr.batch else f"Batch #{enr.batch_id}",
                enr.department.name if enr.department else "",
                enr.batch.graduation_year if enr.batch else 0,
                0,
            )
        name, dname, gyear, cnt = batch_meta[enr.batch_id]
        batch_meta[enr.batch_id] = (name, dname, gyear, cnt + 1)

    for enr in consented:
        student = enr.student
        if student is None:
            continue

        readiness = compute_placement_readiness(db, student, persist_snapshot=False)
        ctx = build_student_context(db, student)
        gaps = analyze_skill_gaps(ctx)
        iv = build_interview_analytics(db, student)

        pillar_by_key = {p.key: p.score for p in readiness.pillars}
        tasks_done, tasks_total = student_task_map.get(student.id, (0, 0))
        task_rate = round((tasks_done / tasks_total) * 100) if tasks_total > 0 else 100

        support_reasons: list[str] = []
        if readiness.overall_score < 50:
            support_reasons.append(f"Readiness below 50 ({readiness.overall_score}/100)")
        if ctx.dsa.consistency.consistency_score < 35:
            support_reasons.append(f"Low 30d consistency ({ctx.dsa.consistency.consistency_score}%)")
        if iv.completed_sessions == 0:
            support_reasons.append("No mock interview completed yet")
        if tasks_total > 0 and task_rate < 50:
            support_reasons.append(f"Assigned tasks behind ({tasks_done}/{tasks_total})")

        needs_support = (
            readiness.overall_score < 50
            or ctx.dsa.consistency.consistency_score < 35
            or (tasks_total > 0 and task_rate < 50)
        )

        band_counts[readiness.readiness_band] += 1

        # Topic gaps: weak topics + top uncovered core topics
        student_topic_gaps = {w.topic for w in ctx.dsa.weak_topics} | set(
            ctx.dsa.uncovered_core_topics[:4]
        )
        for topic in student_topic_gaps:
            topic_gap_counter[topic] += 1

        for sk in gaps.skills:
            if sk.status == "Missing":
                skill_gap_counter[sk.skill_name] += 1

        row = FacultyStudentProgressRow(
            student_id=student.id,
            student_name=student.name,
            roll_number=enr.roll_number,
            department_name=enr.department.name if enr.department else "",
            batch_id=enr.batch_id,
            batch_name=enr.batch.name if enr.batch else f"Batch #{enr.batch_id}",
            section_name=enr.section.name if enr.section else None,
            target_role=readiness.target_role,
            dsa_solved=max(ctx.dsa.solved_count, ctx.dsa.external_profiles_solved),
            consistency_score=ctx.dsa.consistency.consistency_score,
            current_streak_days=ctx.dsa.consistency.current_streak_days,
            avg_skill_proficiency=ctx.snapshot.avg_skill_proficiency,
            mock_sessions_completed=iv.completed_sessions,
            mock_average_score=iv.overall_average_score,
            resume_readiness_score=pillar_by_key.get("resume", 0),
            overall_readiness_score=readiness.overall_score,
            readiness_band=readiness.readiness_band,
            assigned_tasks_completed=tasks_done,
            assigned_tasks_total=tasks_total,
            needs_support=needs_support,
            support_reasons=support_reasons,
        )
        student_rows.append(row)
        batch_bucket[enr.batch_id].append(row)

    # Sort students requiring support first, then lowest readiness first
    student_rows.sort(
        key=lambda r: (0 if r.needs_support else 1, r.overall_readiness_score, r.student_name.lower())
    )

    n = len(student_rows)
    avg_readiness = round(sum(r.overall_readiness_score for r in student_rows) / n) if n else 0
    avg_dsa = round(sum(r.dsa_solved for r in student_rows) / n, 1) if n else 0.0
    avg_cons = round(sum(r.consistency_score for r in student_rows) / n) if n else 0
    iv_scores = [r.mock_average_score for r in student_rows if r.mock_average_score is not None]
    avg_iv = round(sum(iv_scores) / len(iv_scores)) if iv_scores else None
    support_cnt = sum(1 for r in student_rows if r.needs_support)

    batch_summaries: list[BatchAnalyticsSummary] = []
    for bid, (bname, dname, gyear, total_enrolled) in batch_meta.items():
        b_rows = batch_bucket.get(bid, [])
        bn = len(b_rows)
        b_iv_scores = [r.mock_average_score for r in b_rows if r.mock_average_score is not None]
        batch_summaries.append(
            BatchAnalyticsSummary(
                batch_id=bid,
                batch_name=bname,
                department_name=dname,
                graduation_year=gyear,
                students_count=total_enrolled,
                consented_count=bn,
                avg_readiness_score=round(sum(r.overall_readiness_score for r in b_rows) / bn) if bn else 0,
                avg_dsa_solved=round(sum(r.dsa_solved for r in b_rows) / bn, 1) if bn else 0.0,
                avg_consistency_score=round(sum(r.consistency_score for r in b_rows) / bn) if bn else 0,
                avg_skill_proficiency=round(sum(r.avg_skill_proficiency for r in b_rows) / bn) if bn else 0,
                avg_interview_score=round(sum(b_iv_scores) / len(b_iv_scores)) if b_iv_scores else None,
                support_needed_count=sum(1 for r in b_rows if r.needs_support),
            )
        )
    batch_summaries.sort(key=lambda item: (-item.graduation_year, item.batch_name))

    readiness_dist = [
        ReadinessDistributionItem(band=band, count=band_counts.get(band, 0))
        for band in READINESS_BANDS_ORDER
    ]

    topic_gaps = [
        GapFrequencyItem(
            name=name,
            affected_students=count,
            affected_percent=round((count / n) * 100) if n else 0,
        )
        for name, count in topic_gap_counter.most_common(10)
    ]

    skill_gaps = [
        GapFrequencyItem(
            name=name,
            affected_students=count,
            affected_percent=round((count / n) * 100) if n else 0,
        )
        for name, count in skill_gap_counter.most_common(10)
    ]

    return FacultyOverviewResponse(
        college=CollegeSummary(
            id=college.id,
            name=college.name,
            code=college.code,
            domain=college.domain,
        ),
        viewer_role=actor.role,
        authorized_scope=scope,
        total_authorized_students=len(authorized_enrollments),
        consented_students_count=len(consented),
        privacy_opted_out_count=opted_out_count,
        avg_readiness_score=avg_readiness,
        avg_dsa_solved=avg_dsa,
        avg_consistency_score=avg_cons,
        avg_interview_score=avg_iv,
        support_needed_count=support_cnt,
        readiness_distribution=readiness_dist,
        batch_summaries=batch_summaries,
        topic_gaps=topic_gaps,
        skill_gaps=skill_gaps,
        students=student_rows,
        tasks=tasks_list,
        privacy_notice=PRIVACY_NOTICE,
    )


def generate_faculty_csv_report(
    overview: FacultyOverviewResponse,
    report_type: str = "students",
) -> tuple[str, str]:
    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_type == "batches":
        writer.writerow([
            "Batch",
            "Department",
            "Graduation Year",
            "Enrolled Students",
            "Consented Students",
            "Avg Readiness (/100)",
            "Avg DSA Solved",
            "Avg Consistency (%)",
            "Avg Skill Proficiency (%)",
            "Avg Mock Interview (%)",
            "Students Needing Support",
        ])
        for b in overview.batch_summaries:
            writer.writerow([
                _csv_safe(b.batch_name),
                _csv_safe(b.department_name),
                b.graduation_year,
                b.students_count,
                b.consented_count,
                b.avg_readiness_score,
                b.avg_dsa_solved,
                b.avg_consistency_score,
                b.avg_skill_proficiency,
                "" if b.avg_interview_score is None else b.avg_interview_score,
                b.support_needed_count,
            ])
        filename = f"placementpath_batch_report_{overview.college.code.lower()}.csv"
    else:
        # Privacy-safe student progress report (no emails, resumes, chats, or private notes)
        writer.writerow([
            "Student Name",
            "Roll Number",
            "Department",
            "Batch",
            "Section",
            "Target Role",
            "DSA Solved",
            "Consistency (%)",
            "Streak (Days)",
            "Avg Skill Proficiency (%)",
            "Mock Sessions",
            "Mock Avg Score (%)",
            "Resume Readiness (/100)",
            "Placement Readiness (/100)",
            "Readiness Band",
            "Assigned Tasks Completed",
            "Needs Academic Support",
            "Support Indicators",
        ])
        for s in overview.students:
            writer.writerow([
                _csv_safe(s.student_name),
                _csv_safe(s.roll_number or ""),
                _csv_safe(s.department_name),
                _csv_safe(s.batch_name),
                _csv_safe(s.section_name or "All"),
                _csv_safe(s.target_role),
                s.dsa_solved,
                s.consistency_score,
                s.current_streak_days,
                s.avg_skill_proficiency,
                s.mock_sessions_completed,
                "" if s.mock_average_score is None else s.mock_average_score,
                s.resume_readiness_score,
                s.overall_readiness_score,
                _csv_safe(s.readiness_band),
                f"{s.assigned_tasks_completed}/{s.assigned_tasks_total}",
                "Yes" if s.needs_support else "No",
                _csv_safe("; ".join(s.support_reasons)),
            ])
        filename = f"placementpath_student_progress_{overview.college.code.lower()}.csv"

    return filename, buf.getvalue()


def build_admin_overview(db: Session, admin: User) -> AdminOverviewResponse:
    assert admin.college_id is not None
    college = db.get(College, admin.college_id)
    assert college is not None

    departments = list(
        db.scalars(
            select(Department)
            .where(Department.college_id == college.id)
            .order_by(Department.name.asc())
        ).all()
    )
    batches = list(
        db.scalars(
            select(AcademicBatch)
            .where(AcademicBatch.college_id == college.id)
            .options(selectinload(AcademicBatch.department))
            .order_by(AcademicBatch.graduation_year.desc(), AcademicBatch.name.asc())
        ).all()
    )
    sections = list(
        db.scalars(
            select(Section)
            .where(Section.college_id == college.id)
            .options(selectinload(Section.batch))
            .order_by(Section.batch_id.asc(), Section.name.asc())
        ).all()
    )
    enrollments = list(
        db.scalars(
            select(StudentEnrollment)
            .where(StudentEnrollment.college_id == college.id)
            .options(
                selectinload(StudentEnrollment.student),
                selectinload(StudentEnrollment.department),
                selectinload(StudentEnrollment.batch),
                selectinload(StudentEnrollment.section),
            )
            .order_by(StudentEnrollment.enrolled_at.desc())
        ).all()
    )
    assignments = list(
        db.scalars(
            select(FacultyAssignment)
            .where(FacultyAssignment.college_id == college.id)
            .order_by(FacultyAssignment.created_at.desc())
        ).all()
    )
    users = list(
        db.scalars(
            select(User)
            .where(User.college_id == college.id)
            .order_by(User.role.asc(), User.name.asc())
        ).all()
    )
    logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.college_id == college.id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(60)
        ).all()
    )

    batches_by_dept = Counter(b.department_id for b in batches)
    students_by_dept = Counter(e.department_id for e in enrollments)
    sections_by_batch = Counter(s.batch_id for s in sections)
    students_by_batch = Counter(e.batch_id for e in enrollments)
    students_by_section = Counter(e.section_id for e in enrollments if e.section_id)
    enr_batch_by_student = {
        e.student_id: (e.batch.name if e.batch else f"Batch #{e.batch_id}")
        for e in enrollments
    }

    dept_name_map = {d.id: d.name for d in departments}
    batch_name_map = {b.id: b.name for b in batches}
    section_name_map = {s.id: s.name for s in sections}
    user_map = {u.id: u for u in users}

    return AdminOverviewResponse(
        college=CollegeSummary(
            id=college.id,
            name=college.name,
            code=college.code,
            domain=college.domain,
        ),
        departments=[
            DepartmentResponse(
                id=d.id,
                college_id=d.college_id,
                name=d.name,
                code=d.code,
                batches_count=batches_by_dept.get(d.id, 0),
                students_count=students_by_dept.get(d.id, 0),
            )
            for d in departments
        ],
        batches=[
            BatchResponse(
                id=b.id,
                college_id=b.college_id,
                department_id=b.department_id,
                department_name=b.department.name if b.department else "",
                name=b.name,
                graduation_year=b.graduation_year,
                sections_count=sections_by_batch.get(b.id, 0),
                students_count=students_by_batch.get(b.id, 0),
            )
            for b in batches
        ],
        sections=[
            SectionResponse(
                id=s.id,
                college_id=s.college_id,
                batch_id=s.batch_id,
                batch_name=s.batch.name if s.batch else "",
                name=s.name,
                students_count=students_by_section.get(s.id, 0),
            )
            for s in sections
        ],
        users=[
            AdminUserSummary(
                id=u.id,
                name=u.name,
                email=u.email,
                role=u.role,
                college_id=u.college_id,
                is_active=u.is_active,
                target_role=u.target_role,
                enrolled_batch=enr_batch_by_student.get(u.id),
            )
            for u in users
        ],
        enrollments=[
            EnrollmentResponse(
                id=e.id,
                student_id=e.student_id,
                student_name=e.student.name if e.student else "Student",
                student_email=e.student.email if e.student else "",
                department_id=e.department_id,
                department_name=e.department.name if e.department else "",
                batch_id=e.batch_id,
                batch_name=e.batch.name if e.batch else "",
                section_id=e.section_id,
                section_name=e.section.name if e.section else None,
                roll_number=e.roll_number,
                share_progress_with_faculty=e.share_progress_with_faculty,
                enrolled_at=e.enrolled_at,
            )
            for e in enrollments
        ],
        faculty_assignments=[
            FacultyAssignmentResponse(
                id=a.id,
                faculty_id=a.faculty_id,
                faculty_name=user_map[a.faculty_id].name if a.faculty_id in user_map else f"User #{a.faculty_id}",
                faculty_email=user_map[a.faculty_id].email if a.faculty_id in user_map else "",
                department_id=a.department_id,
                department_name=dept_name_map.get(a.department_id, ""),
                batch_id=a.batch_id,
                batch_name=batch_name_map.get(a.batch_id, ""),
                section_id=a.section_id,
                section_name=section_name_map.get(a.section_id) if a.section_id else None,
                created_at=a.created_at,
            )
            for a in assignments
        ],
        audit_logs=[
            AuditLogItem(
                id=item.id,
                actor_email=item.actor_email,
                actor_role=item.actor_role,
                action=item.action,
                target_type=item.target_type,
                target_id=item.target_id,
                details=item.details or {},
                created_at=item.created_at,
            )
            for item in logs
        ],
    )


def build_student_college_overview(
    db: Session,
    student: User,
) -> StudentCollegeOverviewResponse:
    enr = db.scalar(
        select(StudentEnrollment)
        .where(StudentEnrollment.student_id == student.id)
        .options(
            selectinload(StudentEnrollment.department),
            selectinload(StudentEnrollment.batch),
            selectinload(StudentEnrollment.section),
        )
    )
    if enr is None:
        return StudentCollegeOverviewResponse(enrolled=False, tasks=[])

    college = db.get(College, enr.college_id)
    tasks_stmt = (
        select(FacultyAssignedTask)
        .where(
            FacultyAssignedTask.college_id == enr.college_id,
            FacultyAssignedTask.batch_id == enr.batch_id,
            or_(
                FacultyAssignedTask.section_id.is_(None),
                FacultyAssignedTask.section_id == enr.section_id,
            ),
        )
        .order_by(FacultyAssignedTask.due_date.asc().nullslast(), FacultyAssignedTask.created_at.desc())
    )
    tasks = list(db.scalars(tasks_stmt).all())

    task_ids = [t.id for t in tasks]
    completions = (
        {
            c.task_id: c
            for c in db.scalars(
                select(StudentTaskCompletion).where(
                    StudentTaskCompletion.student_id == student.id,
                    StudentTaskCompletion.task_id.in_(task_ids),
                )
            ).all()
        }
        if task_ids
        else {}
    )
    creator_ids = {t.assigned_by_id for t in tasks}
    creator_map = (
        {
            u.id: u.name
            for u in db.scalars(select(User).where(User.id.in_(creator_ids))).all()
        }
        if creator_ids
        else {}
    )

    items = []
    for t in tasks:
        comp = completions.get(t.id)
        items.append(
            StudentAssignedTaskItem(
                task_id=t.id,
                title=t.title,
                description=t.description,
                task_type=t.task_type,
                topic=t.topic,
                resource_url=t.resource_url,
                due_date=t.due_date,
                assigned_by_name=creator_map.get(t.assigned_by_id, "Faculty Coordinator"),
                batch_name=enr.batch.name if enr.batch else "",
                section_name=enr.section.name if (t.section_id and enr.section) else None,
                status=comp.status if comp else "Pending",
                submission_note=comp.submission_note if comp else None,
                completed_at=comp.completed_at if comp else None,
                created_at=t.created_at,
            )
        )

    return StudentCollegeOverviewResponse(
        enrolled=True,
        college_name=college.name if college else None,
        college_code=college.code if college else None,
        department_name=enr.department.name if enr.department else None,
        batch_name=enr.batch.name if enr.batch else None,
        section_name=enr.section.name if enr.section else None,
        roll_number=enr.roll_number,
        share_progress_with_faculty=enr.share_progress_with_faculty,
        tasks=items,
    )
