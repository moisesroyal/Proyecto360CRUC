"""Portal administrativo dividido por secciones."""
from __future__ import annotations

from .academic import render_academic
from .dashboard import render_admin_dashboard
from .infrastructure import render_architecture
from .audit import render_audit
from .transactions import render_concurrency
from .infrastructure import render_data
from .enrollments import render_enrollments
from .infrastructure import render_fragmentation
from .grades import render_grades
from .groups import render_groups
from .infrastructure import render_infrastructure
from .load_test import render_load_test
from .payments import render_payments
from .academic import render_periods
from .transactions import render_queries
from .transactions import render_recovery
from .infrastructure import render_replication
from .transactions import render_transactions
from .users import render_users

ADMIN_RENDERERS = {
    "dashboard": render_admin_dashboard,
    "infrastructure": render_infrastructure,
    "replication": render_replication,
    "architecture": render_architecture,
    "data": render_data,
    "fragmentation": render_fragmentation,
    "transactions": render_transactions,
    "concurrency": render_concurrency,
    "queries": render_queries,
    "recovery": render_recovery,
    "users": render_users,
    "academic": render_academic,
    "periods": render_periods,
    "groups": render_groups,
    "enrollments": render_enrollments,
    "load_test": render_load_test,
    "grades": render_grades,
    "payments": render_payments,
    "audit": render_audit,
}

__all__ = ["ADMIN_RENDERERS"]
