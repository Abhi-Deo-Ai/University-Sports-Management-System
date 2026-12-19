
from flask import Blueprint, request, g

from permissions import require_roles
from borrowings import database_operation


notices_bp = Blueprint("notices", __name__, url_prefix="/api/notices")

ADMINS = ("sports_admin", "system_admin")
ALL_ROLES = ("student", *ADMINS)


NOTICE_QUERY = """
    SELECT n.*, u.full_name AS author
    FROM notices n
    JOIN users u ON n.created_by = u.user_id
"""


def validate_notice(data):

    title = data.get("title")
    content = data.get("content")

    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        raise ValueError("Invalid notice title")

    if not isinstance(content, str) or not 1 <= len(content.strip()) <= 10000:
        raise ValueError("Invalid notice content")

    return title.strip(), content.strip()


# GET ALL NOTICES
@notices_bp.route("", methods=["GET"])
@require_roles(*ALL_ROLES)
@database_operation()
def list_notices(cursor):

    cursor.execute(
        NOTICE_QUERY + " ORDER BY n.created_at DESC, n.notice_id DESC"
    )

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


# GET SPECIFIC NOTICE
@notices_bp.route("/<int:notice_id>", methods=["GET"])
@require_roles(*ALL_ROLES)
@database_operation()
def get_notice(cursor, notice_id):

    cursor.execute(
        NOTICE_QUERY + " WHERE n.notice_id = %s",
        (notice_id,)
    )

    notice = cursor.fetchone()

    if not notice:
        return {"message": "Notice not found"}, 404

    return {"status": "success", "data": notice}, 200


# CREATE NOTICE
@notices_bp.route("", methods=["POST"])
@require_roles(*ADMINS)
@database_operation(write=True)
def create_notice(cursor):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"message": "Invalid JSON"}, 400

    try:
        title, content = validate_notice(data)

    except ValueError as error:
        return {"message": str(error)}, 400

    cursor.execute("""
        INSERT INTO notices
        (title, content, created_by)
        VALUES (%s, %s, %s)
    """, (title, content, g.current_user["user_id"]))

    return {
        "status": "success",
        "message": "Notice published successfully",
        "notice_id": cursor.lastrowid
    }, 201


# UPDATE NOTICE
@notices_bp.route("/<int:notice_id>", methods=["PATCH"])
@require_roles(*ADMINS)
@database_operation(write=True)
def update_notice(cursor, notice_id):

    data = request.get_json(silent=True)

    if (
        not isinstance(data, dict)
        or not data
        or set(data) - {"title", "content"}
    ):
        return {"message": "Invalid update fields"}, 400

    cursor.execute("""
        SELECT * FROM notices
        WHERE notice_id = %s
        FOR UPDATE
    """, (notice_id,))

    notice = cursor.fetchone()

    if not notice:
        return {"message": "Notice not found"}, 404

    try:
        title, content = validate_notice({**notice, **data})

    except ValueError as error:
        return {"message": str(error)}, 400

    cursor.execute("""
        UPDATE notices
        SET title = %s, content = %s
        WHERE notice_id = %s
    """, (title, content, notice_id))

    return {
        "status": "success",
        "message": "Notice updated successfully"
    }, 200


# DELETE NOTICE
@notices_bp.route("/<int:notice_id>", methods=["DELETE"])
@require_roles(*ADMINS)
@database_operation(write=True)
def delete_notice(cursor, notice_id):

    cursor.execute("""
        DELETE FROM notices
        WHERE notice_id = %s
    """, (notice_id,))

    if cursor.rowcount == 0:
        return {"message": "Notice not found"}, 404

    return {
        "status": "success",
        "message": "Notice deleted successfully"
    }, 200
