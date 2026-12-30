"""Regression tests for shared-session display and active subject selection."""
import unittest
from datetime import time
from types import SimpleNamespace as N
from routes.academic_plan_ui import serialize_timetable, active_attendance_subjects
from extensions import db
from models import Department, Staff, Student, Subject, ClassAdvisor, Timetable
from test_student_documents import isolated_app

class AcademicPlanDisplay(unittest.TestCase):
    def row(self, id, dept, section, subject_id, staff_id=9):
        return N(timetable_id=id, department_id=dept, academic_year=1, semester=2,
                 section=section, subject_id=subject_id, staff_id=staff_id,
                 day_of_week='Monday', period_number=1, start_time=time(9), end_time=time(10),
                 subject=N(subject_name='Math'), staff=N(staff_name='Teacher'),room_number=None)

    def test_combine_explicit_theory_only(self):
        entries=[self.row(1,1,'A',10),self.row(2,1,'B',10),self.row(3,2,'A',11)]
        kinds={10:{'subject_type':'Theory'},11:{'subject_type':'Theory'}}
        out=serialize_timetable(entries,kinds,{1:'S1',2:'S1',3:'S1'},{1:'AIDS',2:'AIML'},combine=True)
        self.assertEqual(len(out),1)
        self.assertEqual(len(out[0]['classes']),3)
        self.assertTrue(out[0]['combined'])
        self.assertEqual(out[0]['start_time'],'09:00')
        self.assertEqual(len(serialize_timetable(entries,kinds,{1:'S1',2:'S1',3:'S1'},{},combine=False)),3)

    def test_independent_or_lab_rows_not_combined(self):
        entries=[self.row(1,1,'A',10),self.row(2,1,'B',10)]
        for kinds, sessions in [({},{}),({10:{'subject_type':'Lab'}},{1:'S1',2:'S1'}),({10:{'subject_type':'Theory'}},{1:'S1',2:'S2'})]:
            self.assertEqual(len(serialize_timetable(entries,kinds,sessions,{},combine=True)),2)

    def test_active_subject_requires_matching_semester_and_staff(self):
        app=isolated_app()
        with app.app_context():
            self.addCleanup(db.engine.dispose)
            for model in (Department,Staff,Student,ClassAdvisor,Subject,Timetable):
                model.__table__.create(db.session.connection())
            db.session.add(Department(department_id=1,department_code='AIDS',department_name='AI and DS'))
            db.session.add_all([Staff(staff_id=i,staff_name=str(i),department_id=1,password_hash='unused') for i in (1,2)])
            db.session.flush()
            db.session.add(ClassAdvisor(staff_id=1,department_id=1,academic_year=1,section='A',batch='2026-2030'))
            db.session.add(Student(student_id=1,register_no='test',first_name='Student',password_hash='unused',department_id=1,year=1,semester=2,section='A',batch='2026-2030'))
            db.session.add_all([Subject(subject_id=i,subject_code=str(i),subject_name=str(i),department_id=1,semester=sem,staff_id=staff) for i,sem,staff in [(1,2,1),(2,1,1),(3,2,1),(4,2,2)]])
            db.session.flush()
            for i,sem,staff in [(1,2,1),(2,1,1),(4,2,2)]:
                db.session.add(Timetable(department_id=1,academic_year=1,semester=sem,section='A',day_of_week='Monday',period_number=i,start_time=time(9),end_time=time(10),subject_id=i,staff_id=staff))
            db.session.commit()
            self.assertEqual([s['subject_id'] for s in active_attendance_subjects(1)],[1])
            self.assertEqual([s['subject_id'] for s in active_attendance_subjects(2)],[4])
            self.assertEqual(active_attendance_subjects(99),[])
            db.session.execute(db.text('CREATE TABLE academic_plan_subject (subject_id INTEGER PRIMARY KEY, subject_type VARCHAR(10))'))
            db.session.execute(db.text("INSERT INTO academic_plan_subject VALUES (1,'Theory')"))
            self.assertEqual(active_attendance_subjects(1)[0]['subject_type'],'Theory')
