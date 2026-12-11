"""Repository layer for Student and StudentSkill database operations."""

from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.student import Student, StudentSkill
from app.schemas.student import StudentCreate


class StudentRepository:
    """Encapsulates all SQLAlchemy queries and persistence for students."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, student_id: int) -> Student | None:
        """Fetch a single student by primary key ID."""
        stmt = (
            select(Student)
            .options(selectinload(Student.skills))
            .where(Student.id == student_id)
        )
        return self.db.scalar(stmt)

    def get_by_registration_number(self, registration_number: str) -> Student | None:
        """Fetch a single student by unique registration number."""
        stmt = (
            select(Student)
            .options(selectinload(Student.skills))
            .where(Student.registration_number == registration_number)
        )
        return self.db.scalar(stmt)

    def list_students(
        self,
        *,
        search: str | None = None,
        department: str | None = None,
        graduation_year: int | None = None,
        min_cgpa: Decimal | None = None,
        max_backlogs: int | None = None,
        placement_status: str | None = None,
        skill: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Student], int]:
        """List, search, and filter students with deterministic ordering and pagination."""
        stmt = select(Student).options(selectinload(Student.skills))
        count_stmt = select(func.count(func.distinct(Student.id)))

        filters = []
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Student.full_name.ilike(pattern),
                    Student.registration_number.ilike(pattern),
                    Student.email.ilike(pattern),
                )
            )
        if department:
            filters.append(Student.department == department.strip().upper())
        if graduation_year is not None:
            filters.append(Student.graduation_year == graduation_year)
        if min_cgpa is not None:
            filters.append(Student.cgpa >= min_cgpa)
        if max_backlogs is not None:
            filters.append(Student.active_backlogs <= max_backlogs)
        if placement_status:
            filters.append(Student.placement_status == placement_status.strip().lower())

        if skill:
            skill_pattern = f"%{skill.strip()}%"
            stmt = stmt.join(Student.skills).where(StudentSkill.skill_name.ilike(skill_pattern))
            count_stmt = count_stmt.join(Student.skills).where(
                StudentSkill.skill_name.ilike(skill_pattern)
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = self.db.scalar(count_stmt) or 0
        stmt = stmt.distinct().order_by(Student.id.asc()).limit(limit).offset(offset)
        items = list(self.db.scalars(stmt).all())
        return items, int(total)

    def upsert_student(self, data: StudentCreate) -> tuple[Student, bool]:
        """Insert or update a student by registration_number without creating duplicates."""
        existing = self.get_by_registration_number(data.registration_number)
        created = existing is None

        if existing is None:
            student = Student(
                registration_number=data.registration_number,
                full_name=data.full_name,
                email=str(data.email),
                department=data.department,
                graduation_year=data.graduation_year,
                cgpa=data.cgpa,
                class_10_percentage=data.class_10_percentage,
                class_12_percentage=data.class_12_percentage,
                active_backlogs=data.active_backlogs,
                placement_status=data.placement_status,
                notification_preferences=data.notification_preferences,
            )
            self.db.add(student)
            self.db.flush()
        else:
            student = existing
            student.full_name = data.full_name
            student.email = str(data.email)
            student.department = data.department
            student.graduation_year = data.graduation_year
            student.cgpa = data.cgpa
            student.class_10_percentage = data.class_10_percentage
            student.class_12_percentage = data.class_12_percentage
            student.active_backlogs = data.active_backlogs
            student.placement_status = data.placement_status
            student.notification_preferences = data.notification_preferences

        self._sync_skills(student, data.skills)
        return student, created

    def _sync_skills(self, student: Student, desired_skills: list[str]) -> None:
        """Synchronize student_skills rows cleanly without duplicates."""
        desired_map = {s.lower(): s for s in desired_skills}
        existing_map = {sk.skill_name.lower(): sk for sk in student.skills}

        for key in list(existing_map.keys()):
            if key not in desired_map:
                self.db.delete(existing_map[key])

        for key, display_name in desired_map.items():
            if key not in existing_map:
                student.skills.append(
                    StudentSkill(skill_name=display_name, proficiency_level="intermediate")
                )

    def get_statistics(self) -> dict:
        """Compute aggregate student counts and department/batch breakdowns."""
        total = int(self.db.scalar(select(func.count(Student.id))) or 0)
        placed = int(
            self.db.scalar(
                select(func.count(Student.id)).where(Student.placement_status == "placed")
            )
            or 0
        )
        unplaced = int(
            self.db.scalar(
                select(func.count(Student.id)).where(Student.placement_status == "unplaced")
            )
            or 0
        )
        opted_out = int(
            self.db.scalar(
                select(func.count(Student.id)).where(Student.placement_status == "opted_out")
            )
            or 0
        )
        with_backlogs = int(
            self.db.scalar(
                select(func.count(Student.id)).where(Student.active_backlogs > 0)
            )
            or 0
        )
        avg_cgpa_raw = self.db.scalar(select(func.avg(Student.cgpa)))
        avg_cgpa = round(float(avg_cgpa_raw), 2) if avg_cgpa_raw is not None else 0.0

        dept_rows = self.db.execute(
            select(
                Student.department,
                func.count(Student.id),
                func.avg(Student.cgpa),
            )
            .group_by(Student.department)
            .order_by(Student.department.asc())
        ).all()

        placed_by_dept_rows = self.db.execute(
            select(Student.department, func.count(Student.id))
            .where(Student.placement_status == "placed")
            .group_by(Student.department)
        ).all()
        placed_map = {dept: int(cnt) for dept, cnt in placed_by_dept_rows}

        by_department = [
            {
                "department": dept,
                "count": int(cnt),
                "avg_cgpa": round(float(dept_avg or 0.0), 2),
                "placed_count": placed_map.get(dept, 0),
            }
            for dept, cnt, dept_avg in dept_rows
        ]

        year_rows = self.db.execute(
            select(Student.graduation_year, func.count(Student.id))
            .group_by(Student.graduation_year)
            .order_by(Student.graduation_year.asc())
        ).all()
        by_graduation_year = {int(yr): int(cnt) for yr, cnt in year_rows}

        return {
            "total_students": total,
            "placed_students": placed,
            "unplaced_students": unplaced,
            "opted_out_students": opted_out,
            "students_with_backlogs": with_backlogs,
            "average_cgpa": avg_cgpa,
            "by_department": by_department,
            "by_graduation_year": by_graduation_year,
        }
