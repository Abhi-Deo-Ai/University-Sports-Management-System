from flask import Blueprint, request, jsonify, current_app
from mysql.connector import Error, IntegrityError

from db import get_db_connection
from permissions import require_roles


equipment_bp = Blueprint(
    "equipment",
    __name__,
    url_prefix="/api/equipment"
)


# GET SPECIFIC EQUIPMENT
@equipment_bp.route("/<int:equipment_id>", methods=["GET"])
@require_roles("student", "sports_admin", "system_admin")
def get_equipment_by_id(equipment_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                equipment_id,
                equipment_name,
                category,
                total_quantity,
                available_quantity,
                total_quantity - available_quantity
                    AS issued_quantity
            FROM equipment
            WHERE equipment_id = %s
        """, (equipment_id,))

        equipment = cursor.fetchone()

        if not equipment:
            return jsonify({
                "message": "Equipment not found"
            }), 404

        return jsonify({
            "status": "success",
            "data": equipment
        }), 200

    except Error:
        current_app.logger.exception(
            "Equipment retrieval failed"
        )

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# CREATE NEW EQUIPMENT
@equipment_bp.route("", methods=["POST"])
@require_roles("sports_admin", "system_admin")
def create_equipment():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "message": "Valid JSON data is required"
        }), 400

    equipment_name = data.get("equipment_name")
    category = data.get("category")
    total_quantity = data.get("total_quantity")

    # Validate equipment name
    if not isinstance(equipment_name, str):
        return jsonify({
            "message": "Equipment name is required"
        }), 400

    equipment_name = equipment_name.strip()

    if not equipment_name or len(equipment_name) > 100:
        return jsonify({
            "message": "Invalid equipment name"
        }), 400

    # Validate category
    if not isinstance(category, str):
        return jsonify({
            "message": "Category is required"
        }), 400

    category = category.strip()

    if not category or len(category) > 50:
        return jsonify({
            "message": "Invalid category"
        }), 400

    # Validate quantity
    if (
        type(total_quantity) is not int
        or not 1 <= total_quantity <= 2147483647
    ):
        return jsonify({
            "message": "Quantity must be a positive integer within the supported range"
        }), 400

    # All newly added equipment is available
    available_quantity = total_quantity

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO equipment
            (
                equipment_name,
                category,
                total_quantity,
                available_quantity
            )
            VALUES (%s, %s, %s, %s)
        """, (
            equipment_name,
            category,
            total_quantity,
            available_quantity
        ))

        equipment_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Equipment added successfully",
            "data": {
                "equipment_id": equipment_id,
                "equipment_name": equipment_name,
                "category": category,
                "total_quantity": total_quantity,
                "available_quantity": available_quantity,
                "issued_quantity": 0
            }
        }), 201

    except IntegrityError as error:

        if connection is not None:
            connection.rollback()

        if error.errno == 1062:
            return jsonify({
                "message": "Equipment already exists"
            }), 409

        current_app.logger.exception(
            "Equipment integrity error"
        )

        return jsonify({
            "message": "Database integrity error"
        }), 500

    except Error:

        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Equipment creation failed"
        )

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()

# UPDATE EQUIPMENT
@equipment_bp.route("/<int:equipment_id>", methods=["PATCH"])
@require_roles("sports_admin", "system_admin")
def update_equipment(equipment_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "message": "Valid JSON data is required"
        }), 400

    allowed_fields = {
        "equipment_name",
        "category",
        "total_quantity"
    }

    if set(data) - allowed_fields:
        return jsonify({
            "message": "Unsupported update fields"
        }), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        connection.start_transaction()

        cursor = connection.cursor(dictionary=True)

        # Lock equipment record during update
        cursor.execute("""
            SELECT *
            FROM equipment
            WHERE equipment_id = %s
            FOR UPDATE
        """, (equipment_id,))

        equipment = cursor.fetchone()

        if not equipment:
            connection.rollback()

            return jsonify({
                "message": "Equipment not found"
            }), 404

        equipment_name = data.get(
            "equipment_name",
            equipment["equipment_name"]
        )

        category = data.get(
            "category",
            equipment["category"]
        )

        total_quantity = data.get(
            "total_quantity",
            equipment["total_quantity"]
        )

        # Validate name
        if (
            not isinstance(equipment_name, str)
            or not equipment_name.strip()
            or len(equipment_name.strip()) > 100
        ):
            connection.rollback()

            return jsonify({
                "message": "Invalid equipment name"
            }), 400

        # Validate category
        if (
            not isinstance(category, str)
            or not category.strip()
            or len(category.strip()) > 50
        ):
            connection.rollback()

            return jsonify({
                "message": "Invalid category"
            }), 400

        # Validate quantity
        if (
            type(total_quantity) is not int
            or not 0 <= total_quantity <= 2147483647
        ):
            connection.rollback()

            return jsonify({
                "message": "Invalid total quantity"
            }), 400

        equipment_name = equipment_name.strip()
        category = category.strip()

        # Preserve issued quantity
        issued_quantity = (
            equipment["total_quantity"]
            - equipment["available_quantity"]
        )

        if total_quantity < issued_quantity:
            connection.rollback()

            return jsonify({
                "message": "Total quantity cannot be less than issued quantity"
            }), 409

        available_quantity = (
            total_quantity - issued_quantity
        )

        cursor.execute("""
            UPDATE equipment
            SET equipment_name = %s,
                category = %s,
                total_quantity = %s,
                available_quantity = %s
            WHERE equipment_id = %s
        """, (
            equipment_name,
            category,
            total_quantity,
            available_quantity,
            equipment_id
        ))

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Equipment updated successfully",
            "data": {
                "equipment_id": equipment_id,
                "equipment_name": equipment_name,
                "category": category,
                "total_quantity": total_quantity,
                "available_quantity": available_quantity,
                "issued_quantity": issued_quantity
            }
        }), 200

    except IntegrityError as error:

        if connection is not None:
            connection.rollback()

        if error.errno == 1062:
            return jsonify({
                "message": "Equipment name already exists"
            }), 409

        current_app.logger.exception(
            "Equipment update integrity error"
        )

        return jsonify({
            "message": "Database integrity error"
        }), 500

    except Error:

        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Equipment update failed"
        )

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# DELETE EQUIPMENT
@equipment_bp.route("/<int:equipment_id>", methods=["DELETE"])
@require_roles("sports_admin", "system_admin")
def delete_equipment(equipment_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        connection.start_transaction()

        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM equipment
            WHERE equipment_id = %s
            FOR UPDATE
        """, (equipment_id,))

        equipment = cursor.fetchone()

        if not equipment:
            connection.rollback()

            return jsonify({
                "message": "Equipment not found"
            }), 404

        # Check issued quantity
        if (
            equipment["available_quantity"]
            != equipment["total_quantity"]
        ):
            connection.rollback()

            return jsonify({
                "message": "Cannot delete equipment currently issued"
            }), 409

        # Check borrowing history
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM borrowings
            WHERE equipment_id = %s
        """, (equipment_id,))

        if cursor.fetchone()["total"] > 0:
            connection.rollback()

            return jsonify({
                "message": "Cannot delete equipment with borrowing history"
            }), 409

        # Check waiting-list history
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM waiting_list
            WHERE equipment_id = %s
        """, (equipment_id,))

        if cursor.fetchone()["total"] > 0:
            connection.rollback()

            return jsonify({
                "message": "Cannot delete equipment with waiting-list records"
            }), 409

        cursor.execute("""
            DELETE FROM equipment
            WHERE equipment_id = %s
        """, (equipment_id,))

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Equipment deleted successfully"
        }), 200

    except IntegrityError as error:

        if connection is not None:
            connection.rollback()

        if error.errno == 1451:
            return jsonify({
                "message": "Equipment has dependent records"
            }), 409

        current_app.logger.exception(
            "Equipment deletion integrity error"
        )

        return jsonify({
            "message": "Database integrity error"
        }), 500

    except Error:

        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Equipment deletion failed"
        )

        return jsonify({
            "message": "Database operation failed"
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()

