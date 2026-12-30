"""Period attendance exports; all data comes from the authorized history query."""
from collections import defaultdict
from io import BytesIO

from flask import send_file
from openpyxl import Workbook
from openpyxl.styles import PatternFill
from openpyxl.utils import get_column_letter

from extensions import db
from models import PeriodAttendanceChange, Staff
from routes.attendance_management import RequestError, write_row, style_sheet

STATUS_COLORS = {"Present": "DCFCE7", "Absent": "FEE2E2", "OD": "FEF3C7"}
TYPES = ("Theory", "Lab", "Unclassified")


def authorized_period_report(selection):
    # Recheck authorization both before OAuth and on callback.
    from routes.period_attendance import period_history_report, PeriodAPIError, require_period_schema
    try:
        require_period_schema()
        return period_history_report(selection)
    except PeriodAPIError as exc:
        raise RequestError(exc.message, exc.code) from None


def _style(ws, widths):
    style_sheet(ws, 1, {get_column_letter(i): w for i, w in enumerate(widths, 1)})


def _classification(value):
    return value if value in ("Theory", "Lab") else "Unclassified"


def build_period_workbook(report, *, editable=True):
    """Long-form authoritative register, monthly matrices, duration-based summaries and audit."""
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    register = wb.create_sheet("Period Records")
    write_row(register, ["Date", "Period", "Start", "End", "Subject code", "Subject", "Type",
                         "Session ID", "Register number", "Student name", "Minutes", "Status", "Student ID"])
    records = sorted(report["records"], key=lambda r: (r["session_date"], r["period_number"],
                                                          r["session_id"], r["register_no"]))
    for r in records:
        write_row(register, [r["session_date"], r["period_number"], r["start_time"], r["end_time"],
                             r["subject_code"], r["subject_name"], _classification(r["subject_type"]),
                             r["session_id"], r["register_no"], r["student_name"], r["duration_minutes"], r["status"], r["student_id"]])
        register.cell(register.max_row, 12).fill = PatternFill("solid", fgColor=STATUS_COLORS[r["status"]])
    _style(register, [14, 10, 10, 10, 18, 32, 18, 14, 20, 30, 12, 14, 12])
    register.column_dimensions["M"].hidden = True
    if editable and records:
        from openpyxl.worksheet.datavalidation import DataValidation
        validation = DataValidation(type="list", formula1='"Present,Absent,OD"', allow_blank=False)
        validation.showErrorMessage = True
        validation.errorTitle = "Invalid attendance status"
        validation.error = "Choose Present, Absent or OD."
        register.add_data_validation(validation)
        validation.add(f"L2:L{register.max_row}")

    write_row(summary, ["Register number", "Student", "Type", "Recorded minutes", "Present minutes",
                        "Absent minutes", "OD minutes", "Attendance %", "Student ID"])
    grouped = defaultdict(list)
    for r in records:
        grouped[(r["student_id"], _classification(r["subject_type"]))].append(r)
    for student in report["students"]:
        for kind in TYPES:
            items = grouped[(student["student_id"], kind)]
            n = summary.max_row + 1
            mins = [sum(r["duration_minutes"] for r in items if r["status"] == status)
                    for status in ("Present", "Absent", "OD")]
            write_row(summary, [student["register_no"], student["student_name"], kind, sum(mins), *mins,
                                mins[0] / sum(mins) if sum(mins) else None, student["student_id"]])
            if editable and records:
                last = register.max_row
                # IDs/names remain literal cells. SUMIFS references them rather than interpolating text.
                base = f"'Period Records'!$K$2:$K${last},'Period Records'!$M$2:$M${last},$I{n},'Period Records'!$G$2:$G${last},$C{n}"
                for col, status in zip("EFG", ("Present", "Absent", "OD")):
                    summary[f"{col}{n}"] = f'=SUMIFS({base},\'Period Records\'!$L$2:$L${last},"{status}")'
                summary[f"D{n}"] = f"=SUM(E{n}:G{n})"
                summary[f"H{n}"] = f'=IF(D{n}=0,"",E{n}/D{n})'
            summary[f"H{n}"].number_format = "0.00%"
    _style(summary, [20, 30, 18, 20, 20, 20, 18, 18, 12])
    summary.column_dimensions["I"].hidden = True
    # Monthly matrices are snapshots, one column per stored session (not just date).
    sessions_by_month = defaultdict(list)
    for s in report["sessions"]:
        sessions_by_month[s["session_date"][:7]].append(s)
    lookup = {(r["student_id"], r["session_id"]): r["status"] for r in records}
    for month, sessions in sorted(sessions_by_month.items()):
        ws = wb.create_sheet(month)
        write_row(ws, ["Register number", "Student"] + [
            f'{s["session_date"]} · P{s["period_number"]} · {s["subject_code"]} · {s["duration_minutes"]} min'
            for s in sessions])
        for student in report["students"]:
            values = [lookup.get((student["student_id"], s["session_id"])) for s in sessions]
            write_row(ws, [student["register_no"], student["student_name"], *values])
            for i, value in enumerate(values, 3):
                if value in STATUS_COLORS:
                    ws.cell(ws.max_row, i).fill = PatternFill("solid", fgColor=STATUS_COLORS[value])
        _style(ws, [20, 30] + [42] * len(sessions))

    audit = wb.create_sheet("Correction history")
    write_row(audit, ["Date", "Period", "Register number", "Student", "Action", "Previous",
                      "New", "Reason", "Changed by", "Changed at (UTC)"])
    record_by_id = {r["period_attendance_id"]: r for r in records}
    changes = (PeriodAttendanceChange.query.filter(
        PeriodAttendanceChange.period_attendance_id.in_(record_by_id))
        .order_by(PeriodAttendanceChange.change_id).all()) if record_by_id else []
    staff_ids = {c.changed_by for c in changes if c.changed_by is not None}
    names = {s.staff_id: s.staff_name for s in Staff.query.filter(Staff.staff_id.in_(staff_ids)).all()} if staff_ids else {}
    for c in changes:
        r = record_by_id[c.period_attendance_id]
        write_row(audit, [r["session_date"], r["period_number"], r["register_no"], r["student_name"],
                          c.change_type, c.previous_status, c.new_status, c.reason, names.get(c.changed_by),
                          c.changed_at.isoformat(sep=" ")])
    _style(audit, [14, 10, 20, 30, 12, 14, 14, 38, 25, 24])
    notes = wb.create_sheet("Read me")
    write_row(notes, ["Period attendance scope", "Details"])
    for label, value in [
        ("From", report["start_date"]), ("To", report["end_date"]),
        ("Calculation", "Present minutes / recorded minutes; OD is separate and included in recorded minutes."),
        ("Missing marks", "Blank means not recorded, not absent."),
        ("Editable register", "Edit statuses in Period Records to recalculate Summary. Monthly tabs and audit are saved snapshots."),
        ("Legacy", "Daily attendance and historical daily subject marks are not included."),
        ("Synchronization", "Workbook edits do not update EduSphere."),
    ]:
        write_row(notes, [label, value])
    _style(notes, [24, 110])
    if not editable:
        # The HTML preview reads raw values, ignoring Excel formats and hidden columns.
        for (cell,) in summary.iter_rows(min_row=2, min_col=8, max_col=8):
            if cell.value is not None:
                cell.value = f"{cell.value:.2%}"
        summary.delete_cols(9)
        register.delete_cols(13)
    return wb, "period-attendance.xlsx"


def period_download(report):
    wb, name = build_period_workbook(report)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=name,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
