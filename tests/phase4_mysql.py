"""Start a new private Windows MySQL 8 server. Never use a configured server."""
import os
from pathlib import Path
import re
import runpy
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from unittest.mock import patch

import pymysql

from extensions import db

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def private_app():
    exe = shutil.which("mysqld")
    if os.name != "nt" or not exe:
        raise RuntimeError("Requires Windows MySQL 8 and netstat")
    schema = (ROOT / "edusphere_schema.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in re.sub(r"(?m)^--.*", "", schema).split(";") if s.strip()]
    if len(statements) != 18 or not all(s.startswith("CREATE TABLE ") for s in statements):
        raise RuntimeError("Expected only the 18 table definitions")
    with tempfile.TemporaryDirectory(prefix="EduSphere-phase4-") as temp:
        base = Path(temp).resolve()
        data = base / "data"
        args = [exe, "--no-defaults", "--basedir=" + Path(exe).parents[1].as_posix(),
                "--datadir=" + data.as_posix(), "--secure-file-priv=NULL", "--skip-log-bin",
                "--console"]
        subprocess.run(args + ["--initialize-insecure"], cwd=base, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        pw = secrets.token_hex(24)
        init = base / "bootstrap.txt"
        init.write_text(
            f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{secrets.token_hex(32)}';\n"
            f"CREATE USER 'test_app'@'127.0.0.1' IDENTIFIED BY '{pw}';\n"
            "GRANT CREATE,REFERENCES,INDEX,SELECT,INSERT,UPDATE,DELETE,SHUTDOWN "
            "ON *.* TO 'test_app'@'127.0.0.1';\n", encoding="ascii")
        log = base / "startup.log"
        with log.open("wb") as output:
            server = subprocess.Popen(args + [
                "--no-monitor", "--mysqlx=OFF", "--skip-name-resolve",
                "--bind-address=127.0.0.1", f"--port={port}", "--init-file=" + init.as_posix()
            ], cwd=base, stdout=output, stderr=output)
        control = None
        raw_connect = pymysql.connect
        name = "edusphere_test"

        def connect(*args, **kw):
            if args or kw.get("host") != "127.0.0.1" or kw.get("port") != port:
                raise RuntimeError("Unexpected database endpoint")
            if kw.get("database", kw.get("db", name)) != name:
                raise RuntimeError("Unexpected database name")
            listeners = subprocess.check_output(["netstat", "-ano", "-p", "tcp"]).splitlines()
            if server.poll() is not None or not any(
                len(parts) == 5 and parts[1] == f"127.0.0.1:{port}".encode()
                and parts[-1] == str(server.pid).encode()
                for parts in map(bytes.split, listeners)
            ):
                raise RuntimeError("Database process does not own listener")
            conn = raw_connect(**kw, ssl={"check_hostname": False})
            with conn.cursor() as cursor:
                cursor.execute("SELECT @@datadir, @@foreign_key_checks")
                actual, checks = cursor.fetchone()
                if not checks or not data.samefile(actual):
                    conn.close()
                    raise RuntimeError("Unexpected data directory or constraints")
            return conn

        try:
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError("Isolated server failed to start")
                if b"ready for connections" in log.read_bytes():
                    break
                time.sleep(0.5)
            else:
                raise TimeoutError("MySQL startup")
            init.unlink()
            control = connect(host="127.0.0.1", port=port, user="test_app", password=pw,
                              autocommit=True)
            with control.cursor() as cursor:
                cursor.execute("SHOW DATABASES")
                if (name,) in cursor.fetchall():
                    raise RuntimeError("STOP: test database already exists")
                cursor.execute("CREATE DATABASE edusphere_test")
                control.select_db(name)
                for statement in statements:
                    cursor.execute(statement)
                cursor.execute("SHOW TABLES")
                if len(cursor.fetchall()) != 18:
                    raise RuntimeError("Unexpected schema")
            with patch.dict(os.environ, DB_HOST="127.0.0.1", DB_PORT=str(port), DB_NAME=name,
                            DB_USER="test_app", DB_PASSWORD=pw, SECRET_KEY=secrets.token_hex(32),
                            MAX_UPLOAD_MB="10", APP_ENV="development", FLASK_DEBUG="0"), \
                    patch.dict(sys.modules), patch("dotenv.load_dotenv"), \
                    patch.object(db, "create_all"), patch.object(pymysql, "connect", connect):
                sys.modules.pop("config", None)
                app = runpy.run_path(str(ROOT / "app.py"))["app"]
                app.instance_path = str(base / "uploads")
                app.testing = True
                try:
                    yield app
                finally:
                    with app.app_context():
                        db.session.remove()
                        db.engine.dispose()
        finally:
            if control:
                try:
                    with control.cursor() as cursor:
                        cursor.execute("SHUTDOWN")
                except pymysql.Error:
                    pass
                control.close()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.terminate()
                server.wait()
