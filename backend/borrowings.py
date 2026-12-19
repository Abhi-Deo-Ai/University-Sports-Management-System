
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from math import ceil

from flask import Blueprint, request, jsonify, g, current_app
from mysql.connector import Error

from db import get_db_connection
from permissions import require_roles


borrowing_bp = Blueprint("borrowings", __name__, url_prefix="/api")

MAX_BORROWINGS = 2
BORROWING_DAYS = 7
FINE_PER_DAY = 10

ADMIN_ROLES = ("sports_admin", "system_admin")


# ==========================================
# DATABASE TRANSACTION HELPER
# ==========================================

def database_operation(write=False):
    def decorator(function):
        @wraps(function)
        def wrapper(*args, **kwargs):
            connection = None
            cursor = None

            try:
                connection = get_db_connection()
                connection.start_transaction()
                cursor = connection.cursor(dictionary=True)

                if write:
                    # Serialize core borrowing/payment operations.
                    cursor.execute("""
                        SELECT role_id FROM roles
                        WHERE role_name = 'student'
                        FOR UPDATE
                    """)
                    cursor.fetchone()

                response, status = function(
                    cursor, *args, **kwargs
                )

                if write and status < 400:
                    connection.commit()
                else:
                    connection.rollback()

                return jsonify(response), status

            except Error:
                if connection is not None:
                    connection.rollback()

                current_app.logger.exception(
                    "Core database operation failed"
                )

                return jsonify({
                    "message": "Database operation failed"
                }), 500

            finally:
                if cursor is not None:
                    cursor.close()

                if connection is not None:
                    connection.close()

        return wrapper
    return decorator


# ==========================================
# SHARED BUSINESS LOGIC
# ==========================================

def active_count(cursor, user_id):
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM borrowings
        WHERE user_id = %s AND status = 'issued'
    """, (user_id,))

    return cursor.fetchone()["total"]


def lock_equipment(cursor, equipment_id):
    cursor.execute("""
        SELECT * FROM equipment
        WHERE equipment_id = %s
        FOR UPDATE
    """, (equipment_id,))

    return cursor.fetchone()


def issue_equipment(cursor, user_id, equipment_id):
    borrowed_at = datetime.now()
    due_at = borrowed_at + timedelta(days=BORROWING_DAYS)

    cursor.execute("""
        UPDATE equipment
        SET available_quantity = available_quantity - 1
        WHERE equipment_id = %s
          AND available_quantity > 0
    """, (equipment_id,))

    if cursor.rowcount != 1:
        raise Error("Stock allocation failed")

    cursor.execute("""
        INSERT INTO borrowings
        (user_id, equipment_id, borrowed_at, due_at, status)
        VALUES (%s, %s, %s, %s, 'issued')
    """, (
        user_id, equipment_id, borrowed_at, due_at
    ))

    return cursor.lastrowid


def allocate_waiting_list(cursor, equipment_id):
    allocated = []

    while True:
        equipment = lock_equipment(cursor, equipment_id)

        if not equipment or equipment["available_quantity"] <= 0:
            break

        cursor.execute("""
            SELECT w.waiting_id, w.user_id
            FROM waiting_list w
            JOIN users u ON w.user_id = u.user_id
            JOIN roles r ON u.role_id = r.role_id
            WHERE w.equipment_id = %s
              AND w.status = 'waiting'
              AND r.role_name = 'student'
            ORDER BY w.requested_at, w.waiting_id
        """, (equipment_id,))

        waiting_students = cursor.fetchall()
        selected = None

        for student in waiting_students:
            if active_count(cursor, student["user_id"]) < MAX_BORROWINGS:
                selected = student
                break

        if selected is None:
            break

        borrowing_id = issue_equipment(
            cursor,
            selected["user_id"],
            equipment_id
        )

        cursor.execute("""
            UPDATE waiting_list
            SET status = 'fulfilled'
            WHERE waiting_id = %s
        """, (selected["waiting_id"],))

        allocated.append({
            "user_id": selected["user_id"],
            "borrowing_id": borrowing_id
        })

    return allocated


# ==========================================
# 1. REQUEST EQUIPMENT
# ==========================================

@borrowing_bp.route("/borrowings", methods=["POST"])
@require_roles("student")
@database_operation(write=True)
def borrow_equipment(cursor):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"message": "Valid JSON required"}, 400

    equipment_id = data.get("equipment_id")
    user_id = g.current_user["user_id"]

    if type(equipment_id) is not int or equipment_id <= 0:
        return {"message": "Invalid equipment ID"}, 400

    equipment = lock_equipment(cursor, equipment_id)

    if not equipment:
        return {"message": "Equipment not found"}, 404

    if active_count(cursor, user_id) >= MAX_BORROWINGS:
        return {
            "message": "Maximum two active borrowings allowed"
        }, 409

    cursor.execute("""
        SELECT waiting_id FROM waiting_list
        WHERE user_id = %s
          AND equipment_id = %s
          AND status = 'waiting'
    """, (user_id, equipment_id))

    existing = cursor.fetchone()

    if not existing:
        cursor.execute("""
            INSERT INTO waiting_list
            (user_id, equipment_id, status)
            VALUES (%s, %s, 'waiting')
        """, (user_id, equipment_id))

        waiting_id = cursor.lastrowid
    else:
        waiting_id = existing["waiting_id"]

    allocations = allocate_waiting_list(cursor, equipment_id)

    for allocation in allocations:
        if allocation["user_id"] == user_id:
            return {
                "status": "success",
                "message": "Equipment issued successfully",
                "borrowing_id": allocation["borrowing_id"]
            }, 201

    return {
        "status": "waiting",
        "message": "Request is in the waiting list",
        "waiting_id": waiting_id
    }, 202


# ==========================================
# 2. BORROWING HISTORY
# ==========================================

BORROWING_QUERY = """
    SELECT b.borrowing_id,
           b.user_id,
           u.full_name,
           b.equipment_id,
           e.equipment_name,
           b.borrowed_at,
           b.due_at,
           b.returned_at,
           b.status
    FROM borrowings b
    JOIN users u ON b.user_id = u.user_id
    JOIN equipment e ON b.equipment_id = e.equipment_id
"""


@borrowing_bp.route("/borrowings/my", methods=["GET"])
@require_roles("student")
@database_operation()
def my_borrowings(cursor):

    cursor.execute(
        BORROWING_QUERY + """
        WHERE b.user_id = %s
        ORDER BY b.borrowing_id DESC
        """,
        (g.current_user["user_id"],)
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


@borrowing_bp.route("/borrowings", methods=["GET"])
@require_roles(*ADMIN_ROLES)
@database_operation()
def all_borrowings(cursor):

    cursor.execute(
        BORROWING_QUERY + " ORDER BY b.borrowing_id DESC"
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


# ==========================================
# 3. RETURN EQUIPMENT
# ==========================================

@borrowing_bp.route(
    "/borrowings/<int:borrowing_id>/return",
    methods=["POST"]
)
@require_roles(*ADMIN_ROLES)
@database_operation(write=True)
def return_equipment(cursor, borrowing_id):

    cursor.execute("""
        SELECT equipment_id FROM borrowings
        WHERE borrowing_id = %s
    """, (borrowing_id,))

    record = cursor.fetchone()

    if not record:
        return {"message": "Borrowing not found"}, 404

    equipment_id = record["equipment_id"]
    equipment = lock_equipment(cursor, equipment_id)

    cursor.execute("""
        SELECT * FROM borrowings
        WHERE borrowing_id = %s
        FOR UPDATE
    """, (borrowing_id,))

    borrowing = cursor.fetchone()

    if borrowing["status"] == "returned":
        return {"message": "Equipment already returned"}, 409

    if equipment["available_quantity"] >= equipment["total_quantity"]:
        return {"message": "Inventory inconsistency detected"}, 409

    returned_at = datetime.now()

    overdue_seconds = (
        returned_at - borrowing["due_at"]
    ).total_seconds()

    overdue_days = max(
        0, ceil(overdue_seconds / 86400)
    )

    fine_amount = overdue_days * FINE_PER_DAY

    cursor.execute("""
        UPDATE borrowings
        SET status = 'returned', returned_at = %s
        WHERE borrowing_id = %s
    """, (returned_at, borrowing_id))

    cursor.execute("""
        UPDATE equipment
        SET available_quantity = available_quantity + 1
        WHERE equipment_id = %s
    """, (equipment_id,))

    if fine_amount > 0:
        cursor.execute("""
            INSERT INTO fines
            (borrowing_id, overdue_days, fine_amount)
            VALUES (%s, %s, %s)
        """, (
            borrowing_id,
            overdue_days,
            fine_amount
        ))

    allocations = allocate_waiting_list(
        cursor, equipment_id
    )

    return {
        "status": "success",
        "message": "Equipment returned successfully",
        "overdue_days": overdue_days,
        "fine_amount": fine_amount,
        "waiting_list_allocations": allocations
    }, 200


# ==========================================
# 4. WAITING LIST
# ==========================================

WAITING_QUERY = """
    SELECT w.waiting_id,
           w.user_id,
           u.full_name,
           w.equipment_id,
           e.equipment_name,
           w.requested_at,
           w.status
    FROM waiting_list w
    JOIN users u ON w.user_id = u.user_id
    JOIN equipment e ON w.equipment_id = e.equipment_id
"""


@borrowing_bp.route("/waiting-list/my", methods=["GET"])
@require_roles("student")
@database_operation()
def my_waiting_list(cursor):

    cursor.execute(
        WAITING_QUERY + """
        WHERE w.user_id = %s
        ORDER BY w.requested_at, w.waiting_id
        """,
        (g.current_user["user_id"],)
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


@borrowing_bp.route("/waiting-list", methods=["GET"])
@require_roles(*ADMIN_ROLES)
@database_operation()
def all_waiting_list(cursor):

    cursor.execute(
        WAITING_QUERY +
        " ORDER BY w.requested_at, w.waiting_id"
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


@borrowing_bp.route(
    "/waiting-list/<int:waiting_id>/cancel",
    methods=["POST"]
)
@require_roles("student")
@database_operation(write=True)
def cancel_waiting_request(cursor, waiting_id):

    cursor.execute("""
        UPDATE waiting_list
        SET status = 'cancelled'
        WHERE waiting_id = %s
          AND user_id = %s
          AND status = 'waiting'
    """, (
        waiting_id,
        g.current_user["user_id"]
    ))

    if cursor.rowcount == 0:
        return {
            "message": "Active waiting request not found"
        }, 404

    return {
        "status": "success",
        "message": "Waiting request cancelled"
    }, 200


# ==========================================
# 5. FINE MANAGEMENT
# ==========================================

FINE_QUERY = """
    SELECT f.fine_id,
           f.borrowing_id,
           b.user_id,
           u.full_name,
           e.equipment_name,
           f.overdue_days,
           f.fine_amount,
           COALESCE(p.paid_amount, 0) AS paid_amount,
           f.fine_amount -
               COALESCE(p.paid_amount, 0) AS balance
    FROM fines f
    JOIN borrowings b ON f.borrowing_id = b.borrowing_id
    JOIN users u ON b.user_id = u.user_id
    JOIN equipment e ON b.equipment_id = e.equipment_id
    LEFT JOIN (
        SELECT fine_id, SUM(amount) AS paid_amount
        FROM payments
        GROUP BY fine_id
    ) p ON f.fine_id = p.fine_id
"""


@borrowing_bp.route("/fines/my", methods=["GET"])
@require_roles("student")
@database_operation()
def my_fines(cursor):

    cursor.execute(
        FINE_QUERY + " WHERE b.user_id = %s",
        (g.current_user["user_id"],)
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


@borrowing_bp.route("/fines", methods=["GET"])
@require_roles(*ADMIN_ROLES)
@database_operation()
def all_fines(cursor):

    cursor.execute(
        FINE_QUERY + " ORDER BY f.fine_id DESC"
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


# ==========================================
# 6. RECORD FINE PAYMENT
# ==========================================

@borrowing_bp.route(
    "/fines/<int:fine_id>/payments",
    methods=["POST"]
)
@require_roles(*ADMIN_ROLES)
@database_operation(write=True)
def record_payment(cursor, fine_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"message": "Valid JSON required"}, 400

    payment_method = data.get("payment_method")

    if payment_method not in ("cash", "upi", "card"):
        return {"message": "Invalid payment method"}, 400

    try:
        amount = Decimal(str(data.get("amount")))

        if not amount.is_finite():
            raise ValueError

        if amount <= 0 or amount > Decimal("99999999.99"):
            raise ValueError

        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError

    except (InvalidOperation, ValueError, TypeError):
        return {"message": "Invalid payment amount"}, 400

    cursor.execute("""
        SELECT fine_amount FROM fines
        WHERE fine_id = %s
        FOR UPDATE
    """, (fine_id,))

    fine = cursor.fetchone()

    if not fine:
        return {"message": "Fine not found"}, 404

    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0) AS paid
        FROM payments
        WHERE fine_id = %s
    """, (fine_id,))

    paid = cursor.fetchone()["paid"]
    balance = fine["fine_amount"] - paid

    if amount > balance:
        return {
            "message": "Payment exceeds outstanding balance",
            "balance": str(balance)
        }, 409

    cursor.execute("""
        INSERT INTO payments
        (fine_id, recorded_by, amount, payment_method)
        VALUES (%s, %s, %s, %s)
    """, (
        fine_id,
        g.current_user["user_id"],
        amount,
        payment_method
    ))

    return {
        "status": "success",
        "message": "Payment recorded successfully",
        "payment_id": cursor.lastrowid,
        "amount_paid": str(amount),
        "remaining_balance": str(balance - amount)
    }, 201
