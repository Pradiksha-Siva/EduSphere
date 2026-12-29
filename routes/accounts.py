"""Administrator directory and allowlisted account operations."""
import re

from flask import Blueprint, jsonify, request, session
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from extensions import db
from models import Admin, Department, Staff, Student

accounts = Blueprint("accounts", __name__, url_prefix="/api/admin")
MODELS = {"students": Student, "staff": Staff}
STUDENT_FIELDS = ("student_id", "register_no", "first_name", "last_name",
                  "department_id", "year", "semester", "section", "batch")
STAFF_FIELDS = ("staff_id", "staff_name", "designation", "department_id")


def fields(record, names):
    return {name: getattr(record, name) for name in names}


def account(record):
    names = STUDENT_FIELDS if isinstance(record, Student) else STAFF_FIELDS
    return fields(record, names + ("email", "phone"))


@accounts.before_request
def require_admin():
    uid = session.get("user_id")
    if session.get("user_role") != "admin" or not uid or not db.session.get(Admin, uid):
        return jsonify(error="Administrator login required."), 403


@accounts.get("/departments")
def departments():
    return jsonify([fields(d, ("department_id", "department_code", "department_name"))
                    for d in Department.query.order_by(Department.department_id)])


@accounts.get("/accounts")
def directory():
    return jsonify({kind: account_rows(model) for kind, model in MODELS.items()})


def account_rows(model):
    return [account(row) for row in model.query.order_by(*model.__table__.primary_key)]


@accounts.get("/<kind>")
def listing(kind):
    model = MODELS.get(kind)
    if not model:
        return jsonify(error="Unknown account type."), 404
    return jsonify(account_rows(model))


@accounts.route("/<kind>/<int:uid>", methods=["GET", "PATCH"])
def detail(kind, uid):
    model = MODELS.get(kind)
    row = db.session.get(model, uid) if model and 0 < uid <= 2147483647 else None
    if not row:
        return jsonify(error="Account not found."), 404
    if request.method == "GET":
        return jsonify(account(row))

    data = request.get_json(silent=True)
    allowed = {"email", "phone"} | ({"first_name", "last_name"} if model is Student else {"staff_name"})
    if not isinstance(data, dict) or not data or data.keys() - allowed:
        return jsonify(error="Invalid account fields."), 400
    changes = {}
    for key, raw in data.items():
        value = raw.strip() if isinstance(raw, str) else ""
        if not value or not value.isprintable() or len(value) > model.__table__.c[key].type.length:
            return jsonify(error=f"Invalid {key}."), 400
        if key == "email":
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
                return jsonify(error="Invalid email."), 400
            for table in (Student, Staff, Admin):
                other = table.query.filter_by(email=value).first()
                if other is not None and other is not row:
                    return jsonify(error="Email already in use."), 409
        if key == "phone" and not re.fullmatch(r"\+?[0-9]{7,15}", value):
            return jsonify(error="Invalid phone number."), 400
        changes[key] = value
    for key, value in changes.items():
        setattr(row, key, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Account conflict."), 409
    return jsonify(account(row))


@accounts.post("/staff/<int:uid>/reset-password")
def reset_staff_password(uid):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"new_password"}:
        return jsonify(error="Supply only the new password."), 400
    password = data["new_password"]
    if not isinstance(password, str) or not 15 <= len(password) <= 128 or not password.strip():
        return jsonify(error="Use a password of 15 to 128 characters."), 400
    staff = db.session.get(Staff, uid) if 0 < uid <= 2147483647 else None
    if staff is None:
        return jsonify(error="Staff account not found."), 404
    staff.password_hash = generate_password_hash(password)
    db.session.commit()
    return jsonify(staff_id=uid, message="Password reset completed.")
