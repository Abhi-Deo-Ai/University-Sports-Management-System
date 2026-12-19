from getpass import getpass

from werkzeug.security import generate_password_hash
from mysql.connector import Error

from db import get_db_connection


def create_admin(full_name, email, password, role_name):

    if role_name not in ("sports_admin", "system_admin"):
        print("Invalid administrator role")
        return

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Check whether account already exists
        cursor.execute(
            "SELECT user_id FROM users WHERE email = %s",
            (email,)
        )

        if cursor.fetchone():
            print("Email already registered:", email)
            return

        # Retrieve administrator role
        cursor.execute(
            "SELECT role_id FROM roles WHERE role_name = %s",
            (role_name,)
        )

        role = cursor.fetchone()

        if not role:
            print("Role not found:", role_name)
            return

        # Generate secure password hash
        password_hash = generate_password_hash(password)

        # Insert administrator
        cursor.execute("""
            INSERT INTO users
            (full_name, email, password_hash,
             role_id, department_id)
            VALUES (%s, %s, %s, %s, NULL)
        """, (
            full_name,
            email,
            password_hash,
            role["role_id"]
        ))

        connection.commit()

        print("Administrator created successfully")
        print("User ID:", cursor.lastrowid)
        print("Email:", email)
        print("Role:", role_name)

    except Error:
        if connection is not None:
            connection.rollback()

        print("Database operation failed")

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


if __name__ == "__main__":

    print("USMS Administrator Provisioning")
    print("1. Sports Administrator")
    print("2. System Administrator")

    choice = input("Select role (1 or 2): ").strip()

    roles = {
        "1": "sports_admin",
        "2": "system_admin"
    }

    if choice not in roles:
        raise SystemExit("Invalid choice")

    full_name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()

    if not full_name or len(full_name) > 100:
        raise SystemExit("Invalid full name")

    if not email or "@" not in email or len(email) > 255:
        raise SystemExit("Invalid email")

    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        raise SystemExit("Passwords do not match")

    if not 12 <= len(password) <= 128:
        raise SystemExit("Password must contain 12-128 characters")

    create_admin(
        full_name,
        email,
        password,
        roles[choice]
    )