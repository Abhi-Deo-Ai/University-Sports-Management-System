from flask import Flask, jsonify
from db import get_db_connection
from mysql.connector import Error

app = Flask(__name__)


# API 1: Backend health check
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "USMS Backend is running",
        "status": "success"
    }), 200


# API 2: Retrieve all equipment
@app.route("/api/equipment", methods=["GET"])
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


if __name__ == "__main__":
    app.run(debug=True)