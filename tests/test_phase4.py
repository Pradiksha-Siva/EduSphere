"""Windows: python -B -m unittest discover -s tests -p test_phase4.py -v"""
import secrets
import unittest
from datetime import date, time, timedelta
from io import BytesIO

from werkzeug.security import generate_password_hash

from extensions import db
from models import (Admin, Assignment, ClassAdvisor, Department, Notes, Staff, Student,
                    Subject, Timetable)
from phase4_mysql import private_app

TASK = "/api/faculty/assignments"
SUBMIT = "/api/assignment-submissions"
RESET = "/api/admin/staff/1/reset-password"
PDF = b"%PDF-1.4\nSynthetic\n%%EOF"


def upload():
    return BytesIO(PDF), "sample.pdf"


def seed(app):
    secret = secrets.token_hex(20)
    with app.app_context():
        db.session.add(Department(department_id=1, department_name="Synthetic", department_code="D"))
        db.session.flush()

        def auth(key):
            return dict(email=key+"@example.invalid", password_hash=generate_password_hash(secret+key))

        db.session.add(Admin(admin_id=1, admin_name="Manager", **auth("a")))
        for n, key in enumerate("fu", 1):
            db.session.add(Staff(staff_id=n, staff_name="Teacher "+key, department_id=1, **auth(key)))
        for n, key in enumerate("sbc", 1):
            db.session.add(Student(student_id=n, first_name="Student "+key, register_no="REG"+key,
                                   department_id=1, year=2, semester=3, section="B" if key=="c" else "A",
                                   batch="2024" if key=="b" else "2025", **auth(key)))
        db.session.flush()
        db.session.add(ClassAdvisor(staff_id=1, department_id=1, academic_year=2,
                                    section="A", batch="2025"))
        db.session.add(Subject(subject_id=1, subject_name="TestCourse", subject_code="TC",
                               department_id=1, staff_id=1, semester=3))
        db.session.flush()
        db.session.add(Timetable(subject_id=1, staff_id=1, department_id=1, semester=3,
                                 academic_year=2, section="A", day_of_week="Monday",
                                 period_number=1, start_time=time(9), end_time=time(10)))
        db.session.add(Assignment(assignment_id=1, subject_id=1, staff_id=1, title="Legacy"))
        db.session.commit()
    return secret


class PhaseFour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = private_app()
        cls.app = server.__enter__()
        cls.addClassCleanup(server.__exit__, None, None, None)
        cls.secret = seed(cls.app)
        cls.task = dict(subject_id=1, academic_year=2, semester=3, section="A", batch="2025",
                        title="Exercise", description="Answer the questions",
                        due_date=(date.today()+timedelta(days=3)).isoformat())
        cls.users = {i: cls.app.test_client() for i in "sbcfuag"}
        for key in "sbcfua":
            r = cls.users[key].post("/login", data=dict(email=key+"@example.invalid",
                                                        password=cls.secret+key))
            if r.status_code != 302:
                raise RuntimeError("Synthetic login failed")

    def call(self, key, method, url, status=200, **kwargs):
        response = self.users[key].open(url, method=method, **kwargs)
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, status, (key, method, url))
        self.assertNotIn(b"password_hash", response.data)
        return response

    def test_admin(self):
        for path in ("accounts", "students", "staff", "departments", "staff/1", "students/1"):
            url = "/api/admin/"+path
            for key in "sfg":
                self.call(key, "GET", url, 403)
            self.assertTrue(self.call("a", "GET", url).json)
        self.call("a", "GET", "/api/admin/students/999", 404)
        self.call("a", "GET", "/api/admin/staff/999", 404)

    def test_account_changes(self):
        path = "/api/admin/students/1"
        for key in "sfg":
            self.call(key, "PATCH", path, 403, json={"first_name":"Changed"})
        for body in ({"role":"admin"}, {"email":"bad"}, {"phone":"abc"}, {}, []):
            self.call("a", "PATCH", path, 400, json=body)
        self.call("a", "PATCH", path, 409, json={"email":"f@example.invalid"})
        for target in (path, "/api/admin/staff/2"):
            self.call("a", "PATCH", target, json={"phone":"1234567890"})
            self.assertEqual(self.call("a", "GET", target).json["phone"], "1234567890")

    def test_staff_reset(self):
        new = secrets.token_hex(20)
        for key in "sfg":
            self.call(key, "POST", RESET, 403, json=dict(new_password=new))
        self.call("a", "POST", RESET, 400, json=dict(new_password="short"))
        self.call("a", "POST", RESET, 400, json=dict(new_password=new, staff_id=2))
        self.call("a", "POST", RESET.replace("/1/", "/999/"), 404, json=dict(new_password=new))
        self.call("a", "POST", RESET, json=dict(new_password=new))
        for key, password, expected in [("f", self.secret+"f", 200), ("f", new, 302),
                                        ("u", new, 200), ("u", self.secret+"u", 302)]:
            response = self.app.test_client().post("/login", data=dict(
                email=key+"@example.invalid", password=password))
            self.assertEqual(response.status_code, expected)

    def test_assignment_validation(self):
        classes = "/api/faculty/assignment-classes/1"
        self.assertEqual(self.call("f", "GET", classes).json, [
            dict(academic_year=2, semester=3, section="A", batch="2025")])
        self.call("u", "GET", classes, 403)
        self.call("s", "GET", classes, 403)
        for key in "saug":
            self.call(key, "POST", TASK, 403, json=self.task)
        for change in ({"batch":"2024"}, {"section":"B"}, {"subject_id":999}, {"semester":4}):
            self.call("f", "POST", TASK, 403, json=dict(self.task, **change))
        for change in ({"title":" "}, {"title":"X"*201}, {"description":""},
                       {"due_date":"2001-01-01"}, {"semester":True}, {"academic_year":None},
                       {"due_date":"bad"}, {"description":123}, {"batch":""}):
            self.call("f", "POST", TASK, 400, json=dict(self.task, **change))
        self.call("f", "POST", TASK, 400, data=dict(self.task, assignment_file=(BytesIO(PDF),"bad.exe")))

    def test_assignment_access(self):
        r = self.call("f", "POST", TASK, 201, data=dict(self.task, assignment_file=upload()))
        aid = r.json["assignment_id"]
        url = f"/api/assignments/{aid}/download"
        for key in "sbc":
            ids = [x["assignment_id"] for x in self.call(key, "GET", "/api/assignments").json]
            self.assertNotIn(1, ids)
            self.assertEqual(aid in ids, key=="s")
            self.call(key, "POST", SUBMIT, 404, data=dict(assignment_id=1, submission_file=upload()))
            self.call(key, "POST", SUBMIT, 201 if key=="s" else 404,
                      data=dict(assignment_id=aid, submission_file=upload()))
        for key in "sf":
            self.assertEqual(self.call(key, "GET", url).data, PDF)
        for key in "bcu":
            self.call(key, "GET", url, 404)
        self.assertTrue(self.call("s", "GET", SUBMIT).json)
        self.assertTrue(self.call("f", "GET", "/api/faculty/assignment-submissions").json)
        self.assertFalse(self.call("u", "GET", "/api/faculty/assignment-submissions").json)

    def test_same_teacher_multiple_targets(self):
        # Every student now takes the same subject with the same teacher.
        # Only the selected class may see or submit this particular assignment.
        with self.app.app_context():
            extras = [ClassAdvisor(staff_id=1, department_id=1, academic_year=2,
                                   section=section, batch=batch)
                      for section, batch in [("B", "2025"), ("A", "2024")]]
            extras.append(Timetable(subject_id=1, staff_id=1, department_id=1, semester=3,
                                    academic_year=2, section="B", day_of_week="Tuesday",
                                    period_number=1, start_time=time(9), end_time=time(10)))
            db.session.add_all(extras)
            db.session.commit()
            keys = [(type(row), db.inspect(row).identity[0]) for row in extras]
        try:
            for owner, change in [("s", {}), ("b", {"batch":"2024"}), ("c", {"section":"B"})]:
                result = self.call("f", "POST", TASK, 201, json=dict(self.task, **change))
                aid = result.json["assignment_id"]
                for key in "sbc":
                    ids = [row["assignment_id"] for row in self.call(key, "GET", "/api/assignments").json]
                    self.assertEqual(aid in ids, key == owner)
                    self.assertNotIn(1, ids)
                    if key != owner:
                        self.call(key, "POST", SUBMIT, 404, data=dict(
                            assignment_id=aid, submission_file=upload()))
        finally:
            with self.app.app_context():
                for model, pk in keys:
                    db.session.delete(db.session.get(model, pk))
                db.session.commit()

    def test_notes(self):
        for key, status in (("s",403), ("u",403), ("f",201)):
            response = self.call(key, "POST", "/api/faculty/notes", status,
                                 data=dict(subject_id=1, title="Lesson", file=upload()))
        nid = response.json["note_id"]
        path = f"/api/notes/{nid}/download"
        self.assertEqual(self.call("s", "GET", "/api/notes").json[0]["file_url"], path)
        for key in "sf":
            self.assertEqual(self.call(key, "GET", path).data, PDF)
        for key in "bcu":
            self.call(key, "GET", path, 404)
        for key in "bc":
            self.assertEqual(self.call(key, "GET", "/api/notes").json, [])
        self.call("g", "GET", path, 403)
        self.call("s", "GET", "/api/notes/999/download", 404)
        for filename in ("../outside.pdf", r"..\outside.pdf", "0"*32+".pdf"):
            with self.app.app_context():
                db.session.get(Notes, nid).file_url = filename
                db.session.commit()
            self.call("s", "GET", path, 404)

    def test_profiles(self):
        for n, key in enumerate("sbc", 1):
            self.assertEqual(self.call(key, "GET", "/api/student/profile").json["student_id"], n)
        self.call("s", "GET", "/api/student/profile?student_id=2", 403)
        self.call("s", "GET", "/api/faculty/students/2", 403)
        self.call("f", "GET", "/api/student/profile", 403)
        self.call("u", "GET", "/api/faculty/students/1", 404)
        self.assertNotIn("email", self.call("f", "GET", "/api/faculty/students/1").json)
        for n in (2,3,999):
            self.call("f", "GET", f"/api/faculty/students/{n}", 404)
