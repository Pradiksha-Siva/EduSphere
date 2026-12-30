"""Period-wise subject attendance APIs (additive; legacy attendance untouched)."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import uuid

from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import (
    AcademicPlanSession,
    AcademicPlanSubject,
    AttendanceSession,
    ClassAdvisor,
    Department,
    PeriodAttendance,
    PeriodAttendanceChange,
    Staff,
    Student,
    Subject,
    Timetable,
)
from routes.academics import _advisor_classes, teaching_classes

period_attendance = Blueprint(
    "period_attendance",
    __name__,
    url_prefix="/api/faculty/attendance/periods",
)
student_period_attendance = Blueprint(
    "student_period_attendance",
    __name__,
    url_prefix="/api/attendance/periods",
)

VALID_STATUSES = ("Present", "Absent", "OD")
WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


class PeriodAPIError(Exception):
    def __init__(self, message, code=400):
        self.message = message
        self.code = code


@period_attendance.errorhandler(PeriodAPIError)
@student_period_attendance.errorhandler(PeriodAPIError)
def handle_error(error):
    db.session.rollback()
    return jsonify(error=error.message), error.code


@period_attendance.before_request
def require_faculty():
    uid = session.get("user_id")
    if session.get("user_role") != "faculty" or not uid or not db.session.get(Staff, uid):
        return jsonify(error="Faculty login required."), 403


@student_period_attendance.before_request
def require_student():
    uid = session.get("user_id")
    if session.get("user_role") != "student" or not uid or not db.session.get(Student, uid):
        return jsonify(error="Student login required."), 403


@period_attendance.before_request
@student_period_attendance.before_request
def require_period_schema():
    tables = set(inspect(db.session.connection()).get_table_names())
    if not {"attendance_session", "period_attendance", "period_attendance_change"}.issubset(tables):
        raise PeriodAPIError("Period attendance migration is not installed. Contact your administrator.", 503)


@period_attendance.after_request
@student_period_attendance.after_request
def no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _positive_int(value, field):
    if isinstance(value, bool):
        raise PeriodAPIError(f"Invalid {field}.")
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 10:
        value = int(value)
    if type(value) is not int or not 0 < value <= 2147483647:
        raise PeriodAPIError(f"Invalid {field}.")
    return value


def _parse_date(raw, field="session_date", *, forbid_future=True):
    if not isinstance(raw, str) or not raw:
        raise PeriodAPIError(f"Select a valid {field.replace('_', ' ')}.")
    try:
        parsed = date.fromisoformat(raw)
        if parsed.isoformat() != raw:
            raise ValueError
    except ValueError:
        raise PeriodAPIError(f"Select a valid {field.replace('_', ' ')}.")
    if forbid_future and parsed > date.today():
        raise PeriodAPIError("Cannot record or query future scheduled attendance.", 400)
    return parsed


def _duration_minutes(start_time, end_time):
    if start_time is None or end_time is None:
        raise PeriodAPIError("Timetable slot is missing start or end time.", 409)
    start_sec = start_time.hour * 3600 + start_time.minute * 60 + start_time.second
    end_sec = end_time.hour * 3600 + end_time.minute * 60 + end_time.second
    diff = end_sec - start_sec
    if diff <= 0 or diff % 60 != 0 or diff // 60 > 360:
        raise PeriodAPIError("Timetable slot has an invalid duration.", 409)
    return diff // 60


def _plan_metadata(timetable_ids, subject_ids):
    """Load academic_plan_* metadata when present; return empty dicts on minimal schemas."""
    conn = db.session.connection()
    insp = inspect(conn)
    subjects = {}
    sessions = {}
    if subject_ids and insp.has_table("academic_plan_subject"):
        rows = AcademicPlanSubject.query.filter(
            AcademicPlanSubject.subject_id.in_(subject_ids)
        ).all()
        subjects = {r.subject_id: r.subject_type for r in rows}
    if timetable_ids and insp.has_table("academic_plan_session"):
        rows = AcademicPlanSession.query.filter(
            AcademicPlanSession.timetable_id.in_(timetable_ids)
        ).all()
        sessions = {r.timetable_id: (r.group_ref, r.session_ref) for r in rows}
    return subjects, sessions


def _resolve_unique_batch(department_id, academic_year, section):
    """Require exactly one non-empty batch in class_advisor for (dept, year, section)."""
    advisors = ClassAdvisor.query.filter_by(
        department_id=department_id,
        academic_year=academic_year,
        section=section,
    ).all()
    if not advisors:
        return None, "missing"
    batches = {(a.batch or "").strip() for a in advisors}
    if "" in batches or len(batches) != 1:
        return None, "ambiguous"
    return next(iter(batches)), "ok"


def _roster_for_slot(slot, batch):
    return Student.query.filter_by(
        department_id=slot.department_id,
        year=slot.academic_year,
        semester=slot.semester,
        section=slot.section,
        batch=batch,
    )


def _authorize_slot(slot, staff_id, day):
    weekday = WEEKDAYS[day.weekday()]
    if slot is None:
        raise PeriodAPIError("Timetable slot not found.", 404)
    if slot.staff_id != staff_id:
        raise PeriodAPIError("You are not assigned to this timetable period.", 403)
    if slot.day_of_week != weekday:
        raise PeriodAPIError(
            f"Selected date ({weekday}) does not match scheduled day ({slot.day_of_week}).",
            400,
        )
    subject = db.session.get(Subject, slot.subject_id)
    if subject is None or subject.staff_id != staff_id:
        raise PeriodAPIError("Subject is not assigned to you.", 403)
    if subject.department_id != slot.department_id or subject.semester != slot.semester:
        raise PeriodAPIError("Timetable slot does not match subject metadata.", 409)
    if slot.academic_year not in (1, 2, 3, 4) or slot.semester not in (
        slot.academic_year * 2 - 1,
        slot.academic_year * 2,
    ):
        raise PeriodAPIError("Timetable slot has an invalid year/semester.", 409)
    batch, status = _resolve_unique_batch(slot.department_id, slot.academic_year, slot.section)
    if status == "missing":
        raise PeriodAPIError("No class advisor batch found for this class.", 409)
    if status == "ambiguous":
        raise PeriodAPIError(
            "Ambiguous batch assignment for this class; cannot record attendance safely.",
            409,
        )
    duration = _duration_minutes(slot.start_time, slot.end_time)
    return subject, batch, duration


def _resolve_target_slots(data, staff_id):
    """Resolve and strictly authorize target timetable slots for sheet/POST/PATCH."""
    day = _parse_date(data.get("session_date"))
    weekday = WEEKDAYS[day.weekday()]
    if weekday == "Sunday":
        raise PeriodAPIError("No scheduled periods on Sunday.", 400)

    mode = data.get("mode")
    if mode is None:
        provided = [k for k in ("timetable_id", "session_ref", "group_ref") if data.get(k) not in (None, "")]
        if len(provided) != 1:
            raise PeriodAPIError("Specify exactly one of timetable_id, session_ref, or group_ref.")
        mode = provided[0]
    if mode not in ("timetable_id", "session_ref", "group_ref"):
        raise PeriodAPIError("Invalid selection mode.")

    if mode == "timetable_id":
        tid = _positive_int(data.get("timetable_id"), "timetable_id")
        slot = db.session.get(Timetable, tid)
        slots = [slot] if slot is not None else []
        if not slots:
            raise PeriodAPIError("Timetable slot not found.", 404)
    else:
        ref = data.get(mode)
        if not isinstance(ref, str) or not ref.strip() or len(ref.strip()) > 20:
            raise PeriodAPIError(f"Invalid {mode}.")
        ref = ref.strip()
        if not inspect(db.session.connection()).has_table("academic_plan_session"):
            raise PeriodAPIError("Academic plan session metadata is unavailable.", 409)
        col = (
            AcademicPlanSession.session_ref
            if mode == "session_ref"
            else AcademicPlanSession.group_ref
        )
        rows = (
            db.session.query(Timetable)
            .join(AcademicPlanSession, AcademicPlanSession.timetable_id == Timetable.timetable_id)
            .filter(col == ref, Timetable.day_of_week == weekday)
            .order_by(
                Timetable.period_number.asc(),
                Timetable.department_id.asc(),
                Timetable.academic_year.asc(),
                Timetable.section.asc(),
                Timetable.timetable_id.asc(),
            )
            .all()
        )
        if not rows:
            raise PeriodAPIError(f"No scheduled periods found for {mode} on {weekday}.", 404)
        slots = rows

    tids = [s.timetable_id for s in slots]
    sids = list({s.subject_id for s in slots})
    subject_types, session_meta = _plan_metadata(tids, sids)

    if mode == "session_ref":
        if any(s.staff_id != staff_id for s in slots):
            raise PeriodAPIError("Combined session contains periods not assigned to you.", 403)
        if any(subject_types.get(s.subject_id) != "Theory" for s in slots):
            raise PeriodAPIError("Only Theory sessions may be marked as a combined session_ref.", 400)
        signatures = {
            (s.day_of_week, s.period_number, s.start_time, s.end_time, s.semester)
            for s in slots
        }
        if len(signatures) != 1:
            raise PeriodAPIError("Combined session entries do not share a single period slot.", 409)
    elif mode == "group_ref":
        if any(s.staff_id != staff_id for s in slots):
            raise PeriodAPIError("Lab block contains periods not assigned to you.", 403)
        if any(subject_types.get(s.subject_id) != "Lab" for s in slots):
            raise PeriodAPIError("Only Lab blocks may be marked by group_ref.", 400)
        cohorts = {
            (s.department_id, s.academic_year, s.semester, s.section, s.subject_id)
            for s in slots
        }
        if len(cohorts) != 1:
            raise PeriodAPIError("Lab block entries must belong to the same class and subject.", 409)
        periods = [s.period_number for s in slots]
        if len(periods) != len(set(periods)) or periods != list(range(periods[0], periods[0] + len(periods))):
            raise PeriodAPIError("Lab block entries must be consecutive distinct periods.", 409)

    departments = dict(db.session.query(Department.department_id, Department.department_code).all())
    resolved = []
    for slot in slots:
        subject, batch, duration = _authorize_slot(slot, staff_id, day)
        group_ref, session_ref = session_meta.get(slot.timetable_id, (None, None))
        is_combined = mode == "session_ref" and len(slots) > 1
        resolved.append(
            dict(
                slot=slot,
                subject=subject,
                department_code=departments.get(slot.department_id, str(slot.department_id)),
                batch=batch,
                duration_minutes=duration,
                subject_type=subject_types.get(slot.subject_id),
                group_ref=group_ref,
                session_ref=session_ref,
                is_combined=is_combined,
            )
        )
    return day, weekday, mode, resolved


def _session_dict(entry, subject, dept_code, saved_count, total_students):
    return dict(
        saved=True,
        session_id=entry.session_id,
        timetable_id=entry.timetable_id,
        session_date=entry.session_date.isoformat(),
        department_id=entry.department_id,
        department_code=dept_code,
        academic_year=entry.academic_year,
        semester=entry.semester,
        section=entry.section,
        batch=entry.batch,
        subject_id=entry.subject_id,
        subject_name=subject.subject_name if subject else "",
        subject_code=subject.subject_code if subject else "",
        staff_id=entry.staff_id,
        period_number=entry.period_number,
        start_time=entry.start_time.strftime("%H:%M"),
        end_time=entry.end_time.strftime("%H:%M"),
        duration_minutes=entry.duration_minutes,
        subject_type=entry.subject_type,
        group_ref=entry.group_ref,
        session_ref=entry.session_ref,
        room_number=entry.room_number,
        is_combined=bool(entry.is_combined),
        save_batch_id=entry.save_batch_id,
        saved_count=saved_count,
        total_students=total_students,
    )


def _preview_session_dict(info, day, total_students):
    slot = info["slot"]
    subject = info["subject"]
    return dict(
        saved=False,
        session_id=None,
        timetable_id=slot.timetable_id,
        session_date=day.isoformat(),
        department_id=slot.department_id,
        department_code=info["department_code"],
        academic_year=slot.academic_year,
        semester=slot.semester,
        section=slot.section,
        batch=info["batch"],
        subject_id=slot.subject_id,
        subject_name=subject.subject_name,
        subject_code=subject.subject_code,
        staff_id=slot.staff_id,
        period_number=slot.period_number,
        start_time=slot.start_time.strftime("%H:%M"),
        end_time=slot.end_time.strftime("%H:%M"),
        duration_minutes=info["duration_minutes"],
        subject_type=info["subject_type"],
        group_ref=info["group_ref"],
        session_ref=info["session_ref"],
        room_number=slot.room_number,
        is_combined=info["is_combined"],
        save_batch_id=None,
        saved_count=0,
        total_students=total_students,
    )


def _period_totals(items):
    recorded = len(items)
    present = sum(1 for r in items if r["status"] == "Present")
    absent = sum(1 for r in items if r["status"] == "Absent")
    od = sum(1 for r in items if r["status"] == "OD")
    recorded_min = sum(r["duration_minutes"] for r in items)
    present_min = sum(r["duration_minutes"] for r in items if r["status"] == "Present")
    absent_min = sum(r["duration_minutes"] for r in items if r["status"] == "Absent")
    od_min = sum(r["duration_minutes"] for r in items if r["status"] == "OD")
    # Preserve existing OD rule: Present / Total Recorded * 100 (OD counted separately).
    return dict(
        recorded_periods=recorded,
        present_periods=present,
        absent_periods=absent,
        od_periods=od,
        recorded_minutes=recorded_min,
        present_minutes=present_min,
        absent_minutes=absent_min,
        od_minutes=od_min,
        recorded_hours=round(recorded_min / 60, 2),
        present_hours=round(present_min / 60, 2),
        period_percentage=round(100 * present / recorded, 2) if recorded else None,
        hour_percentage=round(100 * present_min / recorded_min, 2) if recorded_min else None,
    )


@period_attendance.get("/schedule")
def get_schedule():
    """Return authorized marking units (single, combined theory, lab block) for a date."""
    staff_id = session["user_id"]
    day = _parse_date(request.args.get("date"))
    weekday = WEEKDAYS[day.weekday()]
    slots = (
        Timetable.query.filter_by(staff_id=staff_id, day_of_week=weekday)
        .order_by(Timetable.period_number.asc(), Timetable.timetable_id.asc())
        .all()
    )
    if not slots:
        return jsonify(date=day.isoformat(), day_of_week=weekday, units=[])

    tids = [s.timetable_id for s in slots]
    sids = list({s.subject_id for s in slots})
    subject_types, session_meta = _plan_metadata(tids, sids)
    subjects = {s.subject_id: s for s in Subject.query.filter(Subject.subject_id.in_(sids)).all()}
    departments = dict(db.session.query(Department.department_id, Department.department_code).all())
    existing_sessions = {
        (es.timetable_id, es.batch): es
        for es in AttendanceSession.query.filter(
            AttendanceSession.session_date == day,
            AttendanceSession.timetable_id.in_(tids),
        ).all()
    }

    slot_items = []
    for s in slots:
        subj = subjects.get(s.subject_id)
        if not subj or subj.staff_id != staff_id:
            continue
        batch, batch_status = _resolve_unique_batch(s.department_id, s.academic_year, s.section)
        group_ref, session_ref = session_meta.get(s.timetable_id, (None, None))
        duration = _duration_minutes(s.start_time, s.end_time)
        saved = existing_sessions.get((s.timetable_id, batch)) if batch else None
        student_count = _roster_for_slot(s, batch).count() if batch else 0
        saved_count = (
            PeriodAttendance.query.filter_by(session_id=saved.session_id).count()
            if saved
            else 0
        )
        slot_items.append(
            dict(
                timetable_id=s.timetable_id,
                department_id=s.department_id,
                department_code=departments.get(s.department_id, str(s.department_id)),
                academic_year=s.academic_year,
                semester=s.semester,
                section=s.section,
                batch=batch,
                batch_status=batch_status,
                subject_id=s.subject_id,
                subject_name=subj.subject_name,
                subject_code=subj.subject_code,
                subject_type=saved.subject_type if saved else subject_types.get(s.subject_id),
                period_number=saved.period_number if saved else s.period_number,
                start_time=(saved.start_time if saved else s.start_time).strftime("%H:%M"),
                end_time=(saved.end_time if saved else s.end_time).strftime("%H:%M"),
                duration_minutes=saved.duration_minutes if saved else duration,
                group_ref=saved.group_ref if saved else group_ref,
                session_ref=saved.session_ref if saved else session_ref,
                room_number=saved.room_number if saved else s.room_number,
                session_id=saved.session_id if saved else None,
                saved=saved is not None,
                saved_count=saved_count,
                student_count=student_count,
            )
        )

    # Group combined Theory by session_ref and Lab blocks by group_ref.
    combined_groups = defaultdict(list)
    lab_groups = defaultdict(list)
    standalone = []
    for item in slot_items:
        if item["subject_type"] == "Theory" and item["session_ref"]:
            combined_groups[
                (item["session_ref"], item["period_number"], item["start_time"], item["end_time"])
            ].append(item)
        elif item["subject_type"] == "Lab" and item["group_ref"]:
            lab_groups[
                (item["group_ref"], item["department_id"], item["academic_year"], item["semester"], item["section"], item["subject_id"])
            ].append(item)
        else:
            standalone.append(item)

    units = []
    for (ref, pnum, stime, etime), group in combined_groups.items():
        if len(group) > 1:
            units.append(
                dict(
                    unit_type="combined_theory",
                    selection_key=dict(mode="session_ref", session_ref=ref),
                    period_numbers=[pnum],
                    start_time=stime,
                    end_time=etime,
                    total_duration_minutes=group[0]["duration_minutes"],
                    subject_type="Theory",
                    subject_name=group[0]["subject_name"],
                    session_ref=ref,
                    group_ref=group[0]["group_ref"],
                    slots=group,
                    saved=all(i["saved"] for i in group),
                )
            )
        else:
            standalone.append(group[0])

    for (gref, *_), group in lab_groups.items():
        group.sort(key=lambda i: i["period_number"])
        periods = [i["period_number"] for i in group]
        consecutive = len(group) > 1 and periods == list(range(periods[0], periods[0] + len(periods)))
        if consecutive:
            units.append(
                dict(
                    unit_type="lab_block",
                    selection_key=dict(mode="group_ref", group_ref=gref),
                    period_numbers=periods,
                    start_time=group[0]["start_time"],
                    end_time=group[-1]["end_time"],
                    total_duration_minutes=sum(i["duration_minutes"] for i in group),
                    subject_type="Lab",
                    subject_name=group[0]["subject_name"],
                    session_ref=None,
                    group_ref=gref,
                    slots=group,
                    saved=all(i["saved"] for i in group),
                )
            )
        else:
            standalone.extend(group)

    for item in standalone:
        units.append(
            dict(
                unit_type="single_period",
                selection_key=dict(mode="timetable_id", timetable_id=item["timetable_id"]),
                period_numbers=[item["period_number"]],
                start_time=item["start_time"],
                end_time=item["end_time"],
                total_duration_minutes=item["duration_minutes"],
                subject_type=item["subject_type"],
                subject_name=item["subject_name"],
                session_ref=item["session_ref"],
                group_ref=item["group_ref"],
                slots=[item],
                saved=item["saved"],
            )
        )

    units.sort(key=lambda u: (u["period_numbers"][0], u["start_time"], u["subject_name"]))
    return jsonify(date=day.isoformat(), day_of_week=weekday, units=units)


@period_attendance.get("/sheet")
def get_sheet():
    staff_id = session["user_id"]
    day, weekday, mode, resolved = _resolve_target_slots(request.args, staff_id)

    sessions_out = []
    rows_out = []
    total_expected = 0
    total_saved = 0
    total_changes = 0
    any_saved = False

    for info in resolved:
        slot = info["slot"]
        students = (
            _roster_for_slot(slot, info["batch"])
            .order_by(Student.register_no.asc(), Student.student_id.asc())
            .all()
        )
        if not students:
            raise PeriodAPIError("No students found in this assigned class.", 404)

        existing_session = AttendanceSession.query.filter_by(
            session_date=day,
            timetable_id=slot.timetable_id,
            batch=info["batch"],
        ).first()
        saved_map = {}
        if existing_session:
            any_saved = True
            entries = PeriodAttendance.query.filter_by(
                session_id=existing_session.session_id
            ).all()
            saved_map = {e.student_id: e for e in entries}
            total_changes += PeriodAttendanceChange.query.filter_by(
                session_id=existing_session.session_id,
                change_type="Update",
            ).count()
            sessions_out.append(
                _session_dict(
                    existing_session,
                    info["subject"],
                    info["department_code"],
                    len(saved_map),
                    len(students),
                )
            )
        else:
            sessions_out.append(_preview_session_dict(info, day, len(students)))

        total_expected += len(students)
        total_saved += len(saved_map)
        for st in students:
            entry = saved_map.get(st.student_id)
            rows_out.append(
                dict(
                    timetable_id=slot.timetable_id,
                    session_id=existing_session.session_id if existing_session else None,
                    department_id=existing_session.department_id if existing_session else slot.department_id,
                    department_code=info["department_code"],
                    academic_year=existing_session.academic_year if existing_session else slot.academic_year,
                    semester=existing_session.semester if existing_session else slot.semester,
                    section=existing_session.section if existing_session else slot.section,
                    batch=existing_session.batch if existing_session else info["batch"],
                    subject_id=existing_session.subject_id if existing_session else slot.subject_id,
                    period_number=existing_session.period_number if existing_session else slot.period_number,
                    student_id=st.student_id,
                    register_no=st.register_no,
                    student_name=f"{st.first_name} {st.last_name or ''}".strip(),
                    status=entry.status if entry else None,
                    row_version=entry.row_version if entry else None,
                    period_attendance_id=entry.period_attendance_id if entry else None,
                )
            )

    if not any_saved:
        state = "Pending"
    elif total_saved < total_expected:
        state = "Partially uploaded"
    elif total_changes > 0:
        state = "Updated"
    else:
        state = "Uploaded"

    return jsonify(
        session_date=day.isoformat(),
        day_of_week=weekday,
        mode=mode,
        state=state,
        saved_count=total_saved,
        total=total_expected,
        correction_count=total_changes,
        sessions=sessions_out,
        rows=rows_out,
    )


def _validate_reason(data):
    reason = data.get("reason")
    if reason is None:
        return None
    if not isinstance(reason, str):
        raise PeriodAPIError("Reason must be a string.")
    reason = reason.strip()
    if len(reason) > 255:
        raise PeriodAPIError("Reason must be at most 255 characters.")
    return reason or None


def _build_locked_rosters(resolved):
    """Lock all authorized student rows in deterministic student_id ASC order."""
    roster_map = {}
    all_student_ids = set()
    for info in resolved:
        slot = info["slot"]
        students = _roster_for_slot(slot, info["batch"]).all()
        if not students:
            raise PeriodAPIError("No students found in this assigned class.", 404)
        ids = {s.student_id for s in students}
        roster_map[slot.timetable_id] = ids
        all_student_ids.update(ids)

    if all_student_ids:
        Student.query.filter(Student.student_id.in_(sorted(all_student_ids))).order_by(
            Student.student_id.asc()
        ).with_for_update().all()
    return roster_map


@period_attendance.post("/sheet")
def save_initial_sheet():
    staff_id = session["user_id"]
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise PeriodAPIError("A JSON object is required.")
    day, _, mode, resolved = _resolve_target_slots(data, staff_id)
    reason = _validate_reason(data)
    records = data.get("records")
    if not isinstance(records, list) or not records:
        raise PeriodAPIError("Attendance records are required.")

    info_by_tid = {info["slot"].timetable_id: info for info in resolved}
    roster_map = _build_locked_rosters(resolved)

    expected_pairs = {
        (tid, sid) for tid, sids in roster_map.items() for sid in sids
    }
    seen_pairs = set()
    validated = []
    for item in records:
        if not isinstance(item, dict):
            raise PeriodAPIError("Invalid attendance record.")
        tid = _positive_int(item.get("timetable_id"), "timetable_id") if item.get("timetable_id") is not None else (
            resolved[0]["slot"].timetable_id if len(resolved) == 1 else None
        )
        if tid is None or tid not in info_by_tid:
            raise PeriodAPIError("Record targets an unauthorized timetable period.", 403)
        sid = item.get("student_id")
        status = item.get("status")
        if type(sid) is not int or status not in VALID_STATUSES:
            raise PeriodAPIError("Invalid student ID or attendance status.")
        if sid not in roster_map[tid]:
            raise PeriodAPIError("One or more students do not belong to the selected class.", 403)
        pair = (tid, sid)
        if pair in seen_pairs:
            raise PeriodAPIError("Duplicate student/period record in request.")
        seen_pairs.add(pair)
        row_reason = _validate_reason(item) if "reason" in item else reason
        validated.append((tid, sid, status, row_reason))

    if seen_pairs != expected_pairs:
        raise PeriodAPIError("Provide attendance for every student in every target period.")

    # Reject if any target session already exists (either by occurrence or class/date/period).
    for info in resolved:
        slot = info["slot"]
        dup_occ = AttendanceSession.query.filter_by(
            session_date=day,
            timetable_id=slot.timetable_id,
            batch=info["batch"],
        ).with_for_update().first()
        dup_cls = AttendanceSession.query.filter_by(
            department_id=slot.department_id,
            academic_year=slot.academic_year,
            semester=slot.semester,
            section=slot.section,
            batch=info["batch"],
            session_date=day,
            period_number=slot.period_number,
        ).with_for_update().first()
        if dup_occ or dup_cls:
            raise PeriodAPIError(
                "Attendance session already exists for one or more selected periods. Use PATCH to update.",
                409,
            )

    now = _utc_now()
    batch_uuid = str(uuid.uuid4())
    session_by_tid = {}
    try:
        for info in resolved:
            slot = info["slot"]
            entry = AttendanceSession(
                session_date=day,
                timetable_id=slot.timetable_id,
                department_id=slot.department_id,
                academic_year=slot.academic_year,
                semester=slot.semester,
                section=slot.section,
                batch=info["batch"],
                subject_id=slot.subject_id,
                staff_id=slot.staff_id,
                period_number=slot.period_number,
                start_time=slot.start_time,
                end_time=slot.end_time,
                duration_minutes=info["duration_minutes"],
                subject_type=info["subject_type"],
                group_ref=info["group_ref"],
                session_ref=info["session_ref"],
                room_number=slot.room_number,
                is_combined=info["is_combined"],
                save_batch_id=batch_uuid,
                created_by=staff_id,
                created_at=now,
                updated_at=now,
            )
            db.session.add(entry)
            db.session.flush()
            session_by_tid[slot.timetable_id] = entry

        created_rows = []
        for tid, sid, status, row_reason in validated:
            sess = session_by_tid[tid]
            rec = PeriodAttendance(
                session_id=sess.session_id,
                student_id=sid,
                status=status,
                row_version=1,
                marked_by=staff_id,
                marked_at=now,
            )
            db.session.add(rec)
            db.session.flush()
            db.session.add(
                PeriodAttendanceChange(
                    period_attendance_id=rec.period_attendance_id,
                    session_id=sess.session_id,
                    change_type="Create",
                    previous_status=None,
                    new_status=status,
                    reason=row_reason,
                    save_batch_id=batch_uuid,
                    changed_by=staff_id,
                    changed_at=now,
                )
            )
            created_rows.append(rec)

        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(
            error="Attendance already exists for one or more selected periods. Reload and retry."
        ), 409
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Period attendance initial save failed")
        return jsonify(error="Period attendance was not saved."), 500

    return jsonify(
        message="Period attendance saved successfully.",
        save_batch_id=batch_uuid,
        saved_count=len(created_rows),
        sessions=[
            dict(
                session_id=s.session_id,
                timetable_id=s.timetable_id,
                subject_id=s.subject_id,
                period_number=s.period_number,
                duration_minutes=s.duration_minutes,
                department_id=s.department_id,
                section=s.section,
                batch=s.batch,
            )
            for s in session_by_tid.values()
        ],
    ), 201


@period_attendance.patch("/sheet")
def update_sheet():
    staff_id = session["user_id"]
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise PeriodAPIError("A JSON object is required.")
    day, _, _, resolved = _resolve_target_slots(data, staff_id)
    reason = _validate_reason(data)
    records = data.get("records")
    if not isinstance(records, list) or not records:
        raise PeriodAPIError("Attendance records are required.")

    info_by_tid = {info["slot"].timetable_id: info for info in resolved}
    roster_map = _build_locked_rosters(resolved)

    # Lock existing sessions in deterministic order.
    session_by_tid = {}
    for info in sorted(resolved, key=lambda i: (i["slot"].timetable_id, i["batch"])):
        slot = info["slot"]
        sess = (
            AttendanceSession.query.filter_by(
                session_date=day,
                timetable_id=slot.timetable_id,
                batch=info["batch"],
            )
            .with_for_update()
            .first()
        )
        if sess is not None:
            session_by_tid[slot.timetable_id] = sess

    if not session_by_tid:
        raise PeriodAPIError(
            "No existing period attendance session found. Use POST to upload initial attendance.",
            409,
        )

    # Lock all existing period_attendance rows for these sessions.
    existing_ids = [s.session_id for s in session_by_tid.values()]
    existing_rows = (
        PeriodAttendance.query.filter(PeriodAttendance.session_id.in_(existing_ids))
        .order_by(PeriodAttendance.period_attendance_id.asc())
        .with_for_update()
        .all()
    )
    row_map = {
        (r.session_id, r.student_id): r for r in existing_rows
    }

    seen_pairs = set()
    validated = []
    for item in records:
        if not isinstance(item, dict):
            raise PeriodAPIError("Invalid attendance record.")
        tid = _positive_int(item.get("timetable_id"), "timetable_id") if item.get("timetable_id") is not None else (
            resolved[0]["slot"].timetable_id if len(resolved) == 1 else None
        )
        if tid is None or tid not in info_by_tid:
            raise PeriodAPIError("Record targets an unauthorized timetable period.", 403)
        sid = item.get("student_id")
        status = item.get("status")
        if type(sid) is not int or status not in VALID_STATUSES:
            raise PeriodAPIError("Invalid student ID or attendance status.")
        if sid not in roster_map[tid]:
            raise PeriodAPIError("One or more students do not belong to the selected class.", 403)
        if "row_version" not in item:
            raise PeriodAPIError("row_version is required for every record.", 400)
        version = item.get("row_version")
        pair = (tid, sid)
        if pair in seen_pairs:
            raise PeriodAPIError("Duplicate student/period record in request.")
        seen_pairs.add(pair)

        sess = session_by_tid.get(tid)
        current = row_map.get((sess.session_id, sid)) if sess else None
        expected_version = current.row_version if current else None
        if version != expected_version:
            raise PeriodAPIError(
                "Attendance changed since you loaded it. Reload and try again.",
                409,
            )
        row_reason = _validate_reason(item) if "reason" in item else reason
        validated.append((tid, sid, status, current, row_reason))

    now = _utc_now()
    batch_uuid = str(uuid.uuid4())
    created_count = 0
    updated_count = 0
    touched_sessions = set()
    try:
        for tid, sid, status, current, row_reason in validated:
            sess = session_by_tid.get(tid)
            if sess is None:
                info = info_by_tid[tid]
                slot = info["slot"]
                sess = AttendanceSession(
                    session_date=day,
                    timetable_id=slot.timetable_id,
                    department_id=slot.department_id,
                    academic_year=slot.academic_year,
                    semester=slot.semester,
                    section=slot.section,
                    batch=info["batch"],
                    subject_id=slot.subject_id,
                    staff_id=slot.staff_id,
                    period_number=slot.period_number,
                    start_time=slot.start_time,
                    end_time=slot.end_time,
                    duration_minutes=info["duration_minutes"],
                    subject_type=info["subject_type"],
                    group_ref=info["group_ref"],
                    session_ref=info["session_ref"],
                    room_number=slot.room_number,
                    is_combined=info["is_combined"],
                    save_batch_id=batch_uuid,
                    created_by=staff_id,
                    created_at=now,
                    updated_at=now,
                )
                db.session.add(sess)
                db.session.flush()
                session_by_tid[tid] = sess

            if current is None:
                rec = PeriodAttendance(
                    session_id=sess.session_id,
                    student_id=sid,
                    status=status,
                    row_version=1,
                    marked_by=staff_id,
                    marked_at=now,
                )
                db.session.add(rec)
                db.session.flush()
                db.session.add(
                    PeriodAttendanceChange(
                        period_attendance_id=rec.period_attendance_id,
                        session_id=sess.session_id,
                        change_type="Create",
                        previous_status=None,
                        new_status=status,
                        reason=row_reason,
                        save_batch_id=batch_uuid,
                        changed_by=staff_id,
                        changed_at=now,
                    )
                )
                created_count += 1
                touched_sessions.add(sess)
            elif current.status != status:
                previous = current.status
                current.status = status
                current.row_version += 1
                current.updated_by = staff_id
                current.updated_at = now
                db.session.add(
                    PeriodAttendanceChange(
                        period_attendance_id=current.period_attendance_id,
                        session_id=sess.session_id,
                        change_type="Update",
                        previous_status=previous,
                        new_status=status,
                        reason=row_reason,
                        save_batch_id=batch_uuid,
                        changed_by=staff_id,
                        changed_at=now,
                    )
                )
                updated_count += 1
                touched_sessions.add(sess)

        for sess in touched_sessions:
            sess.updated_at = now

        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(
            error="Attendance changed concurrently. Reload and try again."
        ), 409
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Period attendance update failed")
        return jsonify(error="Period attendance update failed."), 500

    changed = created_count + updated_count
    message = (
        "Period attendance updated successfully."
        if changed
        else "No period attendance changes to save."
    )
    return jsonify(
        message=message,
        save_batch_id=batch_uuid,
        created_count=created_count,
        updated_count=updated_count,
        changed_count=changed,
    ), 200


@period_attendance.get("/history")
def get_history():
    return jsonify(period_history_report(request.args))


def period_history_report(data):
    """Return period-wise attendance history strictly from immutable session snapshots."""
    staff_id = session["user_id"]
    dept_id = _positive_int(data.get("department_id"), "department_id")
    year = _positive_int(data.get("academic_year"), "academic_year")
    section = data.get("section", "")
    batch = data.get("batch", "")
    if (
        not isinstance(section, str) or not section.strip() or len(section) > 10
        or not isinstance(batch, str) or not batch.strip() or len(batch) > 20
    ):
        raise PeriodAPIError("Select a valid class and batch.")
    section, batch = section.strip(), batch.strip()

    subject_id_raw = data.get("subject_id")
    subject_id = _positive_int(subject_id_raw, "subject_id") if subject_id_raw not in (None, "") else None
    key = (dept_id, year, section, batch)

    if subject_id is not None:
        subject = Subject.query.filter_by(subject_id=subject_id, staff_id=staff_id).first()
        if not subject:
            raise PeriodAPIError("Subject not assigned to you.", 403)
        allowed = {
            (c.department_id, c.academic_year, c.section, c.batch)
            for c in teaching_classes(subject, require_schedule=False)
        }
        if key not in allowed:
            raise PeriodAPIError("Class is not assigned to you.", 403)
    else:
        allowed = {
            (c.department_id, c.academic_year, c.section, c.batch)
            for c in _advisor_classes(staff_id)
        }
        if key not in allowed:
            raise PeriodAPIError("Class is not assigned to you.", 403)

    ranged = "start_date" in data or "end_date" in data
    start = _parse_date(data.get("start_date"), "start_date", forbid_future=False) if ranged else None
    end = _parse_date(data.get("end_date"), "end_date", forbid_future=False) if ranged else None
    if ranged and (end < start or (end - start).days >= 93):
        raise PeriodAPIError("Select a date range of 1 to 93 days.")

    search = data.get("search", "").strip()
    if len(search) > 100:
        raise PeriodAPIError("Student search must be at most 100 characters.")

    roster_q = Student.query.filter_by(
        department_id=dept_id, year=year, section=section, batch=batch
    )
    if subject_id is not None:
        roster_q = roster_q.filter_by(semester=subject.semester)
    students = roster_q.order_by(Student.register_no.asc(), Student.student_id.asc()).all()
    if not students:
        raise PeriodAPIError("No students in this class.", 404)
    if search:
        term = search.casefold()
        students = [
            s for s in students
            if term in (s.register_no or "").casefold()
            or term in f"{s.first_name} {s.last_name or ''}".casefold()
        ]
    by_student_id = {s.student_id: s for s in students}

    sess_q = AttendanceSession.query.filter_by(
        department_id=dept_id,
        academic_year=year,
        section=section,
        batch=batch,
    )
    if subject_id is not None:
        sess_q = sess_q.filter_by(subject_id=subject_id)
    if ranged:
        sess_q = sess_q.filter(
            AttendanceSession.session_date >= start,
            AttendanceSession.session_date <= end,
        )
    sessions = sess_q.order_by(
        AttendanceSession.session_date.asc(),
        AttendanceSession.period_number.asc(),
        AttendanceSession.session_id.asc(),
    ).all()

    sess_ids = [s.session_id for s in sessions]
    subj_ids = list({s.subject_id for s in sessions})
    subjects = {
        s.subject_id: s
        for s in Subject.query.filter(Subject.subject_id.in_(subj_ids)).all()
    } if subj_ids else {}
    entries = (
        PeriodAttendance.query.filter(
            PeriodAttendance.session_id.in_(sess_ids),
            PeriodAttendance.student_id.in_(by_student_id),
        ).all()
        if sess_ids and by_student_id
        else []
    )
    correction_count = (
        PeriodAttendanceChange.query.filter(
            PeriodAttendanceChange.session_id.in_(sess_ids),
            PeriodAttendanceChange.change_type == "Update",
        ).count()
        if sess_ids
        else 0
    )

    sess_by_id = {s.session_id: s for s in sessions}
    records_out = []
    by_student_records = defaultdict(list)
    by_session_counts = defaultdict(lambda: dict(recorded=0, present=0, absent=0, od=0))
    for e in entries:
        sess = sess_by_id[e.session_id]
        st = by_student_id[e.student_id]
        subj = subjects.get(sess.subject_id)
        item = dict(
            period_attendance_id=e.period_attendance_id,
            session_id=sess.session_id,
            session_date=sess.session_date.isoformat(),
            period_number=sess.period_number,
            start_time=sess.start_time.strftime("%H:%M"),
            end_time=sess.end_time.strftime("%H:%M"),
            duration_minutes=sess.duration_minutes,
            subject_id=sess.subject_id,
            subject_name=subj.subject_name if subj else "",
            subject_code=subj.subject_code if subj else "",
            subject_type=sess.subject_type,
            group_ref=sess.group_ref,
            session_ref=sess.session_ref,
            is_combined=bool(sess.is_combined),
            room_number=sess.room_number,
            student_id=st.student_id,
            register_no=st.register_no,
            student_name=f"{st.first_name} {st.last_name or ''}".strip(),
            status=e.status,
            row_version=e.row_version,
        )
        records_out.append(item)
        by_student_records[st.student_id].append(item)
        sc = by_session_counts[sess.session_id]
        sc["recorded"] += 1
        sc[e.status.lower()] += 1

    sessions_out = [
        dict(
            session_id=s.session_id,
            timetable_id=s.timetable_id,
            session_date=s.session_date.isoformat(),
            period_number=s.period_number,
            start_time=s.start_time.strftime("%H:%M"),
            end_time=s.end_time.strftime("%H:%M"),
            duration_minutes=s.duration_minutes,
            subject_id=s.subject_id,
            subject_name=subjects[s.subject_id].subject_name if s.subject_id in subjects else "",
            subject_code=subjects[s.subject_id].subject_code if s.subject_id in subjects else "",
            subject_type=s.subject_type,
            group_ref=s.group_ref,
            session_ref=s.session_ref,
            is_combined=bool(s.is_combined),
            room_number=s.room_number,
            **by_session_counts[s.session_id],
        )
        for s in sessions
    ]
    students_out = [
        dict(
            student_id=st.student_id,
            register_no=st.register_no,
            student_name=f"{st.first_name} {st.last_name or ''}".strip(),
            **_period_totals(by_student_records[st.student_id]),
        )
        for st in students
    ]
    return dict(
        start_date=start.isoformat() if ranged else (sessions[0].session_date.isoformat() if sessions else None),
        end_date=end.isoformat() if ranged else (sessions[-1].session_date.isoformat() if sessions else None),
        correction_count=correction_count,
        sessions=sessions_out,
        students=students_out,
        records=records_out,
        note=(
            "Period-wise attendance only. Legacy daily subject records are excluded "
            "from period/hour totals. OD is counted separately."
        ),
    )


@period_attendance.get("/sessions/<int:session_id>/changes")
def get_session_changes(session_id):
    staff_id = session["user_id"]
    sess = db.session.get(AttendanceSession, session_id)
    if sess is None:
        raise PeriodAPIError("Attendance session not found.", 404)

    subject = db.session.get(Subject, sess.subject_id)
    advisor_keys = {
        (c.department_id, c.academic_year, c.section, c.batch)
        for c in _advisor_classes(staff_id)
    }
    is_advisor = (sess.department_id, sess.academic_year, sess.section, sess.batch) in advisor_keys
    if sess.staff_id != staff_id and (not subject or subject.staff_id != staff_id) and not is_advisor:
        raise PeriodAPIError("You are not authorized to view this session's audit log.", 403)

    changes = (
        PeriodAttendanceChange.query.filter_by(session_id=session_id)
        .order_by(PeriodAttendanceChange.change_id.asc())
        .all()
    )
    pa_ids = list({c.period_attendance_id for c in changes})
    pa_map = {
        r.period_attendance_id: r
        for r in PeriodAttendance.query.filter(PeriodAttendance.period_attendance_id.in_(pa_ids)).all()
    } if pa_ids else {}
    student_ids = list({r.student_id for r in pa_map.values()})
    student_map = {
        st.student_id: st
        for st in Student.query.filter(Student.student_id.in_(student_ids)).all()
    } if student_ids else {}
    staff_ids = list({c.changed_by for c in changes if c.changed_by is not None})
    staff_map = {
        sf.staff_id: sf.staff_name
        for sf in Staff.query.filter(Staff.staff_id.in_(staff_ids)).all()
    } if staff_ids else {}

    return jsonify(
        session_id=sess.session_id,
        session_date=sess.session_date.isoformat(),
        period_number=sess.period_number,
        duration_minutes=sess.duration_minutes,
        subject_type=sess.subject_type,
        changes=[
            dict(
                change_id=c.change_id,
                period_attendance_id=c.period_attendance_id,
                session_id=c.session_id,
                student_id=pa_map[c.period_attendance_id].student_id if c.period_attendance_id in pa_map else None,
                register_no=(
                    student_map[pa_map[c.period_attendance_id].student_id].register_no
                    if c.period_attendance_id in pa_map and pa_map[c.period_attendance_id].student_id in student_map
                    else None
                ),
                change_type=c.change_type,
                previous_status=c.previous_status,
                new_status=c.new_status,
                reason=c.reason,
                save_batch_id=c.save_batch_id,
                changed_by=c.changed_by,
                changed_by_name=staff_map.get(c.changed_by),
                changed_at=c.changed_at.isoformat(sep=" "),
            )
            for c in changes
        ],
    )


@student_period_attendance.get("")
def get_student_period_attendance():
    """Read-only student view of period-wise attendance (never mixes legacy daily rows)."""
    student_id = session["user_id"]
    rows = (
        db.session.query(PeriodAttendance, AttendanceSession)
        .join(AttendanceSession, PeriodAttendance.session_id == AttendanceSession.session_id)
        .filter(PeriodAttendance.student_id == student_id)
        .order_by(
            AttendanceSession.session_date.desc(),
            AttendanceSession.period_number.desc(),
            PeriodAttendance.period_attendance_id.desc(),
        )
        .all()
    )
    subject_ids = list({sess.subject_id for _, sess in rows})
    subjects = {
        s.subject_id: s
        for s in Subject.query.filter(Subject.subject_id.in_(subject_ids)).all()
    } if subject_ids else {}

    records = []
    by_subject = defaultdict(list)
    for rec, sess in rows:
        subj = subjects.get(sess.subject_id)
        item = dict(
            period_attendance_id=rec.period_attendance_id,
            session_id=sess.session_id,
            session_date=sess.session_date.isoformat(),
            period_number=sess.period_number,
            start_time=sess.start_time.strftime("%H:%M"),
            end_time=sess.end_time.strftime("%H:%M"),
            duration_minutes=sess.duration_minutes,
            subject_id=sess.subject_id,
            subject_name=subj.subject_name if subj else "",
            subject_code=subj.subject_code if subj else "",
            subject_type=sess.subject_type,
            is_combined=bool(sess.is_combined),
            room_number=sess.room_number,
            status=rec.status,
        )
        records.append(item)
        by_subject[sess.subject_id].append(item)

    overall_totals = _period_totals(records)
    overall_totals["percentage"] = overall_totals["period_percentage"] or 0

    subjects_out = []
    for sid, items in by_subject.items():
        subj = subjects.get(sid)
        totals = _period_totals(items)
        totals["percentage"] = totals["period_percentage"] or 0
        subjects_out.append(
            dict(
                subject_id=sid,
                subject_name=subj.subject_name if subj else "",
                subject_code=subj.subject_code if subj else "",
                subject_type=items[0]["subject_type"],
                **totals,
            )
        )
    subjects_out.sort(key=lambda s: s["subject_name"])

    return jsonify(
        summary=overall_totals,
        subjects=subjects_out,
        records=records,
        note=(
            "Period-wise attendance only. Overall day-wise and legacy daily subject "
            "attendance are reported separately via /api/attendance."
        ),
    )


@period_attendance.get("/history/export")
def export_period_history():
    from routes.period_exports import period_download
    return period_download(period_history_report(request.args))


@period_attendance.get("/history/view")
def view_period_history():
    from routes.period_exports import build_period_workbook
    from routes.attendance_management import show_workbook
    wb, _ = build_period_workbook(period_history_report(request.args), editable=False)
    return show_workbook(wb, "Period attendance history", "period_attendance.export_period_history")


@period_attendance.get("/history/google")
def google_period_history():
    from routes.attendance_management import begin_google_export, RequestError
    try:
        return begin_google_export("period_history")
    except RequestError as exc:
        raise PeriodAPIError(exc.message, exc.code) from None
