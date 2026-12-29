"""Account CLI regression checks with synthetic credentials and SQLite only."""

import getpass
import io
import os
import runpy
import secrets
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, inspect
from sqlalchemy.pool import StaticPool
from werkzeug.security import check_password_hash

import account_utils
import create_test_user
import reset_staff_password
from models import Admin, Department, Staff, Student


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.secret = secrets.token_urlsafe(24)
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.enterContext(redirect_stderr(self.output))
        self.prompt = self.enterContext(patch("getpass.getpass", return_value=self.secret))
        self.enterContext(patch("create_test_user.load_dotenv"))
        self.enterContext(patch("reset_staff_password.load_dotenv"))
        self.enterContext(patch.dict(os.environ, APP_ENV="test"))
        config = SimpleNamespace(SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
        self.enterContext(patch.dict(sys.modules, config=SimpleNamespace(Config=config)))

    def tearDown(self):
        self.assertFalse(self.secret in self.output.getvalue())

    def database(self):
        engine = create_engine("sqlite:///:memory:", poolclass=StaticPool)
        self.addCleanup(engine.dispose)
        for model in (Department, Student, Staff):
            model.__table__.create(engine)
        self.enterContext(patch("sqlalchemy.create_engine", return_value=engine))
        return self.enterContext(patch.object(engine, "dispose"))

    def test_imports_are_inert(self):
        with patch("builtins.input") as ask, patch("sqlalchemy.create_engine") as connect:
            for name in ("account_utils", "generate_password_hash", "create_test_user",
                         "reset_staff_password"):
                runpy.run_module(name, run_name="import_check")
            ask.assert_not_called()
            self.prompt.assert_not_called()
            connect.assert_not_called()
            self.assertFalse(self.output.getvalue())

    def test_hash_compatibility(self):
        runpy.run_module("generate_password_hash", run_name="__main__")
        encoded = self.output.getvalue().strip()
        self.assertTrue(check_password_hash(encoded, self.secret))
        for model in (Admin, Staff, Student):
            self.assertLessEqual(len(encoded), model.password_hash.type.length)
        self.assertEqual(self.prompt.call_count, 2)

    def test_no_terminal_hash(self):
        with patch.object(self.output, "isatty", return_value=True):
            self.assertRaises(SystemExit, account_utils.export_hash)
        self.prompt.assert_not_called()

    def test_invalid_or_visible_password(self):
        for inputs in ([" "], [self.secret, ""], [getpass.GetPassWarning()]):
            self.prompt.side_effect = inputs
            self.assertRaises(SystemExit, account_utils.prompt_hash)

    def test_environment_gate(self):
        with patch("sqlalchemy.create_engine") as connect:
            for value in ("production", "", "unknown"):
                os.environ["APP_ENV"] = value
                self.assertRaises(SystemExit, create_test_user.main)
            self.prompt.assert_not_called()
            connect.assert_not_called()

    def test_synthetic_student(self):
        for environment in ("development", "test"):
            with self.subTest(environment=environment):
                os.environ["APP_ENV"] = environment
                disposed = self.database()
                create_test_user.main()
                disposed.assert_called_once()
                self.assertRaises(SystemExit, create_test_user.main)
                with account_utils.account_session() as session:
                    student = session.query(Student).one()
                    self.assertTrue(student.email.endswith(".invalid"))
                    self.assertIsNone(student.phone)
                    self.assertTrue(check_password_hash(student.password_hash, self.secret))

    def test_staff_reset(self):
        self.database()
        self.assertEqual(inspect(Staff).primary_key[0].key, "staff_id")
        with account_utils.account_session() as session:
            session.add_all(Staff(staff_id=i, staff_name="Synthetic", password_hash="!")
                            for i in (1, 2))
            session.commit()
        for inputs in (["0"], ["99"], ["2", "cancel"]):
            with patch("builtins.input", side_effect=inputs):
                self.assertRaises(SystemExit, reset_staff_password.main)
        self.prompt.assert_not_called()
        with patch("builtins.input", side_effect=["2", "RESET"]):
            reset_staff_password.main()
        with account_utils.account_session() as session:
            self.assertTrue(session.get(Staff, 1).password_hash == "!")
            self.assertTrue(check_password_hash(session.get(Staff, 2).password_hash, self.secret))
