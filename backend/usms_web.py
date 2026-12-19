"""Same-origin browser UI and public department lookup for USMS."""
from pathlib import Path
from flask import Blueprint, jsonify, send_from_directory, current_app
from mysql.connector import Error
from db import get_db_connection

web_bp = Blueprint("usms_web", __name__)
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


@web_bp.get("/app")
def web_app():
    return send_from_directory(FRONTEND, "index.html")


@web_bp.get("/app-assets/<path:filename>")
def web_assets(filename):
    return send_from_directory(FRONTEND, filename)


@web_bp.get("/api/departments")
def departments():
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT department_id, department_name
            FROM departments ORDER BY department_name
        """)
        return jsonify(status="success", data=cursor.fetchall())
    except Error:
        current_app.logger.exception("Department lookup failed")
        return jsonify(message="Database operation failed"), 500
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
