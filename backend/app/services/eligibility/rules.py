"""Pure, deterministic Python eligibility rules with department alias normalization."""

from dataclasses import dataclass
from decimal import Decimal

from app.models.recruitment import RecruitmentDrive
from app.models.student import Student
from app.schemas.eligibility import RuleOutcome

DEPARTMENT_ALIASES: dict[str, str] = {
    "CS": "CSE",
    "CSE": "CSE",
    "COMPUTER SCIENCE": "CSE",
    "COMPUTER SCIENCE AND ENGINEERING": "CSE",
    "COMP SCI": "CSE",
    "IT": "IT",
    "INFORMATION TECHNOLOGY": "IT",
    "ECE": "ECE",
    "ELECTRONICS AND COMMUNICATION": "ECE",
    "ELECTRONICS AND COMMUNICATION ENGINEERING": "ECE",
    "EEE": "EEE",
    "ELECTRICAL AND ELECTRONICS": "EEE",
    "ELECTRICAL AND ELECTRONICS ENGINEERING": "EEE",
    "MECH": "MECH",
    "ME": "MECH",
    "MECHANICAL": "MECH",
    "MECHANICAL ENGINEERING": "MECH",
    "CIVIL": "CIVIL",
    "CE": "CIVIL",
    "CIVIL ENGINEERING": "CIVIL",
}


def normalize_department(raw_dept: str) -> str:
    """Normalize department names and common aliases to canonical codes."""
    cleaned = " ".join(raw_dept.strip().upper().split())
    return DEPARTMENT_ALIASES.get(cleaned, cleaned)


@dataclass(frozen=True)
class StudentEvaluationResult:
    """Deterministic evaluation outcome for a single student."""

    decision: str  # ELIGIBLE | NOT_ELIGIBLE | NEEDS_REVIEW
    is_eligible: bool
    reasons: list[str]
    rule_outcomes: list[RuleOutcome]


def evaluate_student_against_drive(
    student: Student,
    drive: RecruitmentDrive,
) -> StudentEvaluationResult:
    """Evaluate a student deterministically against all 8 recruitment rules.

    Never uses sensitive attributes (gender, religion, caste, etc.).
    Never converts optional skills into mandatory rules.
    Never classifies missing critical info as ELIGIBLE.
    """
    outcomes: list[RuleOutcome] = []

    # 1. Placement restriction
    if student.placement_status == "opted_out":
        outcomes.append(
            RuleOutcome(
                rule_name="placement_status",
                status="FAIL",
                expected="unplaced" if not drive.allow_already_placed else "not opted_out",
                actual=student.placement_status,
                reason="Student has opted out of campus placements.",
            )
        )
    elif student.placement_status == "placed" and not drive.allow_already_placed:
        outcomes.append(
            RuleOutcome(
                rule_name="placement_status",
                status="FAIL",
                expected="unplaced",
                actual=student.placement_status,
                reason="Student is already placed and drive restricts placed candidates.",
            )
        )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="placement_status",
                status="PASS",
                expected="unplaced" if not drive.allow_already_placed else "eligible status",
                actual=student.placement_status,
                reason="Placement status satisfies drive restriction.",
            )
        )

    # 2. Eligible department (with alias normalization)
    raw_depts = drive.allowed_departments or []
    allowed_depts = {normalize_department(d) for d in raw_depts if str(d).strip()}
    student_dept = normalize_department(student.department)
    if not allowed_depts:
        outcomes.append(
            RuleOutcome(
                rule_name="department",
                status="NEEDS_REVIEW",
                expected="Explicit department list",
                actual=student_dept,
                reason="Drive has no explicit eligible departments configured.",
            )
        )
    elif student_dept in allowed_depts:
        outcomes.append(
            RuleOutcome(
                rule_name="department",
                status="PASS",
                expected=", ".join(sorted(allowed_depts)),
                actual=student_dept,
                reason="Department is eligible.",
            )
        )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="department",
                status="FAIL",
                expected=", ".join(sorted(allowed_depts)),
                actual=student_dept,
                reason=f"Department {student_dept} not in eligible departments.",
            )
        )

    # 3. Graduation batch
    allowed_years = set(drive.eligible_graduation_years or [])
    if not allowed_years:
        outcomes.append(
            RuleOutcome(
                rule_name="graduation_batch",
                status="NEEDS_REVIEW",
                expected="Explicit graduation batch",
                actual=str(student.graduation_year),
                reason="Drive has no explicit graduation batch configured.",
            )
        )
    elif student.graduation_year in allowed_years:
        outcomes.append(
            RuleOutcome(
                rule_name="graduation_batch",
                status="PASS",
                expected=", ".join(str(y) for y in sorted(allowed_years)),
                actual=str(student.graduation_year),
                reason="Graduation batch is eligible.",
            )
        )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="graduation_batch",
                status="FAIL",
                expected=", ".join(str(y) for y in sorted(allowed_years)),
                actual=str(student.graduation_year),
                reason=f"Graduation batch {student.graduation_year} not eligible.",
            )
        )

    # 4. Minimum CGPA
    req_cgpa = Decimal(str(drive.min_cgpa))
    stu_cgpa = Decimal(str(student.cgpa))
    if stu_cgpa >= req_cgpa:
        outcomes.append(
            RuleOutcome(
                rule_name="min_cgpa",
                status="PASS",
                expected=f">= {req_cgpa:.2f}",
                actual=f"{stu_cgpa:.2f}",
                reason="CGPA meets minimum requirement.",
            )
        )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="min_cgpa",
                status="FAIL",
                expected=f">= {req_cgpa:.2f}",
                actual=f"{stu_cgpa:.2f}",
                reason=f"CGPA below minimum requirement ({stu_cgpa:.2f} < {req_cgpa:.2f}).",
            )
        )

    # 5. Class 10 percentage
    if drive.min_class_10_percentage is not None:
        req_10 = Decimal(str(drive.min_class_10_percentage))
        if student.class_10_percentage is None:
            outcomes.append(
                RuleOutcome(
                    rule_name="class_10_percentage",
                    status="NEEDS_REVIEW",
                    expected=f">= {req_10:.2f}%",
                    actual="Missing",
                    reason="Class 10 percentage is missing; manual verification required.",
                )
            )
        elif Decimal(str(student.class_10_percentage)) >= req_10:
            outcomes.append(
                RuleOutcome(
                    rule_name="class_10_percentage",
                    status="PASS",
                    expected=f">= {req_10:.2f}%",
                    actual=f"{Decimal(str(student.class_10_percentage)):.2f}%",
                    reason="Class 10 percentage meets minimum requirement.",
                )
            )
        else:
            outcomes.append(
                RuleOutcome(
                    rule_name="class_10_percentage",
                    status="FAIL",
                    expected=f">= {req_10:.2f}%",
                    actual=f"{Decimal(str(student.class_10_percentage)):.2f}%",
                    reason="Class 10 percentage below minimum requirement.",
                )
            )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="class_10_percentage",
                status="SKIPPED",
                expected="Not required",
                actual=str(student.class_10_percentage or "N/A"),
                reason="No Class 10 percentage cutoff specified by drive.",
            )
        )

    # 6. Class 12 percentage
    if drive.min_class_12_percentage is not None:
        req_12 = Decimal(str(drive.min_class_12_percentage))
        if student.class_12_percentage is None:
            outcomes.append(
                RuleOutcome(
                    rule_name="class_12_percentage",
                    status="NEEDS_REVIEW",
                    expected=f">= {req_12:.2f}%",
                    actual="Missing",
                    reason="Class 12 percentage is missing; manual verification required.",
                )
            )
        elif Decimal(str(student.class_12_percentage)) >= req_12:
            outcomes.append(
                RuleOutcome(
                    rule_name="class_12_percentage",
                    status="PASS",
                    expected=f">= {req_12:.2f}%",
                    actual=f"{Decimal(str(student.class_12_percentage)):.2f}%",
                    reason="Class 12 percentage meets minimum requirement.",
                )
            )
        else:
            outcomes.append(
                RuleOutcome(
                    rule_name="class_12_percentage",
                    status="FAIL",
                    expected=f">= {req_12:.2f}%",
                    actual=f"{Decimal(str(student.class_12_percentage)):.2f}%",
                    reason="Class 12 percentage below minimum requirement.",
                )
            )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="class_12_percentage",
                status="SKIPPED",
                expected="Not required",
                actual=str(student.class_12_percentage or "N/A"),
                reason="No Class 12 percentage cutoff specified by drive.",
            )
        )

    # 7. Active backlogs
    if student.active_backlogs <= drive.max_backlogs:
        outcomes.append(
            RuleOutcome(
                rule_name="active_backlogs",
                status="PASS",
                expected=f"<= {drive.max_backlogs}",
                actual=str(student.active_backlogs),
                reason="Active backlogs within allowed limit.",
            )
        )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="active_backlogs",
                status="FAIL",
                expected=f"<= {drive.max_backlogs}",
                actual=str(student.active_backlogs),
                reason=f"Active backlogs ({student.active_backlogs}) exceed limit ({drive.max_backlogs}).",
            )
        )

    # 8. Explicit required skills (never optional skills)
    req_skills = [s.strip() for s in (drive.required_skills or []) if s.strip()]
    if req_skills:
        student_skills = {sk.skill_name.strip().lower() for sk in student.skills}
        missing_skills = [s for s in req_skills if s.lower() not in student_skills]
        if not missing_skills:
            outcomes.append(
                RuleOutcome(
                    rule_name="required_skills",
                    status="PASS",
                    expected=", ".join(req_skills),
                    actual=", ".join(sorted(sk.skill_name for sk in student.skills)),
                    reason="All explicit required skills verified.",
                )
            )
        else:
            outcomes.append(
                RuleOutcome(
                    rule_name="required_skills",
                    status="FAIL",
                    expected=", ".join(req_skills),
                    actual=", ".join(sorted(sk.skill_name for sk in student.skills)) or "None",
                    reason=f"Missing required skills: {', '.join(missing_skills)}.",
                )
            )
    else:
        outcomes.append(
            RuleOutcome(
                rule_name="required_skills",
                status="SKIPPED",
                expected="Not required",
                actual="N/A",
                reason="No mandatory skills specified by drive.",
            )
        )

    # Final deterministic decision
    fail_reasons = [o.reason for o in outcomes if o.status == "FAIL"]
    review_reasons = [o.reason for o in outcomes if o.status == "NEEDS_REVIEW"]

    if fail_reasons:
        return StudentEvaluationResult(
            decision="NOT_ELIGIBLE",
            is_eligible=False,
            reasons=fail_reasons,
            rule_outcomes=outcomes,
        )
    if review_reasons:
        return StudentEvaluationResult(
            decision="NEEDS_REVIEW",
            is_eligible=False,
            reasons=review_reasons,
            rule_outcomes=outcomes,
        )
    return StudentEvaluationResult(
        decision="ELIGIBLE",
        is_eligible=True,
        reasons=["All deterministic eligibility criteria satisfied."],
        rule_outcomes=outcomes,
    )
