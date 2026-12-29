"""Run with python -m unittest discover -s tests -p test_student_documents.py."""
import os
import runpy
import secrets
import sys
import unittest
from functools import partialmethod
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

from flask import session as request_session
from werkzeug.datastructures import FileStorage

from extensions import db
from models import ClassAdvisor, Department, Document, Staff, Student

ROOT = Path(__file__).resolve().parents[1]
PDF = b"%PDF-1.7\n%%EOF\n"
JPEG = b"\xff\xd8\xff\xe0test\xff\xd9"
PNG = b"\x89PNG\r\n\x1a\ntest"
STUDENT = "/api/documents"
FACULTY = "/api/faculty/documents"


def isolated_app(environment="production", debug="0"):
    # Load a private Config module before app.py initializes SQLAlchemy.
    with patch.dict(os.environ, SECRET_KEY=secrets.token_hex(32), MAX_UPLOAD_MB="10",
                    APP_ENV=environment, FLASK_DEBUG=debug), \
            patch.dict(sys.modules), patch("dotenv.load_dotenv"), patch.object(db, "create_all"):
        sys.modules.pop("config", None)
        from config import Config
        Config.SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        app = runpy.run_path(str(ROOT / "app.py"))["app"]
    app.testing = True
    return app


class StudentDocuments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = isolated_app()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app.instance_path = temp.name
        self.folder = Path(temp.name) / "student_documents"
        self.client = self.app.test_client()
        with self.app.app_context():
            engine = db.engine
            self.assertEqual(str(engine.url), "sqlite:///:memory:")
            self.addCleanup(engine.dispose)
            db.session.execute(db.text("PRAGMA foreign_keys=ON"))
            for model in (Department, Staff, Student, ClassAdvisor, Document):
                model.__table__.create(db.session.connection())
            for i in (1, 2):
                db.session.add(Department(department_id=i, department_name=str(i),
                                          department_code=str(i)))
            db.session.flush()
            for i in (10, 11):
                db.session.add(Staff(staff_id=i, staff_name=str(i), department_id=1,
                                     password_hash="unused"))
            db.session.flush()
            db.session.add(ClassAdvisor(staff_id=10, department_id=1, academic_year=2,
                                        section="A", batch="2025"))
            for i in range(1, 7):
                db.session.add(Student(student_id=i, register_no=str(i), first_name=str(i),
                                       password_hash="unused", department_id=2 if i == 3 else 1,
                                       year=3 if i == 4 else 2, section="B" if i == 5 else "A",
                                       batch="2024" if i == 6 else "2025"))
            db.session.commit()
        self.login("student", 1)

    def login(self, role, uid):
        with self.client.session_transaction() as session:
            session.clear()
            if role:
                session.update(user_role=role, user_id=uid, department_id=2 if uid == 3 else 1)

    def upload(self, name="test.pdf", content=PDF, omit=None):
        data = dict(document_name="Example", document_type="Other", student_id="2")
        if omit != "document_file":
            data["document_file"] = (BytesIO(content), name, "text/plain")
        data.pop(omit, None)
        response = self.client.post(STUDENT, data=data)
        response.request.input_stream.close()
        return response

    def empty(self):
        with self.app.app_context():
            self.assertEqual(Document.query.count(), 0)
        self.assertEqual(list(self.folder.glob("*")), [])

    def valid(self, ext, content):
        r = self.upload("../my file." + ext, content)
        self.assertEqual(r.status_code, 201)
        with self.app.app_context():
            doc = Document.query.one()
            self.assertEqual(doc.document_id, r.json["document_id"])
            self.assertEqual(doc.student_id, 1)
            self.assertEqual(doc.status, "Pending")
            self.assertEqual(doc.original_filename, "my_file." + ext)
            stem, suffix = doc.stored_filename.split(".")
            self.assertEqual(UUID(stem).version, 4)
            self.assertEqual(suffix, ext.lower())
            self.assertEqual((self.folder / doc.stored_filename).read_bytes(), content)

    test_pdf = partialmethod(valid, "pdf", PDF)
    test_jpg = partialmethod(valid, "jpg", JPEG)
    test_jpeg = partialmethod(valid, "jpeg", JPEG)
    test_png = partialmethod(valid, "png", PNG)

    def invalid(self, *args, **kwargs):
        r = self.upload(*args, **kwargs)
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.json["error"])
        self.empty()

    test_empty = partialmethod(invalid, "a.pdf", b"")
    test_text_pdf = partialmethod(invalid, "a.pdf", b"plain text")
    test_pdf_jpg = partialmethod(invalid, "a.jpg", PDF)
    test_png_pdf = partialmethod(invalid, "a.pdf", PNG)
    test_extension = partialmethod(invalid, "a.txt", PDF)
    test_missing_name = partialmethod(invalid, omit="document_name")
    test_missing_type = partialmethod(invalid, omit="document_type")
    test_missing_file = partialmethod(invalid, omit="document_file")

    def test_below_limit(self):
        self.valid("pdf", PDF.ljust(10 * 1024**2 - 4096, b" "))

    def test_above_limit(self):
        self.assertEqual(self.app.config["MAX_CONTENT_LENGTH"], 10 * 1024**2)
        r = self.upload(content=PDF + bytes(10 * 1024**2))
        self.assertEqual(r.status_code, 413)
        self.assertTrue(r.is_json)
        self.assertIn("10 MB", r.json["error"])
        self.assertIn("smaller", r.json["error"])
        self.empty()

    def forbidden_upload(self, role):
        self.login(role, 10)
        self.assertEqual(self.upload().status_code, 403)
        self.empty()

    test_guest_upload = partialmethod(forbidden_upload, None)
    test_faculty_upload = partialmethod(forbidden_upload, "faculty")

    def test_commit_failure(self):
        def fail():
            self.assertEqual(Document.query.count(), 1)
            self.assertEqual(next(self.folder.iterdir()).read_bytes(), PDF)
            raise RuntimeError("private marker")

        with patch.object(db.session, "commit", side_effect=fail) as commit, \
                patch.object(db.session, "rollback", wraps=db.session.rollback) as rollback, \
                self.assertLogs(self.app.logger, "ERROR") as logs:
            r = self.upload()
        commit.assert_called_once()
        rollback.assert_called_once()
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("private marker", r.get_data(as_text=True) + str(logs.output))
        self.assertIn("RuntimeError", str(logs.output))
        self.empty()

    def test_partial_write(self):
        def fail(stream, path):
            Path(path).write_bytes(b"partial")
            raise OSError("private marker")

        with patch.object(FileStorage, "save", fail), self.assertLogs(self.app.logger, "ERROR"):
            r = self.upload()
        self.assertEqual(r.status_code, 500)
        self.empty()

    def seed(self, uid=1):
        self.login("student", uid)
        r = self.upload()
        self.assertEqual(r.status_code, 201)
        return r.json["document_id"]

    def test_student_scope(self):
        other = self.seed(2)
        own = self.seed()
        self.assertEqual([d["document_id"] for d in self.client.get(STUDENT).json], [own])
        self.assertEqual(self.client.get(f"{STUDENT}/{other}/download").status_code, 404)
        self.check_file(f"{STUDENT}/{own}/download", "attachment")

    def check_file(self, url, disposition):
        with self.client.get(url) as r:
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.data, PDF)
            self.assertEqual(r.mimetype, "application/pdf")
            self.assertTrue(r.headers["Content-Disposition"].startswith(disposition))
            self.assertIn("test.pdf", r.headers["Content-Disposition"])

    def test_advisor_files(self):
        ids = [self.seed(i) for i in (1, 2)]
        self.login("faculty", 10)
        listing = self.client.get(FACULTY)
        self.assertEqual(listing.status_code, 200)
        self.assertCountEqual([d["document_id"] for d in listing.json], ids)
        self.check_file(f"{FACULTY}/{ids[0]}/view", "inline")
        self.check_file(f"{FACULTY}/{ids[1]}/download", "attachment")

    def review(self, status):
        doc = self.seed()
        self.login("faculty", 10)
        url = f"{FACULTY}/{doc}/review"
        self.assertEqual(self.client.post(url, json={"status": "Other"}).status_code, 400)
        self.assertEqual(self.client.post(url, json={"status": status}).status_code, 200)
        self.assertEqual(self.client.post(url, json={"status": status}).status_code, 409)
        self.login("student", 1)
        self.assertEqual(self.client.get(STUDENT).json[0]["status"], status)

    test_accept = partialmethod(review, "Accepted")
    test_reject = partialmethod(review, "Rejected")

    def test_missing_file_on_disk(self):
        doc = self.seed()
        next(self.folder.iterdir()).unlink()
        self.assertEqual(self.client.get(f"{STUDENT}/{doc}/download").status_code, 404)
        self.login("faculty", 10)
        for action in ("view", "download"):
            self.assertEqual(self.client.get(f"{FACULTY}/{doc}/{action}").status_code, 404)

    def malformed_review(self, body):
        doc = self.seed()
        self.login("faculty", 10)
        r = self.client.post(f"{FACULTY}/{doc}/review", data=body,
                             content_type="application/json")
        with self.app.app_context():
            self.assertEqual(db.session.get(Document, doc).status, "Pending")
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.json["error"])

    test_review_json_array = partialmethod(malformed_review, '["Accepted"]')
    test_review_string = partialmethod(malformed_review, '"Accepted"')
    test_review_number = partialmethod(malformed_review, "42")
    test_review_empty = partialmethod(malformed_review, "")
    test_review_missing = partialmethod(malformed_review, "{}")
    test_review_non_string = partialmethod(malformed_review, '{"status":["Accepted"]}')
    test_review_invalid = partialmethod(malformed_review, '{"status":"Verified"}')
    test_review_null = partialmethod(malformed_review, "null")

    def test_incomplete_assignment(self):
        doc = self.seed()
        self.login("faculty", 10)
        for field, value in (("batch", None), ("batch", " "), ("section", ""),
                             ("academic_year", 0)):
            with self.subTest(field=field, value=value), self.app.app_context():
                advisor = ClassAdvisor.query.one()
                original = getattr(advisor, field)
                setattr(advisor, field, value)
                db.session.commit()
                for path in ("", f"/{doc}/view", f"/{doc}/download"):
                    self.assertEqual(self.client.get(FACULTY + path).status_code, 403)
                r = self.client.post(f"{FACULTY}/{doc}/review", json={"status": "Accepted"})
                self.assertEqual(r.status_code, 403)
                self.assertEqual(db.session.get(Document, doc).status, "Pending")
                setattr(advisor, field, original)
                db.session.commit()

    def test_student_routes_require_student(self):
        doc = self.seed()
        for role in (None, "faculty"):
            self.login(role, 10)
            for url in (STUDENT, f"{STUDENT}/{doc}/download"):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_session_http_only(self):
        self.assertTrue(self.client.get_cookie(self.app.config["SESSION_COOKIE_NAME"]).http_only)

    def test_session_secure(self):
        self.assertTrue(self.client.get_cookie(self.app.config["SESSION_COOKIE_NAME"]).secure)

    def test_session_same_site(self):
        cookie = self.client.get_cookie(self.app.config["SESSION_COOKIE_NAME"])
        self.assertEqual(cookie.same_site, "Lax")

    def test_production_debug_disabled(self):
        self.assertFalse(isolated_app("production", "1").debug)

    def test_development_http(self):
        app = isolated_app("development")
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_role"] = "faculty"
        self.assertFalse(client.get_cookie(app.config["SESSION_COOKIE_NAME"]).secure)
        with client:
            response = client.get(STUDENT, base_url="http://localhost")
            self.assertEqual(response.status_code, 403)
            self.assertEqual(request_session["user_role"], "faculty")

    def denied(self, uid, role, actor, operation):
        doc = self.seed(uid)
        self.login(role, actor)
        url = f"{FACULTY}/{doc}/{operation}"
        scoped = role == "faculty" and actor == 10
        expected = 404 if scoped else 403
        if operation == "list":
            r = self.client.get(FACULTY)
            self.assertEqual(r.status_code, 200 if scoped else 403)
            if scoped:
                self.assertEqual(len(r.json), 0)
        elif operation == "review":
            r = self.client.post(url, json={"status": "Accepted"})
            with self.app.app_context():
                status = db.session.get(Document, doc).status
            self.assertEqual((r.status_code, status), (expected, "Pending"))
        else:
            with self.client.get(url) as r:
                self.assertEqual(r.status_code, expected)


# Independent cases so one authorization failure cannot hide another.
for label, uid, role, actor in [
    ("guest", 1, None, None), ("student", 1, "student", 2),
    ("admin", 1, "admin", 10),
    ("unassigned", 1, "faculty", 11), ("department", 3, "faculty", 10),
    ("year", 4, "faculty", 10), ("section", 5, "faculty", 10),
    ("batch", 6, "faculty", 10),
]:
    for operation in ("list", "view", "download", "review"):
        setattr(StudentDocuments, f"test_{label}_{operation}",
                partialmethod(StudentDocuments.denied, uid, role, actor, operation))
