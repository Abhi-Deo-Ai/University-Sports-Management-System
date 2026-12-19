
from flask import Blueprint, g

from permissions import require_roles
from borrowings import database_operation


dashboard_bp = Blueprint(
    "dashboard",
    __name__,
    url_prefix="/api/dashboard"
)

ALL_ROLES = ("student", "sports_admin", "system_admin")


def scalar(cursor, query, params=()):

    cursor.execute(query, params)

    return cursor.fetchone()["value"]


@dashboard_bp.route("", methods=["GET"])
@require_roles(*ALL_ROLES)
@database_operation()
def dashboard(cursor):

    user = g.current_user
    user_id = user["user_id"]
    role = user["role"]

    stats = {}

    # STUDENT DASHBOARD
    if role == "student":

        stats["active_borrowings"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM borrowings
            WHERE user_id = %s AND status = 'issued'
        """, (user_id,))

        stats["overdue_borrowings"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM borrowings
            WHERE user_id = %s
            AND status = 'issued'
            AND due_at < NOW()
        """, (user_id,))

        stats["waiting_requests"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM waiting_list
            WHERE user_id = %s AND status = 'waiting'
        """, (user_id,))

        stats["outstanding_fines"] = scalar(cursor, """
            SELECT COALESCE(
                SUM(f.fine_amount - COALESCE(p.paid, 0)), 0
            ) AS value
            FROM fines f
            JOIN borrowings b ON f.borrowing_id = b.borrowing_id
            LEFT JOIN (
                SELECT fine_id, SUM(amount) AS paid
                FROM payments
                GROUP BY fine_id
            ) p ON f.fine_id = p.fine_id
            WHERE b.user_id = %s
        """, (user_id,))

        stats["registered_events"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM event_registrations er
            JOIN events e ON er.event_id = e.event_id
            WHERE er.user_id = %s
            AND er.status = 'registered'
            AND e.status = 'upcoming'
            AND e.event_date > NOW()
        """, (user_id,))

    # ADMIN DASHBOARD
    else:

        cursor.execute("""
            SELECT
                COUNT(*) AS equipment_types,
                COALESCE(SUM(total_quantity), 0) AS total_stock,
                COALESCE(SUM(available_quantity), 0) AS available_stock,
                COALESCE(
                    SUM(total_quantity - available_quantity), 0
                ) AS issued_stock
            FROM equipment
        """)

        stats.update(cursor.fetchone())

        stats["active_borrowings"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM borrowings WHERE status = 'issued'
        """)

        stats["overdue_borrowings"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM borrowings
            WHERE status = 'issued' AND due_at < NOW()
        """)

        stats["waiting_requests"] = scalar(cursor, """
            SELECT COUNT(*) AS value
            FROM waiting_list WHERE status = 'waiting'
        """)

        stats["outstanding_fines"] = scalar(cursor, """
            SELECT COALESCE(
                SUM(f.fine_amount - COALESCE(p.paid, 0)), 0
            ) AS value
            FROM fines f
            LEFT JOIN (
                SELECT fine_id, SUM(amount) AS paid
                FROM payments
                GROUP BY fine_id
            ) p ON f.fine_id = p.fine_id
        """)

        stats["total_payments"] = scalar(cursor, """
            SELECT COALESCE(SUM(amount), 0) AS value
            FROM payments
        """)

        if role == "system_admin":

            stats["total_users"] = scalar(cursor, """
                SELECT COUNT(*) AS value FROM users
            """)

            stats["total_students"] = scalar(cursor, """
                SELECT COUNT(*) AS value
                FROM users u
                JOIN roles r ON u.role_id = r.role_id
                WHERE r.role_name = 'student'
            """)

            stats["total_admins"] = scalar(cursor, """
                SELECT COUNT(*) AS value
                FROM users u
                JOIN roles r ON u.role_id = r.role_id
                WHERE r.role_name IN ('sports_admin', 'system_admin')
            """)

            stats["total_departments"] = scalar(cursor, """
                SELECT COUNT(*) AS value FROM departments
            """)

    # COMMON STATISTICS
    stats["upcoming_events"] = scalar(cursor, """
        SELECT COUNT(*) AS value
        FROM events
        WHERE status = 'upcoming'
        AND event_date > NOW()
    """)

    cursor.execute("""
        SELECT notice_id, title, content, created_at
        FROM notices
        ORDER BY created_at DESC, notice_id DESC
        LIMIT 5
    """)

    recent_notices = cursor.fetchall()

    return {
        "status": "success",
        "user": user,
        "stats": stats,
        "recent_notices": recent_notices
    }, 200
