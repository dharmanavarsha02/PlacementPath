from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_user,
    require_college_admin,
    require_faculty_or_admin,
)
from app.database import get_db
from app.models.activity import Activity
from app.models.college import (
    AcademicBatch,
    AuditLog,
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
    AuditLogItem,
    BatchCreate,
    DepartmentCreate,
    EnrollmentCreate,
    FacultyAssignmentCreate,
    FacultyOverviewResponse,
    FacultyTaskCreate,
    SectionCreate,
    StudentCollegeOverviewResponse,
    StudentPrivacyUpdateRequest,
    StudentTaskUpdateRequest,
    UserOnboardRoleRequest,
    UserRoleUpdateRequest,
)
from app.services.college_service import (
    build_admin_overview,
    build_faculty_overview,
    build_student_college_overview,
    generate_faculty_csv_report,
    is_faculty_authorized_for_scope,
    log_audit,
)


router = APIRouter(
    prefix="/college",
    tags=["College Placement Management"],
)


# ==========================================
# STUDENT COLLEGE ENROLLMENT & ASSIGNED TASKS
# ==========================================

@router.get("/my-enrollment", response_model=StudentCollegeOverviewResponse)
def get_my_college_enrollment(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_student_college_overview(db, current_user)


@router.patch("/my-enrollment/privacy")
def update_my_faculty_sharing_privacy(
    payload: StudentPrivacyUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enr = db.scalar(
        select(StudentEnrollment).where(StudentEnrollment.student_id == current_user.id)
    )
    if enr is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You are not currently enrolled in a college batch.",
        )

    enr.share_progress_with_faculty = payload.share_progress_with_faculty
    log_audit(
        db,
        actor=current_user,
        action="student_privacy_updated",
        target_type="student_enrollment",
        target_id=enr.id,
        details={"share_progress_with_faculty": payload.share_progress_with_faculty},
        college_id=enr.college_id,
    )
    db.commit()
    return {
        "share_progress_with_faculty": enr.share_progress_with_faculty,
        "message": (
            "Authorized faculty can now view your aggregated preparation progress."
            if enr.share_progress_with_faculty
            else "Faculty progress sharing paused. Your individual progress is hidden from faculty views."
        ),
    }


@router.patch("/my-tasks/{task_id}")
def update_my_assigned_task_status(
    task_id: int,
    payload: StudentTaskUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enr = db.scalar(
        select(StudentEnrollment).where(StudentEnrollment.student_id == current_user.id)
    )
    if enr is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be enrolled in a college batch to update assigned tasks.",
        )

    task = db.get(FacultyAssignedTask, task_id)
    if (
        task is None
        or task.college_id != enr.college_id
        or task.batch_id != enr.batch_id
        or (task.section_id is not None and task.section_id != enr.section_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned task not found for your batch/section.",
        )

    comp = db.scalar(
        select(StudentTaskCompletion).where(
            StudentTaskCompletion.task_id == task.id,
            StudentTaskCompletion.student_id == current_user.id,
        )
    )
    now = datetime.now(timezone.utc)
    if comp is None:
        comp = StudentTaskCompletion(
            task_id=task.id,
            student_id=current_user.id,
            status=payload.status,
            submission_note=payload.submission_note,
            completed_at=now if payload.status == "Completed" else None,
        )
        db.add(comp)
    else:
        comp.status = payload.status
        comp.submission_note = payload.submission_note
        comp.completed_at = now if payload.status == "Completed" else None

    if payload.status == "Completed":
        db.add(
            Activity(
                user_id=current_user.id,
                activity_type="faculty-task-completed",
                label=f"Completed college task: {task.title}",
            )
        )

    db.commit()
    return {
        "task_id": task.id,
        "status": comp.status,
        "submission_note": comp.submission_note,
        "completed_at": comp.completed_at,
        "message": f'Updated "{task.title}" to {comp.status}.',
    }


# ==========================================
# FACULTY & PLACEMENT COORDINATOR ENDPOINTS
# ==========================================

@router.get("/faculty/overview", response_model=FacultyOverviewResponse)
def get_faculty_dashboard_overview(
    batch_id: int | None = Query(default=None, ge=1),
    section_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    actor: User = Depends(require_faculty_or_admin),
):
    if batch_id is not None and not is_faculty_authorized_for_scope(
        db, actor, batch_id=batch_id, section_id=section_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access analytics for this batch or section.",
        )

    return build_faculty_overview(db, actor, batch_id=batch_id, section_id=section_id)


@router.post("/faculty/tasks", status_code=status.HTTP_201_CREATED)
def create_faculty_assigned_task(
    payload: FacultyTaskCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_faculty_or_admin),
):
    if not is_faculty_authorized_for_scope(
        db, actor, batch_id=payload.batch_id, section_id=payload.section_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only assign tasks to batches/sections explicitly assigned to you.",
        )

    task = FacultyAssignedTask(
        college_id=actor.college_id,
        assigned_by_id=actor.id,
        batch_id=payload.batch_id,
        section_id=payload.section_id,
        title=payload.title,
        description=payload.description,
        task_type=payload.task_type,
        topic=payload.topic,
        resource_url=str(payload.resource_url) if payload.resource_url else None,
        due_date=payload.due_date,
    )
    db.add(task)
    db.flush()

    log_audit(
        db,
        actor=actor,
        action="faculty_task_assigned",
        target_type="faculty_assigned_task",
        target_id=task.id,
        details={
            "batch_id": payload.batch_id,
            "section_id": payload.section_id,
            "task_type": payload.task_type,
            "title": payload.title,
        },
    )
    db.commit()
    return {
        "id": task.id,
        "title": task.title,
        "message": f'Assigned "{task.title}" to the selected batch/section.',
    }


@router.delete("/faculty/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty_assigned_task(
    task_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_faculty_or_admin),
):
    task = db.get(FacultyAssignedTask, task_id)
    if task is None or task.college_id != actor.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned task not found.",
        )
    if actor.role != "admin" and task.assigned_by_id != actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete tasks you assigned.",
        )

    log_audit(
        db,
        actor=actor,
        action="faculty_task_deleted",
        target_type="faculty_assigned_task",
        target_id=task.id,
        details={"title": task.title, "batch_id": task.batch_id},
    )
    db.delete(task)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/faculty/reports/export")
def export_faculty_csv_report(
    report_type: str = Query(default="students", pattern="^(students|batches)$"),
    batch_id: int | None = Query(default=None, ge=1),
    section_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    actor: User = Depends(require_faculty_or_admin),
):
    if batch_id is not None and not is_faculty_authorized_for_scope(
        db, actor, batch_id=batch_id, section_id=section_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to export reports for this batch or section.",
        )

    overview = build_faculty_overview(db, actor, batch_id=batch_id, section_id=section_id)
    filename, csv_content = generate_faculty_csv_report(overview, report_type=report_type)

    log_audit(
        db,
        actor=actor,
        action="export_csv_report",
        target_type="report",
        target_id=report_type,
        details={
            "report_type": report_type,
            "batch_id": batch_id,
            "section_id": section_id,
            "rows_exported": (
                len(overview.batch_summaries)
                if report_type == "batches"
                else len(overview.students)
            ),
        },
    )
    db.commit()

    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ==========================================
# COLLEGE ADMINISTRATOR ENDPOINTS
# ==========================================

@router.get("/admin/overview", response_model=AdminOverviewResponse)
def get_admin_dashboard_overview(
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    return build_admin_overview(db, admin)


@router.post("/admin/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    dept = Department(
        college_id=admin.college_id,
        name=payload.name,
        code=payload.code.upper(),
    )
    db.add(dept)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'Department code "{payload.code.upper()}" already exists in this college.',
        )

    log_audit(
        db,
        actor=admin,
        action="department_created",
        target_type="department",
        target_id=dept.id,
        details={"name": dept.name, "code": dept.code},
    )
    db.commit()
    return {"id": dept.id, "name": dept.name, "code": dept.code}


@router.post("/admin/batches", status_code=status.HTTP_201_CREATED)
def create_academic_batch(
    payload: BatchCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    dept = db.get(Department, payload.department_id)
    if dept is None or dept.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found in your college.",
        )

    batch = AcademicBatch(
        college_id=admin.college_id,
        department_id=dept.id,
        name=payload.name,
        graduation_year=payload.graduation_year,
    )
    db.add(batch)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'Batch "{payload.name}" already exists in {dept.name}.',
        )

    log_audit(
        db,
        actor=admin,
        action="batch_created",
        target_type="academic_batch",
        target_id=batch.id,
        details={
            "department_id": dept.id,
            "name": batch.name,
            "graduation_year": batch.graduation_year,
        },
    )
    db.commit()
    return {"id": batch.id, "name": batch.name, "graduation_year": batch.graduation_year}


@router.post("/admin/sections", status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    batch = db.get(AcademicBatch, payload.batch_id)
    if batch is None or batch.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic batch not found in your college.",
        )

    section = Section(
        college_id=admin.college_id,
        batch_id=batch.id,
        name=payload.name,
    )
    db.add(section)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'Section "{payload.name}" already exists in {batch.name}.',
        )

    log_audit(
        db,
        actor=admin,
        action="section_created",
        target_type="section",
        target_id=section.id,
        details={"batch_id": batch.id, "name": section.name},
    )
    db.commit()
    return {"id": section.id, "name": section.name, "batch_id": batch.id}


@router.post("/admin/enrollments", status_code=status.HTTP_201_CREATED)
def enroll_student(
    payload: EnrollmentCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    student = db.scalar(
        select(User).where(User.email == payload.student_email.lower())
    )
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No registered user found with that email address.",
        )
    if student.college_id is not None and student.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot enroll a user who already belongs to a different college.",
        )

    dept = db.get(Department, payload.department_id)
    batch = db.get(AcademicBatch, payload.batch_id)
    if (
        dept is None
        or dept.college_id != admin.college_id
        or batch is None
        or batch.college_id != admin.college_id
        or batch.department_id != dept.id
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Department and batch must belong to your college and match each other.",
        )

    if payload.section_id is not None:
        sec = db.get(Section, payload.section_id)
        if sec is None or sec.batch_id != batch.id or sec.college_id != admin.college_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Section does not belong to the selected batch.",
            )

    student.college_id = admin.college_id

    existing = db.scalar(
        select(StudentEnrollment).where(StudentEnrollment.student_id == student.id)
    )
    if existing is not None:
        existing.department_id = dept.id
        existing.batch_id = batch.id
        existing.section_id = payload.section_id
        existing.roll_number = payload.roll_number
        enrollment = existing
        action_name = "student_enrollment_updated"
    else:
        enrollment = StudentEnrollment(
            college_id=admin.college_id,
            student_id=student.id,
            department_id=dept.id,
            batch_id=batch.id,
            section_id=payload.section_id,
            roll_number=payload.roll_number,
        )
        db.add(enrollment)
        db.flush()
        action_name = "student_enrolled"

    log_audit(
        db,
        actor=admin,
        action=action_name,
        target_type="student_enrollment",
        target_id=enrollment.id,
        details={
            "student_id": student.id,
            "student_email": student.email,
            "batch_id": batch.id,
            "section_id": payload.section_id,
        },
    )
    db.commit()
    return {
        "id": enrollment.id,
        "student_id": student.id,
        "message": f"Enrolled {student.name} into {batch.name}.",
    }


@router.delete("/admin/enrollments/{enrollment_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student_enrollment(
    enrollment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    enr = db.get(StudentEnrollment, enrollment_id)
    if enr is None or enr.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Enrollment not found in your college.",
        )

    log_audit(
        db,
        actor=admin,
        action="student_unenrolled",
        target_type="student_enrollment",
        target_id=enr.id,
        details={"student_id": enr.student_id, "batch_id": enr.batch_id},
    )
    db.delete(enr)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/admin/faculty-assignments", status_code=status.HTTP_201_CREATED)
def assign_faculty_permission(
    payload: FacultyAssignmentCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    faculty = db.get(User, payload.faculty_user_id)
    if faculty is None or faculty.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found in your college.",
        )
    if faculty.role not in ("faculty", "admin"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Target user must have the 'faculty' or 'admin' role before assigning batch permissions.",
        )

    batch = db.get(AcademicBatch, payload.batch_id)
    if batch is None or batch.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic batch not found in your college.",
        )

    if payload.section_id is not None:
        sec = db.get(Section, payload.section_id)
        if sec is None or sec.batch_id != batch.id or sec.college_id != admin.college_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Section does not belong to the selected batch.",
            )

    existing = db.scalar(
        select(FacultyAssignment).where(
            FacultyAssignment.faculty_id == faculty.id,
            FacultyAssignment.batch_id == batch.id,
            FacultyAssignment.section_id == payload.section_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This faculty assignment already exists.",
        )

    assignment = FacultyAssignment(
        college_id=admin.college_id,
        faculty_id=faculty.id,
        department_id=batch.department_id,
        batch_id=batch.id,
        section_id=payload.section_id,
        assigned_by_id=admin.id,
    )
    db.add(assignment)
    db.flush()

    log_audit(
        db,
        actor=admin,
        action="faculty_permission_granted",
        target_type="faculty_assignment",
        target_id=assignment.id,
        details={
            "faculty_id": faculty.id,
            "faculty_email": faculty.email,
            "batch_id": batch.id,
            "section_id": payload.section_id,
        },
    )
    db.commit()
    return {
        "id": assignment.id,
        "message": f"Authorized {faculty.name} for {batch.name}.",
    }


@router.delete(
    "/admin/faculty-assignments/{assignment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def revoke_faculty_permission(
    assignment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    assignment = db.get(FacultyAssignment, assignment_id)
    if assignment is None or assignment.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Faculty assignment not found in your college.",
        )

    log_audit(
        db,
        actor=admin,
        action="faculty_permission_revoked",
        target_type="faculty_assignment",
        target_id=assignment.id,
        details={
            "faculty_id": assignment.faculty_id,
            "batch_id": assignment.batch_id,
            "section_id": assignment.section_id,
        },
    )
    db.delete(assignment)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/admin/users/assign-role")
def onboard_and_assign_user_role(
    payload: UserOnboardRoleRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    target = db.scalar(select(User).where(User.email == payload.email.lower()))
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No registered account found with that email.",
        )
    if target.college_id is not None and target.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify a user belonging to another college.",
        )

    previous_role = target.role
    if target.id == admin.id and payload.role != "admin":
        other_admins = list(
            db.scalars(
                select(User).where(
                    User.college_id == admin.college_id,
                    User.role == "admin",
                    User.is_active.is_(True),
                    User.id != admin.id,
                )
            ).all()
        )
        if not other_admins:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Cannot demote the only active administrator of this college.",
            )

    target.college_id = admin.college_id
    target.role = payload.role

    log_audit(
        db,
        actor=admin,
        action="user_role_assigned",
        target_type="user",
        target_id=target.id,
        details={
            "target_email": target.email,
            "previous_role": previous_role,
            "new_role": payload.role,
        },
    )
    db.commit()
    return {
        "user_id": target.id,
        "role": target.role,
        "message": f"Assigned {target.name} ({target.email}) role '{target.role}'.",
    }


@router.patch("/admin/users/{user_id}/role")
def update_college_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    target = db.get(User, user_id)
    if target is None or target.college_id != admin.college_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found in your college.",
        )

    if target.id == admin.id and (payload.role != "admin" or payload.is_active is False):
        other_admins = list(
            db.scalars(
                select(User).where(
                    User.college_id == admin.college_id,
                    User.role == "admin",
                    User.is_active.is_(True),
                    User.id != admin.id,
                )
            ).all()
        )
        if not other_admins:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Cannot demote or deactivate the only active administrator of this college.",
            )

    previous_role = target.role
    previous_active = target.is_active
    target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active

    log_audit(
        db,
        actor=admin,
        action="user_role_updated",
        target_type="user",
        target_id=target.id,
        details={
            "target_email": target.email,
            "previous_role": previous_role,
            "new_role": target.role,
            "previous_active": previous_active,
            "new_active": target.is_active,
        },
    )
    db.commit()
    return {
        "user_id": target.id,
        "role": target.role,
        "is_active": target.is_active,
        "message": f"Updated {target.name} to role '{target.role}'.",
    }


@router.get("/admin/audit-logs", response_model=list[AuditLogItem])
def list_college_audit_logs(
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    admin: User = Depends(require_college_admin),
):
    logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.college_id == admin.college_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return [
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
    ]
