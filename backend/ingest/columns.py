"""Single source of truth for school CSV headers and short column names."""

SCHOOL_COLUMN_MAP = {
    "Reporting Month": "reporting_month",
    "Timestamp": "timestamp",
    "What is the name of your school?": "school_name",
    "What is your school's synthetic school code?": "school_code",
    "What is the name of your district?": "district",
    "Block Details": "block",
    "Was the PBL project conducted in your school this month?": "pbl_conducted",
    "Was evidence submitted for the completed PBL project?": "evidence_submitted",
    "In which class/classes did you conduct the PBL project?": "classes",
    "Which subject do you teach?": "subjects",
    "Total number of students enrolled in Class 6, including all sections": "enroll_c6",
    "Average student attendance during the Class 6 PBL Science session. If you did not teach Science in Class 6, enter 0.": "att_c6_sci",
    "Average student attendance during the Class 6 PBL Math session. If you did not teach Math in Class 6, enter 0.": "att_c6_math",
    "Total number of students enrolled in Class 7, including all sections": "enroll_c7",
    "Average student attendance during the Class 7 PBL Science session. If you did not teach Science in Class 7, enter 0.": "att_c7_sci",
    "Average student attendance during the Class 7 PBL Math session. If you did not teach Math in Class 7, enter 0.": "att_c7_math",
    "Total number of students enrolled in Class 8, including all sections": "enroll_c8",
    "Average student attendance during the Class 8 PBL Science session. If you did not teach Science in Class 8, enter 0.": "att_c8_sci",
    "Average student attendance during the Class 8 PBL Math session. If you did not teach Math in Class 8, enter 0.": "att_c8_math",
    "Derived: Total enrollment across Classes 6-8": "derived_enrollment",
    "Derived: Total attendance across PBL Science and Math sessions": "derived_attendance",
    "Derived: Overall PBL attendance rate": "derived_attendance_rate",
    "Derived: Risk status": "derived_risk_status",
}

SCHOOL_SOURCE_COLUMNS = list(SCHOOL_COLUMN_MAP.keys())

SCHOOL_NUMERIC_COLUMNS = [
    "enroll_c6",
    "att_c6_sci",
    "att_c6_math",
    "enroll_c7",
    "att_c7_sci",
    "att_c7_math",
    "enroll_c8",
    "att_c8_sci",
    "att_c8_math",
    "derived_enrollment",
    "derived_attendance",
    "derived_attendance_rate",
]

SCHOOL_TEXT_COLUMNS = [
    "reporting_month",
    "timestamp",
    "school_name",
    "school_code",
    "district",
    "block",
    "pbl_conducted",
    "evidence_submitted",
    "classes",
    "subjects",
    "derived_risk_status",
]

FINANCE_COLUMNS = [
    "grant_id",
    "donor",
    "grant_name",
    "period_start",
    "period_end",
    "covered_districts",
    "reporting_month",
    "budget_line",
    "approved_budget_units",
    "monthly_utilized_units",
    "cumulative_utilized_units",
    "cumulative_utilization_rate",
    "finance_note",
]

PERFORMANCE_COLUMNS = [
    "grant_id",
    "donor",
    "grant_name",
    "reporting_month",
    "period_end_date",
    "report_due_date",
    "report_status",
    "covered_districts",
    "sampled_school_records",
    "schools_completed_pbl",
    "pbl_completion_rate",
    "schools_with_evidence",
    "evidence_submission_rate",
    "total_enrollment",
    "total_attendance",
    "attendance_rate",
    "risk_status",
    "milestone_summary",
    "draft_report_text",
]

EVIDENCE_COLUMNS = [
    "record_id",
    "record_type",
    "grant_id",
    "donor",
    "reporting_month",
    "district",
    "title",
    "summary_or_caption",
    "file_name",
    "relative_path",
    "usage_note",
]

MONTH_FILES = {
    "2025-07": "PBL_School_Response_Data_July_2025.csv",
    "2025-08": "PBL_School_Response_Data_August_2025.csv",
    "2025-09": "PBL_School_Response_Data_September_2025.csv",
}

GRADES = ("6", "7", "8")
SUBJECTS = ("Math", "Science")
ALL = "All"
