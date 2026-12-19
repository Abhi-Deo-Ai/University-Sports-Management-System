from functools import wraps

from flask import session, jsonify, g, current_app
from mysql.connector import Error

from db import get_db_connection


def require_roles(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            user_id = session.get("user_id")

            # Authentication check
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
                        r.role_name AS role
                    FROM users u
                    JOIN roles r
                        ON u.role_id = r.role_id
                    WHERE u.user_id = %s
                """, (user_id,))

                user = cursor.fetchone()

                if not user:
                    session.clear()

                    return jsonify({
                        "message": "Authentication required"
                    }), 401

                # Authorization check
                if user["role"] not in allowed_roles:
                    return jsonify({
                        "message": "Access forbidden"
                    }), 403

                # Store user for the current request
                g.current_user = user

            except Error:
                current_app.logger.exception(
                    "Authorization check failed"
                )

                return jsonify({
                    "message": "Database operation failed"
                }), 500

            finally:
                if cursor is not None:
                    cursor.close()

                if connection is not None:
                    connection.close()

            return function(*args, **kwargs)

        return wrapper

    return decorator