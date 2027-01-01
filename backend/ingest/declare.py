from __future__ import annotations

from backend.ingest.columns import ALL, GRADES, SUBJECTS


def declared_grades(classes: str) -> set[str]:
    text = str(classes)
    if text == "Not conducted":
        return set()
    found = {grade for grade in GRADES if grade in text}
    return found


def declared_subjects(subjects: str) -> set[str]:
    text = str(subjects)
    if text == "Not applicable":
        return set()
    found: set[str] = set()
    if "Math" in text:
        found.add("Math")
    if "Science" in text:
        found.add("Science")
    return found


def is_not_conducted(classes: str, subjects: str, pbl_conducted: str) -> bool:
    return (
        str(pbl_conducted) == "No"
        or str(classes) == "Not conducted"
        or str(subjects) == "Not applicable"
    )


def school_in_grade_subject_filter(
    classes: str,
    subjects: str,
    pbl_conducted: str,
    grade: str,
    subject: str,
) -> bool:
    """School counts if it declared the grade/subject. Not-conducted schools stay in totals."""
    if is_not_conducted(classes, subjects, pbl_conducted):
        return True
    grades = declared_grades(classes)
    subs = declared_subjects(subjects)
    grade_ok = grade == ALL or grade in grades
    subject_ok = subject == ALL or subject in subs
    return grade_ok and subject_ok


def attendance_columns_for_filter(grade: str, subject: str, classes: str, subjects: str) -> list[str]:
    grades = declared_grades(classes)
    subs = declared_subjects(subjects)
    selected_grades = list(GRADES) if grade == ALL else [grade]
    selected_subjects = list(SUBJECTS) if subject == ALL else [subject]
    columns: list[str] = []
    for selected_grade in selected_grades:
        if grade != ALL and selected_grade not in grades:
            continue
        if grade == ALL and selected_grade not in grades and classes != "Not conducted":
            # Unfiltered attendance uses every recorded session column, matching the derived totals.
            pass
        for selected_subject in selected_subjects:
            suffix = "math" if selected_subject == "Math" else "sci"
            columns.append(f"att_c{selected_grade}_{suffix}")
    return columns


def enrollment_columns_for_filter(grade: str) -> list[str]:
    if grade == ALL:
        return ["enroll_c6", "enroll_c7", "enroll_c8"]
    return [f"enroll_c{grade}"]
