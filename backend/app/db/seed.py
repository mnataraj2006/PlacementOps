"""Idempotent synthetic database seeder for PlacementOps.

Generates 100 realistic, completely synthetic student records across
CSE, IT, ECE, EEE, MECH, and CIVIL departments with explicit edge cases.
"""

from decimal import Decimal
import logging
import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import UserRole, hash_password
from app.db.session import SessionLocal
from app.models.recruitment import Company
from app.models.user import User
from app.repositories.student_repository import StudentRepository
from app.schemas.student import StudentCreate

logger = logging.getLogger(__name__)

DEPARTMENTS = ["CSE", "IT", "ECE", "EEE", "MECH", "CIVIL"]
BATCH_YEARS = [2025, 2026, 2027]

FIRST_NAMES = [
    "Aarav", "Aditi", "Akash", "Ananya", "Arjun", "Bhavna", "Chirag", "Deepika",
    "Dev", "Divya", "Esha", "Gaurav", "Harini", "Ishaan", "Jhanvi", "Karthik",
    "Kavya", "Lakshmi", "Manish", "Meera", "Nikhil", "Nithya", "Pranav", "Priya",
    "Rahul", "Riya", "Rohan", "Sahana", "Sanjay", "Sneha", "Siddharth", "Tanvi",
    "Varun", "Vidya", "Vikram", "Yash",
]

LAST_NAMES = [
    "Nair", "Sharma", "Iyer", "Patel", "Reddy", "Kumar", "Verma", "Menon",
    "Gupta", "Rao", "Krishnan", "Joshi", "Desai", "Bhat", "Subramanian", "Pillai",
    "Mehta", "Agarwal", "Choudhary", "Kulkarni",
]

DEPT_SKILLS: dict[str, list[str]] = {
    "CSE": ["Python", "Java", "SQL", "React", "FastAPI", "Docker", "Data Structures", "Machine Learning"],
    "IT": ["Python", "JavaScript", "TypeScript", "SQL", "Node.js", "React", "Cloud Computing", "REST APIs"],
    "ECE": ["C", "C++", "Embedded Systems", "Verilog", "MATLAB", "Python", "VLSI", "IoT"],
    "EEE": ["MATLAB", "Simulink", "Power Systems", "PLC", "C", "Python", "Control Systems"],
    "MECH": ["AutoCAD", "SolidWorks", "ANSYS", "CATIA", "Python", "Thermodynamics", "MATLAB"],
    "CIVIL": ["AutoCAD", "STAAD.Pro", "Revit", "ETABS", "Surveying", "GIS", "Excel"],
}


def build_synthetic_students(count: int = 100) -> list[StudentCreate]:
    """Deterministically generate `count` synthetic students with edge cases."""
    rng = random.Random(42)
    students: list[StudentCreate] = []

    # Explicit edge-case profiles for the first 20 records
    threshold_cgpas = [Decimal("6.50"), Decimal("7.00"), Decimal("7.50"), Decimal("8.00")]

    for idx in range(1, count + 1):
        dept = DEPARTMENTS[(idx - 1) % len(DEPARTMENTS)]
        grad_year = BATCH_YEARS[(idx - 1) % len(BATCH_YEARS)]
        reg_no = f"PO{grad_year % 100}{dept[:2]}{idx:03d}"
        first = FIRST_NAMES[(idx * 7) % len(FIRST_NAMES)]
        last = LAST_NAMES[(idx * 11) % len(LAST_NAMES)]
        full_name = f"{first} {last}"
        email = f"{reg_no.lower()}@synthetic.placementops.edu"

        # Default normal distribution
        cgpa = Decimal(str(round(rng.uniform(6.60, 9.65), 2)))
        active_backlogs = 0
        placement_status = "unplaced"
        class_10: Decimal | None = Decimal(str(round(rng.uniform(72.0, 97.5), 2)))
        class_12: Decimal | None = Decimal(str(round(rng.uniform(70.0, 96.5), 2)))
        notif_prefs: dict | None = {"email": True, "digest": idx % 2 == 0}

        # Edge case 1: Students with active backlogs (10 students)
        if 1 <= idx <= 10:
            active_backlogs = (idx % 3) + 1
            cgpa = Decimal(str(round(rng.uniform(5.80, 7.60), 2)))

        # Edge case 2: Students below minimum CGPA thresholds (10 students)
        elif 11 <= idx <= 20:
            cgpa = Decimal(str(round(rng.uniform(5.15, 6.40), 2)))
            active_backlogs = 1 if idx % 2 == 0 else 0

        # Edge case 3: Students exactly at common eligibility thresholds (8 students)
        elif 21 <= idx <= 28:
            cgpa = threshold_cgpas[(idx - 21) % len(threshold_cgpas)]
            active_backlogs = 0

        # Edge case 4: Already placed / opted_out students (18 students)
        elif 29 <= idx <= 46:
            placement_status = "opted_out" if idx % 6 == 0 else "placed"
            cgpa = Decimal(str(round(rng.uniform(7.20, 9.80), 2)))

        # Edge case 5: Missing optional data (10 students)
        if idx % 10 == 0:
            class_10 = None
        if idx % 15 == 0:
            class_12 = None
        if idx % 20 == 0:
            notif_prefs = None

        skill_pool = DEPT_SKILLS[dept]
        chosen_skills = rng.sample(skill_pool, k=min(4, len(skill_pool)))

        students.append(
            StudentCreate(
                registration_number=reg_no,
                full_name=full_name,
                email=email,
                department=dept,
                graduation_year=grad_year,
                cgpa=cgpa,
                class_10_percentage=class_10,
                class_12_percentage=class_12,
                active_backlogs=active_backlogs,
                placement_status=placement_status,
                skills=chosen_skills,
                notification_preferences=notif_prefs,
            )
        )

    return students


def seed_database(db: Session) -> dict[str, int]:
    """Idempotently seed synthetic users, sample company, and 100 synthetic students."""
    repo = StudentRepository(db)
    created_students = 0
    updated_students = 0

    for student_data in build_synthetic_students(100):
        _, created = repo.upsert_student(student_data)
        if created:
            created_students += 1
        else:
            updated_students += 1

    # Seed default synthetic RBAC users if absent
    default_users = [
        ("officer@synthetic.placementops.edu", "Synthetic Placement Officer", UserRole.PLACEMENT_OFFICER.value),
        ("coordinator@synthetic.placementops.edu", "Synthetic Coordinator", UserRole.COORDINATOR.value),
    ]
    for email, name, role in default_users:
        existing_user = db.scalar(select(User).where(User.email == email))
        if existing_user is None:
            db.add(
                User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password("SyntheticDemoPass123!"),
                    role=role,
                    is_active=True,
                )
            )

    # Seed sample synthetic company if absent
    existing_company = db.scalar(
        select(Company).where(Company.name == "Acme Cloud Systems (Synthetic)")
    )
    if existing_company is None:
        db.add(
            Company(
                name="Acme Cloud Systems (Synthetic)",
                industry="Cloud & Enterprise Software",
                hr_contact_name="Campus Recruiting Team",
                hr_contact_email="recruiting@synthetic.placementops.edu",
                notes="Synthetic demo company record.",
            )
        )

    db.commit()
    return {
        "created_students": created_students,
        "updated_students": updated_students,
        "total_seeded": created_students + updated_students,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    session = SessionLocal()
    try:
        summary = seed_database(session)
        logger.info("Seed completed: %s", summary)
    finally:
        session.close()
