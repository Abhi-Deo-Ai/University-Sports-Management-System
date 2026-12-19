import re

from flask import Blueprint, request, jsonify, session, current_app

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from mysql.connector import Error, IntegrityError

from db import get_db_connection


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


@auth_bp.route("/register", methods=["POST"])
def register():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "message": "Valid JSON data is required"
        }), 400

    full_name = data.get("full_name")
    email = data.get("email")
    password = data.get("password")
    department_id = data.get("department_id")

    # Input validation
    if not all(isinstance(value, str) for value in
               (full_name, email, password)):
        return jsonify({
            "message": "Name, email and password are required"
        }), 400

    full_name = full_name.strip()
    email = email.strip().lower()

    if not full_name or len(full_name) > 100:
        return jsonify({
            "message": "Invalid full name"
        }), 400

    if len(email) > 255 or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", email
    ):
        return jsonify({
            "message": "Invalid email address"
        }), 400

    if not 12 <= len(password) <= 128:
        return jsonify({
            "message": "Password must contain 12-128 characters"
        }), 400

    if type(department_id) is not int or department_id <= 0:
        return jsonify({
            "message": "Invalid department ID"
        }), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Check duplicate email
        cursor.execute(
            "SELECT user_id FROM users WHERE email = %s",
            (email,)
        )

        if cursor.fetchone():
            return jsonify({
                "message": "Email already registered"
            }), 409

        # Retrieve student role
        cursor.execute(
            "SELECT role_id FROM roles WHERE role_name = %s",
            ("student",)
        )

        role = cursor.fetchone()

        if not role:
            return jsonify({
                "message": "Student role is not configured"
            }), 500

        # Verify department
        cursor.execute(
            """SELECT department_id FROM departments
               WHERE department_id = %s""",
            (department_id,)
        )

        if not cursor.fetchone():
            return jsonify({
                "message": "Department does not exist"
            }), 400

        # Hash password
        password_hash = generate_password_hash(password)

        # Insert new student
        cursor.execute("""
            INSERT INTO users
            (full_name, email, password_hash,
             role_id, department_id)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            full_name,
            email,
            password_hash,
            role["role_id"],
            department_id
        ))

        user_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Student registered successfully",
            "user_id": user_id
        }), 201

    except IntegrityError as error:
        if connection is not None:
            connection.rollback()

        if error.errno == 1062:
            return jsonify({
                "message": "Email already registered"
            }), 409

        return jsonify({
            "message": "Database integrity error"
        }), 500

    except Error:
        if connection is not None:
            connection.rollback()

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()

@auth_bp.route("/login", methods=["POST"])
def login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "message": "Valid JSON data is required"
        }), 400

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({
            "message": "Email and password are required"
        }), 400

    email = email.strip().lower()

    if not email or len(email) > 255 or not 1 <= len(password) <= 128:
        return jsonify({
            "message": "Invalid email or password"
        }), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                u.user_id,
                u.full_name,
                u.email,
                u.password_hash,
                r.role_name
            FROM users u
            JOIN roles r
                ON u.role_id = r.role_id
            WHERE u.email = %s
        """, (email,))

        user = cursor.fetchone()

        if not user or not check_password_hash(
            user["password_hash"], password
        ):
            return jsonify({
                "message": "Invalid email or password"
            }), 401

        # Clear any previous session
        session.clear()

        # Store authenticated user identity
        session["user_id"] = user["user_id"]

        return jsonify({
            "status": "success",
            "message": "Login successful",
            "user": {
                "user_id": user["user_id"],
                "full_name": user["full_name"],
                "email": user["email"],
                "role": user["role_name"]
            }
        }), 200

    except Error:
        current_app.logger.exception("Login database error")

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()   



@auth_bp.route("/me", methods=["GET"])
def current_user():

    user_id = session.get("user_id")

    if user_id is None:
        return jsonify({
            "message": "Authentication required"
        }), 401

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                u.user_id,
                u.full_name,
                u.email,
                r.role_name AS role,
                d.department_name
            FROM users u
            JOIN roles r
                ON u.role_id = r.role_id
            LEFT JOIN departments d
                ON u.department_id = d.department_id
            WHERE u.user_id = %s
        """, (user_id,))

        user = cursor.fetchone()

        if not user:
            session.clear()

            return jsonify({
                "message": "User no longer exists"
            }), 401

        return jsonify({
            "status": "success",
            "user": user
        }), 200

    except Error:
        current_app.logger.exception("Current user lookup failed")

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()   



@auth_bp.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return jsonify({
        "status": "success",
        "message": "Logout successful"
    }), 200                              