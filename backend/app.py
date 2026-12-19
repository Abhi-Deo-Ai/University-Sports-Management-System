from events import events_bp
from notices import notices_bp
from dashboard import dashboard_bp
from usms_web import web_bp
from flask import request

from permissions import require_roles
from flask import g

import os
from flask import Flask, jsonify
from db import get_db_connection
from mysql.connector import Error
from auth import auth_bp

from equipment import equipment_bp

from borrowings import borrowing_bp

app = Flask(__name__)

secret_key = os.getenv("SECRET_KEY")

if not secret_key:
    raise RuntimeError("SECRET_KEY is not configured")

app.config.update(
    SECRET_KEY=secret_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False
)

app.register_blueprint(auth_bp)
app.register_blueprint(equipment_bp)
app.register_blueprint(borrowing_bp)
app.register_blueprint(events_bp)
app.register_blueprint(notices_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(web_bp)


# API 1: Backend health check
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "USMS Backend is running",
        "status": "success"
    }), 200


# API 2: Retrieve all equipment
@app.route("/api/equipment", methods=["GET"])
@require_roles("student", "sports_admin", "system_admin")
def get_equipment():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()

        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT equipment_id,
                   equipment_name,
                   category,
                   total_quantity,
                   available_quantity
            FROM equipment
            ORDER BY equipment_id
        """)

        equipment = cursor.fetchall()

        return jsonify({
            "status": "success",
            "count": len(equipment),
            "data": equipment
        }), 200

    except Error:
        app.logger.exception("Database operation failed")

        return jsonify({
            "status": "error",
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


@app.route("/api/student/test", methods=["GET"])
@require_roles("student")
def student_test():

    return jsonify({
        "message": "Student access granted",
        "user": g.current_user
    }), 200


@app.route("/api/admin/test", methods=["GET"])
@require_roles("sports_admin", "system_admin")
def admin_test():

    return jsonify({
        "message": "Admin access granted",
        "user": g.current_user
    }), 200


@app.route("/api/system-admin/test", methods=["GET"])
@require_roles("system_admin")
def system_admin_test():

    return jsonify({
        "message": "System admin access granted",
        "user": g.current_user
    }), 200


@app.before_request
def protect_api_requests():

    if request.path.startswith("/api/") and request.method in (
        "POST", "PUT", "PATCH", "DELETE"
    ):

        if request.headers.get("X-USMS-Request") != "1":
            return jsonify({
                "message": "Invalid request header"
            }), 403

        origin = request.headers.get("Origin")

        if origin and origin not in (
            "http://127.0.0.1:5000",
            "http://localhost:5000"
        ):
            return jsonify({
                "message": "Cross-origin request forbidden"
            }), 403


@app.before_request
def protect_api_requests():

    if request.path.startswith("/api/") and request.method in (
        "POST", "PUT", "PATCH", "DELETE"
    ):

        if request.headers.get("X-USMS-Request") != "1":
            return jsonify({
                "message": "Invalid request header"
            }), 403

        origin = request.headers.get("Origin")

        if origin and origin not in (
            "http://127.0.0.1:5000",
            "http://localhost:5000"
        ):
            return jsonify({
                "message": "Cross-origin request forbidden"
            }), 403


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)