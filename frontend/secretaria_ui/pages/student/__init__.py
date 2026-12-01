"""Portal del estudiante dividido por secciones."""
from __future__ import annotations

from .courses import render_student_courses
from .dashboard import render_student_dashboard
from .enrollment import render_student_enrollment
from .grades import render_student_grades
from .payments import render_student_payments
from .profile import render_student_profile

STUDENT_RENDERERS = {
    "dashboard": render_student_dashboard,
    "enrollment": render_student_enrollment,
    "courses": render_student_courses,
    "grades": render_student_grades,
    "payments": render_student_payments,
    "profile": render_student_profile,
}

__all__ = ["STUDENT_RENDERERS"]
