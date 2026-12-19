
from datetime import datetime
from flask import Blueprint, request, g

from permissions import require_roles
from borrowings import database_operation

events_bp = Blueprint("events", __name__, url_prefix="/api/events")

ADMINS = ("sports_admin", "system_admin")
ALL_ROLES = ("student", *ADMINS)


EVENT_QUERY = """
    SELECT e.*,
        (
            SELECT COUNT(*)
            FROM event_registrations er
            WHERE er.event_id = e.event_id
            AND er.status = 'registered'
        ) AS registered_count
    FROM events e
"""


def get_event(cursor, event_id):
    cursor.execute("""
        SELECT * FROM events
        WHERE event_id = %s
        FOR UPDATE
    """, (event_id,))
    return cursor.fetchone()


def participant_count(cursor, event_id):
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM event_registrations
        WHERE event_id = %s
        AND status = 'registered'
    """, (event_id,))
    return cursor.fetchone()["total"]


def validate_event(data):

    for field, limit in (
        ("event_name", 150),
        ("venue", 150)
    ):
        value = data.get(field)

        if not isinstance(value, str):
            raise ValueError(f"Invalid {field}")

        value = value.strip()

        if not value or len(value) > limit:
            raise ValueError(f"Invalid {field}")

        data[field] = value

    capacity = data.get("max_participants")

    if type(capacity) is not int or not 1 <= capacity <= 2147483647:
        raise ValueError("Invalid participant capacity")

    description = data.get("description", "")

    if description is None:
        description = ""

    if not isinstance(description, str) or len(description) > 10000:
        raise ValueError("Invalid description")

    data["description"] = description

    date = data.get("event_date")

    if isinstance(date, str):
        date = datetime.fromisoformat(date)

    if not isinstance(date, datetime) or date.tzinfo is not None:
        raise ValueError("Use local date and time")

    data["event_date"] = date

    return data


# GET ALL EVENTS
@events_bp.route("", methods=["GET"])
@require_roles(*ALL_ROLES)
@database_operation()
def list_events(cursor):

    cursor.execute(EVENT_QUERY + " ORDER BY e.event_date")

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


# GET SPECIFIC EVENT
@events_bp.route("/<int:event_id>", methods=["GET"])
@require_roles(*ALL_ROLES)
@database_operation()
def event_details(cursor, event_id):

    cursor.execute(
        EVENT_QUERY + " WHERE e.event_id = %s",
        (event_id,)
    )

    event = cursor.fetchone()

    if not event:
        return {"message": "Event not found"}, 404

    return {"status": "success", "data": event}, 200


# CREATE EVENT
@events_bp.route("", methods=["POST"])
@require_roles(*ADMINS)
@database_operation(write=True)
def create_event(cursor):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"message": "Invalid JSON"}, 400

    try:
        data = validate_event(data)

        if data["event_date"] <= datetime.now():
            raise ValueError("Event must be scheduled in the future")

    except (ValueError, TypeError) as error:
        return {"message": str(error)}, 400

    cursor.execute("""
        INSERT INTO events
        (event_name, description, event_date,
         venue, max_participants, created_by)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        data["event_name"],
        data["description"],
        data["event_date"],
        data["venue"],
        data["max_participants"],
        g.current_user["user_id"]
    ))

    return {
        "status": "success",
        "message": "Event created successfully",
        "event_id": cursor.lastrowid
    }, 201


# UPDATE OR CANCEL EVENT
@events_bp.route("/<int:event_id>", methods=["PATCH"])
@require_roles(*ADMINS)
@database_operation(write=True)
def update_event(cursor, event_id):

    data = request.get_json(silent=True)

    allowed = {
        "event_name", "description", "event_date",
        "venue", "max_participants", "status"
    }

    if not isinstance(data, dict) or not data:
        return {"message": "Invalid JSON"}, 400

    if set(data) - allowed:
        return {"message": "Unsupported fields"}, 400

    event = get_event(cursor, event_id)

    if not event:
        return {"message": "Event not found"}, 404

    if event["status"] != "upcoming":
        return {"message": "Event is already closed"}, 409

    updated = {**event, **data}

    try:
        updated = validate_event(updated)

        if (
            "event_date" in data
            and updated["event_date"] <= datetime.now()
        ):
            raise ValueError("New event date must be in the future")

    except (ValueError, TypeError) as error:
        return {"message": str(error)}, 400

    if updated["status"] not in (
        "upcoming", "completed", "cancelled"
    ):
        return {"message": "Invalid event status"}, 400

    if (
        updated["status"] == "completed"
        and updated["event_date"] > datetime.now()
    ):
        return {"message": "Event has not started"}, 409

    if updated["max_participants"] < participant_count(cursor, event_id):
        return {
            "message": "Capacity cannot be below registered participants"
        }, 409

    cursor.execute("""
        UPDATE events
        SET event_name = %s,
            description = %s,
            event_date = %s,
            venue = %s,
            max_participants = %s,
            status = %s
        WHERE event_id = %s
    """, (
        updated["event_name"],
        updated["description"],
        updated["event_date"],
        updated["venue"],
        updated["max_participants"],
        updated["status"],
        event_id
    ))

    if updated["status"] == "cancelled":
        cursor.execute("""
            UPDATE event_registrations
            SET status = 'cancelled'
            WHERE event_id = %s
            AND status = 'registered'
        """, (event_id,))

    return {
        "status": "success",
        "message": "Event updated successfully"
    }, 200


# STUDENT EVENT REGISTRATION
@events_bp.route("/<int:event_id>/register", methods=["POST"])
@require_roles("student")
@database_operation(write=True)
def register_event(cursor, event_id):

    user_id = g.current_user["user_id"]
    event = get_event(cursor, event_id)

    if not event:
        return {"message": "Event not found"}, 404

    if (
        event["status"] != "upcoming"
        or event["event_date"] <= datetime.now()
    ):
        return {"message": "Registration is closed"}, 409

    cursor.execute("""
        SELECT registration_id, status
        FROM event_registrations
        WHERE event_id = %s AND user_id = %s
    """, (event_id, user_id))

    existing = cursor.fetchone()

    if existing and existing["status"] == "registered":
        return {"message": "Already registered"}, 409

    if participant_count(cursor, event_id) >= event["max_participants"]:
        return {"message": "Event capacity reached"}, 409

    if existing:

        cursor.execute("""
            UPDATE event_registrations
            SET status = 'registered',
                registered_at = NOW()
            WHERE registration_id = %s
        """, (existing["registration_id"],))

    else:

        cursor.execute("""
            INSERT INTO event_registrations
            (event_id, user_id)
            VALUES (%s, %s)
        """, (event_id, user_id))

    return {
        "status": "success",
        "message": "Event registration successful"
    }, 201


# CANCEL STUDENT REGISTRATION
@events_bp.route(
    "/<int:event_id>/cancel-registration",
    methods=["POST"]
)
@require_roles("student")
@database_operation(write=True)
def cancel_registration(cursor, event_id):

    event = get_event(cursor, event_id)

    if not event:
        return {"message": "Event not found"}, 404

    if (
        event["status"] != "upcoming"
        or event["event_date"] <= datetime.now()
    ):
        return {"message": "Cancellation is closed"}, 409

    cursor.execute("""
        UPDATE event_registrations
        SET status = 'cancelled'
        WHERE event_id = %s
        AND user_id = %s
        AND status = 'registered'
    """, (event_id, g.current_user["user_id"]))

    if cursor.rowcount == 0:
        return {"message": "Active registration not found"}, 404

    return {
        "status": "success",
        "message": "Registration cancelled"
    }, 200


# STUDENT REGISTRATION HISTORY
@events_bp.route("/my-registrations", methods=["GET"])
@require_roles("student")
@database_operation()
def my_registrations(cursor):

    cursor.execute("""
        SELECT er.registration_id,
               er.registered_at,
               er.status,
               e.event_id,
               e.event_name,
               e.event_date,
               e.venue,
               e.status AS event_status
        FROM event_registrations er
        JOIN events e ON er.event_id = e.event_id
        WHERE er.user_id = %s
        ORDER BY er.registered_at DESC
    """, (g.current_user["user_id"],))

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200


# ADMIN VIEW PARTICIPANTS
@events_bp.route("/<int:event_id>/registrations", methods=["GET"])
@require_roles(*ADMINS)
@database_operation()
def event_participants(cursor, event_id):

    cursor.execute("""
        SELECT er.registration_id,
               er.registered_at,
               er.status,
               u.user_id,
               u.full_name,
               u.email
        FROM event_registrations er
        JOIN users u ON er.user_id = u.user_id
        WHERE er.event_id = %s
        ORDER BY er.registered_at
    """, (event_id,))

    records = cursor.fetchall()

    return {
        "status": "success",
        "count": len(records),
        "data": records
    }, 200
