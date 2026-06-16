import sys
import os

# Add the parent directory to sys.path so we can import src
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.database import Base, engine, SessionLocal
from src.models import Department, Instructor, Course, Prerequisite

def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Check if we already have departments
    if db.query(Department).first():
        print("Database already seeded. Skipping.")
        db.close()
        return

    print("Seeding database...")

    # 1. Add 3 Departments
    cs = Department(name="Computer Science", code="CS")
    math = Department(name="Mathematics", code="MATH")
    physics = Department(name="Physics", code="PHYS")
    db.add_all([cs, math, physics])
    db.commit()

    # 2. Add 5 Instructors
    i1 = Instructor(name="Alice Smith", email="alice@univ.edu", office="Room 101", department_id=cs.id)
    i2 = Instructor(name="Bob Jones", email="bob@univ.edu", office="Room 102", department_id=cs.id)
    i3 = Instructor(name="Charlie Brown", email="charlie@univ.edu", office="Room 201", department_id=math.id)
    i4 = Instructor(name="Diana Prince", email="diana@univ.edu", office="Room 202", department_id=math.id)
    i5 = Instructor(name="Eve Adams", email="eve@univ.edu", office="Room 301", department_id=physics.id)
    db.add_all([i1, i2, i3, i4, i5])
    db.commit()

    # 3. Add 10 Courses
    c1 = Course(course_code="CS101", title="Introduction to Programming", description="A foundational course on programming principles.", credits=3, instructor_id=i1.id, department_id=cs.id)
    c2 = Course(course_code="CS102", title="Data Structures", description="Lists, trees, graphs, and their applications.", credits=4, instructor_id=i1.id, department_id=cs.id)
    c3 = Course(course_code="CS201", title="Algorithms", description="Algorithm design and analysis.", credits=4, instructor_id=i2.id, department_id=cs.id)
    c4 = Course(course_code="CS301", title="Machine Learning", description="Introduction to machine learning models.", credits=3, instructor_id=i2.id, department_id=cs.id)
    
    c5 = Course(course_code="MATH101", title="Calculus I", description="Limits, derivatives, and applications.", credits=4, instructor_id=i3.id, department_id=math.id)
    c6 = Course(course_code="MATH102", title="Calculus II", description="Integration and infinite series.", credits=4, instructor_id=i3.id, department_id=math.id)
    c7 = Course(course_code="MATH201", title="Linear Algebra", description="Vectors, matrices, and linear transformations.", credits=3, instructor_id=i4.id, department_id=math.id)
    
    c8 = Course(course_code="PHYS101", title="Physics I", description="Classical mechanics and kinematics.", credits=4, instructor_id=i5.id, department_id=physics.id)
    c9 = Course(course_code="PHYS102", title="Physics II", description="Electricity and magnetism.", credits=4, instructor_id=i5.id, department_id=physics.id)
    c10 = Course(course_code="PHYS201", title="Quantum Physics", description="Introduction to quantum mechanics.", credits=3, instructor_id=i5.id, department_id=physics.id)
    
    db.add_all([c1, c2, c3, c4, c5, c6, c7, c8, c9, c10])
    db.commit()

    # 4. Add Prerequisites (At least 3 courses with prerequisites)
    # CS102 requires CS101
    p1 = Prerequisite(course_id=c2.id, prerequisite_id=c1.id)
    # CS201 requires CS102
    p2 = Prerequisite(course_id=c3.id, prerequisite_id=c2.id)
    # MATH102 requires MATH101
    p3 = Prerequisite(course_id=c6.id, prerequisite_id=c5.id)
    # CS301 requires CS201 and MATH201
    p4 = Prerequisite(course_id=c4.id, prerequisite_id=c3.id)
    p5 = Prerequisite(course_id=c4.id, prerequisite_id=c7.id)
    # PHYS102 requires PHYS101 and MATH101
    p6 = Prerequisite(course_id=c9.id, prerequisite_id=c8.id)
    p7 = Prerequisite(course_id=c9.id, prerequisite_id=c5.id)

    db.add_all([p1, p2, p3, p4, p5, p6, p7])
    db.commit()

    print("Seeding complete.")
    db.close()

if __name__ == "__main__":
    seed_database()
