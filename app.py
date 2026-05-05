from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
from werkzeug.utils import secure_filename
from sqlalchemy import inspect, text
import os
import hashlib
import re
from functools import wraps
from datetime import datetime, date, time, timedelta
from config import Config
from models import db, Student, Course, Enrollment, Class, Attendance, FeeTransaction, Quiz, QuizQuestion, QuizAttempt, Assignment, Ticket
from face_recognition_service import FaceRecognitionService

app = Flask(__name__)
app.config.from_object(Config)
CORS(app, supports_credentials=True)
app.permanent_session_lifetime = timedelta(hours=8)

# Initialize database
db.init_app(app)

# Initialize face recognition service
face_service = FaceRecognitionService()

# Create upload folders
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['FACE_DB_FOLDER'], exist_ok=True)

schema_ready = False

def ensure_database_schema():
    db.create_all()
    inspector = inspect(db.engine)
    student_columns = {column['name'] for column in inspector.get_columns('students')}
    if 'face_verification_enabled' not in student_columns:
        db.session.execute(text(
            'ALTER TABLE students '
            'ADD COLUMN face_verification_enabled BOOLEAN NOT NULL DEFAULT 1'
        ))
        db.session.commit()

@app.before_request
def ensure_runtime_database_schema():
    global schema_ready
    if not schema_ready:
        ensure_database_schema()
        schema_ready = True

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def cleanup_files(paths):
    for path in paths:
        if path and os.path.exists(path):
            os.remove(path)

def save_uploaded_file(file, prefix):
    filename = secure_filename(f"{prefix}_{datetime.utcnow().timestamp()}.jpg")
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    return filepath

def collect_face_images():
    face_images = []
    for index in range(1, face_service.MAX_FACE_IMAGES + 1):
        face_key = f'face_image_{index}'
        face_file = request.files.get(face_key)
        if face_file and allowed_file(face_file.filename):
            face_images.append(face_file)
    return face_images

def eligible_face_student_ids():
    return [
        student.id for student in Student.query.filter_by(is_active=True, face_verification_enabled=True).all()
        if student.has_face_data
    ]

def current_student_id():
    value = session.get('student_id')
    return int(value) if value else None

def get_authenticated_student():
    student_id = current_student_id()
    if not student_id:
        return None
    return Student.query.filter_by(id=student_id, is_active=True).first()

def require_student_session(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        student = get_authenticated_student()
        if not student:
            return jsonify({
                'success': False,
                'message': 'Student authentication required'
            }), 401
        return f(*args, **kwargs)
    return decorated

def require_same_student(student_id):
    authenticated_id = current_student_id()
    if not authenticated_id:
        return None, (jsonify({
            'success': False,
            'message': 'Student authentication required'
        }), 401)
    if authenticated_id != int(student_id):
        return None, (jsonify({
            'success': False,
            'message': 'Access denied for this student resource'
        }), 403)
    student = Student.query.filter_by(id=student_id, is_active=True).first()
    if not student:
        return None, (jsonify({
            'success': False,
            'message': 'Student not found'
        }), 404)
    return student, None

def require_enrolled_class(student_id, class_id):
    class_session = Class.query.get(class_id)
    if not class_session:
        return None
    enrollment = Enrollment.query.filter_by(
        student_id=student_id,
        course_id=class_session.course_id
    ).first()
    return class_session if enrollment else None

def register_student_face_files(student, face_images):
    if len(face_images) < face_service.MIN_FACE_IMAGES:
        raise ValueError(
            f'Need {face_service.MIN_FACE_IMAGES} valid face photos. '
            f'Only {len(face_images)} provided.'
        )

    temp_paths = []
    try:
        for index, face_file in enumerate(face_images, start=1):
            temp_paths.append(save_uploaded_file(face_file, f'temp_student_{student.id}_face_{index}'))

        success, _, message, face_metadata = face_service.register_face_multiple(
            student.id,
            temp_paths
        )
        if not success:
            raise ValueError(message)

        student.face_encodings = face_metadata
        return message
    finally:
        cleanup_files(temp_paths)

BRANCH_CODES = {
    'Computer Science': 'CS',
    'Information Technology': 'IT',
    'Mechanical': 'ME',
    'Electrical': 'EE',
    'Civil': 'CE',
    'Electronics': 'EC',
}

FEE_STRUCTURE = {
    'Computer Science': [100000, 95000, 90000, 85000],
    'Information Technology': [95000, 90000, 85000, 80000],
    'Mechanical': [80000, 75000, 75000, 75000],
    'Electrical': [80000, 76000, 74000, 72000],
    'Civil': [78000, 74000, 72000, 70000],
    'Electronics': [85000, 80000, 78000, 76000],
}

COURSE_CATALOG = {
    'Computer Science': [
        ('Data Structures', 'Prof. Rajesh Mehta', 4),
        ('Database Management Systems', 'Prof. Anita Sharma', 4),
        ('Computer Networks', 'Prof. Suresh Gupta', 4),
        ('Operating Systems', 'Prof. Priya Verma', 4),
        ('Software Engineering', 'Prof. Amit Kumar', 4),
        ('Web Technologies Lab', 'Prof. Deepa Nair', 3),
    ],
    'Information Technology': [
        ('Web Development', 'Prof. Neha Kapoor', 4),
        ('Data Analytics', 'Prof. Arjun Patel', 4),
        ('Cloud Computing', 'Prof. Kavita Joshi', 3),
        ('Mobile App Development Lab', 'Prof. Rohit Sharma', 3),
        ('Cyber Security', 'Prof. Meera Iyer', 4),
        ('IoT Systems', 'Prof. Aditya Verma', 3),
    ],
    'Mechanical': [
        ('Engineering Mechanics', 'Prof. Vikram Singh', 4),
        ('Thermodynamics', 'Prof. Sunita Rao', 4),
        ('Fluid Mechanics', 'Prof. Ramesh Kumar', 4),
        ('Machine Design', 'Prof. Anjali Desai', 4),
        ('Manufacturing Process Lab', 'Prof. Karan Malhotra', 3),
        ('CAD CAM Lab', 'Prof. Pooja Reddy', 3),
    ],
    'Electrical': [
        ('Circuit Theory', 'Prof. Nikhil Bansal', 4),
        ('Electrical Machines', 'Prof. Kavya Menon', 4),
        ('Power Systems', 'Prof. Harish Rao', 4),
        ('Control Systems', 'Prof. Leena Thomas', 4),
        ('Digital Electronics Lab', 'Prof. Mohit Jain', 3),
        ('Measurements Lab', 'Prof. Ritu Saini', 3),
    ],
    'Civil': [
        ('Structural Analysis', 'Prof. Devendra Chauhan', 4),
        ('Surveying', 'Prof. Nisha Rawat', 4),
        ('Concrete Technology', 'Prof. Mahesh Pillai', 4),
        ('Geotechnical Engineering', 'Prof. Rakesh Yadav', 4),
        ('Transportation Engineering', 'Prof. Meenal Shah', 3),
        ('Civil CAD Lab', 'Prof. Karan Joshi', 3),
    ],
    'Electronics': [
        ('Analog Electronics', 'Prof. Smita Rao', 4),
        ('Digital Communication', 'Prof. Rohan Kapoor', 4),
        ('Microprocessors', 'Prof. Gaurav Sethi', 4),
        ('Signals and Systems', 'Prof. Sneha Iyer', 4),
        ('VLSI Design Lab', 'Prof. Varun Nair', 3),
        ('Embedded Systems Lab', 'Prof. Isha Mehta', 3),
    ],
}

LECTURE_SLOTS = [
    (time(9, 0), time(10, 0)),
    (time(10, 0), time(11, 0)),
    (time(11, 0), time(12, 0)),
    (time(14, 0), time(15, 0)),
    (time(15, 0), time(16, 0)),
]
DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
EVENT_TYPE_LABELS = {
    'assignment': 'Assignment',
    'quiz': 'Quiz',
    'fee': 'Fee Due',
    'lecture': 'Lecture',
}

QUIZ_DASHBOARD_LIMIT = 14
ASSIGNMENT_DASHBOARD_LIMIT = 14
ASSESSMENT_PAST_TARGET = 5
ASSESSMENT_ACTIVE_TARGET = 4

def format_class_time_range(class_session):
    return f"{class_session.start_time.strftime('%H:%M')} - {class_session.end_time.strftime('%H:%M')}"

def class_window_datetimes(class_session, target_date):
    return (
        datetime.combine(target_date, class_session.start_time),
        datetime.combine(target_date, class_session.end_time)
    )

def attendance_window_state(class_session, marked_class_ids=None, moment=None):
    marked_class_ids = marked_class_ids or set()
    moment = moment or datetime.now()
    course_name = class_session.course.name if class_session.course else 'this class'
    time_range = format_class_time_range(class_session)

    if class_session.id in marked_class_ids:
        return {
            'attendance_state': 'marked',
            'is_attendance_open': False,
            'attendance_message': f'Attendance already marked for {course_name}.'
        }

    if class_session.day_of_week != moment.weekday():
        return {
            'attendance_state': 'closed',
            'is_attendance_open': False,
            'attendance_message': (
                f'Attendance for {course_name} opens on '
                f'{DAY_NAMES[class_session.day_of_week]} during {time_range}.'
            )
        }

    start_dt, end_dt = class_window_datetimes(class_session, moment.date())
    if moment < start_dt:
        return {
            'attendance_state': 'upcoming',
            'is_attendance_open': False,
            'attendance_message': f'Attendance for {course_name} opens at {class_session.start_time.strftime("%H:%M")}.'
        }
    if moment >= end_dt:
        return {
            'attendance_state': 'missed',
            'is_attendance_open': False,
            'attendance_message': f'Attendance for {course_name} closed at {class_session.end_time.strftime("%H:%M")}.'
        }

    return {
        'attendance_state': 'open',
        'is_attendance_open': True,
        'attendance_message': f'Attendance is open for {course_name} until {class_session.end_time.strftime("%H:%M")}.'
    }

def can_mark_attendance(class_session, moment=None):
    state = attendance_window_state(class_session, set(), moment)
    return state['is_attendance_open'], state['attendance_message']

def stable_int(*parts, modulo=100):
    digest = hashlib.sha256('|'.join(str(part) for part in parts).encode('utf-8')).hexdigest()
    return int(digest[:8], 16) % modulo

def branch_code_for_department(department):
    return BRANCH_CODES.get(department, re.sub(r'[^A-Z]', '', department.upper())[:2] or 'GU')

def batch_start_year(batch):
    match = re.search(r'\d{4}', batch or '')
    return match.group(0) if match else str(datetime.utcnow().year)

def generate_roll_number(department, batch):
    branch_code = branch_code_for_department(department)
    year = batch_start_year(batch)
    sequence = Student.query.filter_by(department=department, batch=batch).count() + 1

    while True:
        roll_no = f'{branch_code}{year}{sequence:03d}'
        if not Student.query.filter_by(roll_no=roll_no).first():
            return roll_no
        sequence += 1

def generate_student_email(name, roll_no):
    name_slug = re.sub(r'[^a-z0-9]', '', (name or '').lower())
    if not name_slug:
        name_slug = 'student'
    return f'{name_slug}.{roll_no.lower()}@gu.edu.in'

def generated_cgpa(name, roll_no):
    return round(6.5 + (stable_int(name, roll_no, modulo=200) / 100), 2)

def academic_year_from_semester(semester):
    return max(1, min(4, ((int(semester) - 1) // 2) + 1))

def ensure_course_catalog(department, semester):
    courses = Course.query.filter_by(department=department, semester=semester).order_by(Course.code.asc()).all()
    if courses:
        return courses

    templates = COURSE_CATALOG.get(department, COURSE_CATALOG['Computer Science'])
    branch_code = branch_code_for_department(department)
    for index, (course_name, professor, credits) in enumerate(templates, start=1):
        course = Course(
            code=f'{branch_code}{int(semester):02d}{index:02d}',
            name=course_name,
            credits=credits,
            department=department,
            semester=int(semester),
            professor=professor,
            description=f'{course_name} for semester {semester}'
        )
        db.session.add(course)

    db.session.flush()
    return Course.query.filter_by(department=department, semester=semester).order_by(Course.code.asc()).all()

def ensure_semester_timetable(courses):
    course_ids = [course.id for course in courses]
    if not course_ids:
        return

    existing_count = Class.query.filter(Class.course_id.in_(course_ids)).count()
    if existing_count >= len(courses) * 2:
        return

    occupied = {day: set() for day in range(5)}
    for existing_class in Class.query.filter(Class.course_id.in_(course_ids)).all():
        occupied.setdefault(existing_class.day_of_week, set()).add(existing_class.start_time.strftime('%H:%M'))

    lecture_rooms = ['Room 301', 'Room 302', 'Room 401', 'Seminar Hall A', 'Room 205']
    lab_rooms = ['Lab 101', 'Lab 102', 'Computer Lab 2', 'Workshop Lab']

    for index, course in enumerate(courses):
        if Class.query.filter_by(course_id=course.id).count() >= 2:
            continue

        first_day = index % 5
        second_day = (index + 2) % 5
        for day, slot_index in [(first_day, index % 3), (second_day, (index + 1) % len(LECTURE_SLOTS))]:
            start_time, end_time = next_available_slot(day, slot_index, occupied)
            if not start_time:
                continue
            db.session.add(Class(
                course_id=course.id,
                day_of_week=day,
                start_time=start_time,
                end_time=end_time,
                room=lecture_rooms[(index + day) % len(lecture_rooms)],
                class_type='Lecture'
            ))
            occupied[day].add(start_time.strftime('%H:%M'))

        if 'Lab' in course.name or index in (1, 4):
            lab_day = (index + 1) % 5
            if '14:00' not in occupied[lab_day] and '15:00' not in occupied[lab_day]:
                db.session.add(Class(
                    course_id=course.id,
                    day_of_week=lab_day,
                    start_time=time(14, 0),
                    end_time=time(16, 0),
                    room=lab_rooms[index % len(lab_rooms)],
                    class_type='Lab'
                ))
                occupied[lab_day].update({'14:00', '15:00'})

def next_available_slot(day, preferred_index, occupied):
    for offset in range(len(LECTURE_SLOTS)):
        start_time, end_time = LECTURE_SLOTS[(preferred_index + offset) % len(LECTURE_SLOTS)]
        if start_time.strftime('%H:%M') not in occupied[day]:
            return start_time, end_time
    return None, None

def ensure_course_quizzes_and_assignments(courses):
    now = datetime.utcnow()
    for course_index, course in enumerate(courses):
        quiz_count = Quiz.query.filter_by(course_id=course.id).count()
        for number in range(quiz_count + 1, 6):
            scheduled_at = now + timedelta(days=7 + course_index * 2 + number * 10)
            quiz = Quiz(
                course_id=course.id,
                title=f'{course.name} Quiz {number}',
                description=f'Quiz {number} for {course.name}',
                duration_minutes=25 + (number % 3) * 10,
                total_marks=20 + (number % 2) * 10,
                scheduled_at=scheduled_at,
                deadline=scheduled_at + timedelta(days=2),
                is_active=True
            )
            db.session.add(quiz)
            db.session.flush()
            create_quiz_questions(quiz, course.name)

        assignment_count = Assignment.query.filter_by(course_id=course.id).count()
        for number in range(assignment_count + 1, 11):
            due_date = now + timedelta(days=5 + course_index + number * 7)
            assignment = Assignment(
                course_id=course.id,
                title=f'{course.name} Assignment {number}',
                description=f'Problem set {number} for {course.name}',
                due_date=due_date,
                total_marks=25 + (number % 4) * 5,
                duration_minutes=90 + (number % 3) * 30,
                status='Open'
            )
            db.session.add(assignment)

    normalize_course_assessment_schedule(courses)

def normalize_course_assessment_schedule(courses):
    now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    quiz_offsets = [-35, -21, -1, 6, 18]
    assignment_offsets = [-45, -34, -24, -15, -8, -2, 2, 6, 14, 28]

    for course_index, course in enumerate(courses):
        quizzes = Quiz.query.filter_by(course_id=course.id).order_by(Quiz.id.asc()).all()
        for index, quiz in enumerate(quizzes[:5]):
            offset = quiz_offsets[index] + (course_index % 3)
            scheduled_at = now + timedelta(days=offset, hours=10 + (course_index % 3))
            quiz.scheduled_at = scheduled_at
            quiz.deadline = scheduled_at + timedelta(days=3)
            quiz.is_active = True

        assignments = Assignment.query.filter_by(course_id=course.id).order_by(Assignment.id.asc()).all()
        for index, assignment in enumerate(assignments[:10]):
            offset = assignment_offsets[index] + (course_index % 3)
            assignment.due_date = now + timedelta(days=offset, hours=17)
            assignment.status = 'Open'

def create_quiz_questions(quiz, course_name):
    for number in range(1, 4):
        db.session.add(QuizQuestion(
            quiz_id=quiz.id,
            question_text=f'{course_name}: concept check question {number}',
            option_a='Core concept',
            option_b='Applied example',
            option_c='Incorrect assumption',
            option_d='None of the above',
            correct_option='A',
            marks=max(1, quiz.total_marks / 3)
        ))

def assign_student_fees(student):
    if FeeTransaction.query.filter_by(student_id=student.id).first():
        return

    year = academic_year_from_semester(student.semester)
    fee_bands = FEE_STRUCTURE.get(student.department, [85000, 80000, 78000, 75000])
    amount = fee_bands[min(year, len(fee_bands)) - 1]
    db.session.add(FeeTransaction(
        student_id=student.id,
        receipt_no=f'GU-FEE-{student.roll_no}-SEM{student.semester}',
        description=f'Academic Fee - Year {year}, Semester {student.semester}',
        amount=amount,
        payment_mode='Online',
        status='Pending',
        due_date=date.today() + timedelta(days=30)
    ))

def generate_student_attendance(student, courses):
    course_ids = [course.id for course in courses]
    class_sessions = Class.query.filter(Class.course_id.in_(course_ids)).all()
    if not class_sessions:
        return

    target_percentage = 75 + stable_int(student.roll_no, 'attendance', modulo=21)
    today = date.today()
    for class_session in class_sessions:
        for week in range(1, 5):
            days_back = (today.weekday() - class_session.day_of_week) % 7
            class_date = today - timedelta(days=days_back + week * 7)
            if Attendance.query.filter_by(
                student_id=student.id,
                class_id=class_session.id,
                date=class_date
            ).first():
                continue
            present = stable_int(student.roll_no, class_session.id, class_date.isoformat(), modulo=100) < target_percentage
            db.session.add(Attendance(
                student_id=student.id,
                class_id=class_session.id,
                date=class_date,
                time=class_session.start_time,
                status='Present' if present else 'Absent',
                verification_method='FaceID' if present else 'Manual',
                confidence_score=(0.86 + stable_int(student.roll_no, class_date, modulo=12) / 100) if present else None
            ))

def generate_student_academic_data(student):
    courses = ensure_course_catalog(student.department, student.semester)
    ensure_semester_timetable(courses)
    auto_enroll_student_courses(student.id, student.department, student.semester)
    ensure_course_quizzes_and_assignments(courses)
    assign_student_fees(student)
    generate_student_attendance(student, courses)

def ensure_student_dashboard_data(student):
    has_enrollments = Enrollment.query.filter_by(student_id=student.id).first() is not None
    has_fees = FeeTransaction.query.filter_by(student_id=student.id).first() is not None
    has_attendance = Attendance.query.filter_by(student_id=student.id).first() is not None
    if not has_enrollments or not has_fees or not has_attendance:
        generate_student_academic_data(student)
        if not student.cgpa:
            student.cgpa = generated_cgpa(student.name, student.roll_no)
        db.session.commit()

    enrollments = Enrollment.query.filter_by(student_id=student.id).all()
    courses = [enrollment.course for enrollment in enrollments if enrollment.course]
    if courses:
        ensure_course_quizzes_and_assignments(courses)
        db.session.commit()

def quiz_status(quiz, attempt=None, now=None):
    if attempt:
        return 'Completed'

    now = now or datetime.utcnow()
    scheduled_at = quiz.scheduled_at or now
    deadline = quiz.deadline or scheduled_at
    if deadline < now:
        return 'Past'
    if scheduled_at <= now <= deadline:
        return 'Active'
    return 'Upcoming'

def assignment_status(assignment, now=None):
    now = now or datetime.utcnow()
    due_date = assignment.due_date or now
    if due_date < now:
        return 'Past'
    if due_date <= now + timedelta(days=7):
        return 'Active'
    return 'Upcoming'

def assessment_sort_date(item):
    value = item.get('_sort_date') or item.get('scheduled_at') or item.get('due_date') or item.get('date')
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return datetime.max
    return datetime.max

def select_assessment_window(items, limit=14):
    buckets = {
        'Past': [],
        'Completed': [],
        'Active': [],
        'Upcoming': []
    }
    for item in items:
        buckets.setdefault(item.get('status'), []).append(item)

    past_items = buckets['Completed'] + buckets['Past']
    past_items.sort(key=assessment_sort_date, reverse=True)
    active_items = sorted(buckets['Active'], key=assessment_sort_date)
    upcoming_items = sorted(buckets['Upcoming'], key=assessment_sort_date)

    selected = []
    selected.extend(past_items[:ASSESSMENT_PAST_TARGET])
    selected.extend(active_items[:ASSESSMENT_ACTIVE_TARGET])

    remaining = limit - len(selected)
    selected.extend(upcoming_items[:max(remaining, 0)])

    if len(selected) < limit:
        selected_ids = {item['id'] for item in selected}
        overflow = [
            item for item in past_items + active_items + upcoming_items
            if item['id'] not in selected_ids
        ]
        selected.extend(overflow[:limit - len(selected)])

    selected = selected[:limit]
    for item in selected:
        item.pop('_sort_date', None)
    return selected

def build_quiz_payload(quizzes, attempts):
    now = datetime.utcnow()
    attempt_by_quiz = {attempt.quiz_id: attempt for attempt in attempts}
    payload = []

    for quiz in quizzes:
        attempt = attempt_by_quiz.get(quiz.id)
        quiz_data = quiz.to_dict()
        quiz_data['attempt'] = attempt.to_dict() if attempt else None
        quiz_data['status'] = quiz_status(quiz, attempt, now)
        quiz_data['_sort_date'] = quiz.scheduled_at or now
        payload.append(quiz_data)

    return select_assessment_window(payload, QUIZ_DASHBOARD_LIMIT)

def build_assignment_payload(assignments):
    now = datetime.utcnow()
    payload = []

    for assignment in assignments:
        assignment_data = assignment.to_dict()
        assignment_data['status'] = assignment_status(assignment, now)
        assignment_data['_sort_date'] = assignment.due_date or now
        payload.append(assignment_data)

    return select_assessment_window(payload, ASSIGNMENT_DASHBOARD_LIMIT)

def calendar_date(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]

def build_calendar_events(quizzes, assignments, fees, classes, moment=None):
    moment = moment or datetime.now()
    events = []

    for assignment in assignments:
        event_date = calendar_date(assignment.get('due_date') or assignment.get('date'))
        if not event_date:
            continue
        course_name = (assignment.get('course') or {}).get('name') or 'Course'
        events.append({
            'id': f"assignment-{assignment.get('id')}",
            'type': 'assignment',
            'label': EVENT_TYPE_LABELS['assignment'],
            'title': assignment.get('title') or 'Assignment due',
            'short_title': 'Assignment',
            'date': event_date,
            'time': '17:00',
            'course': course_name,
            'link': 'assignments'
        })

    for quiz in quizzes:
        event_date = calendar_date(quiz.get('scheduled_at') or quiz.get('date'))
        if not event_date:
            continue
        course_name = (quiz.get('course') or {}).get('name') or 'Course'
        events.append({
            'id': f"quiz-{quiz.get('id')}",
            'type': 'quiz',
            'label': EVENT_TYPE_LABELS['quiz'],
            'title': quiz.get('title') or 'Quiz',
            'short_title': 'Quiz',
            'date': event_date,
            'time': str(quiz.get('scheduled_at') or '')[11:16] or '',
            'course': course_name,
            'link': 'quizzes'
        })

    for fee in fees:
        if fee.status != 'Pending':
            continue
        event_date = calendar_date(fee.due_date)
        if not event_date:
            continue
        events.append({
            'id': f'fee-{fee.id}',
            'type': 'fee',
            'label': EVENT_TYPE_LABELS['fee'],
            'title': fee.description or 'Fee payment due',
            'short_title': 'Fee due',
            'date': event_date,
            'time': '',
            'amount': fee.amount,
            'link': 'fees'
        })

    today = moment.date()
    for offset in range(0, 21):
        class_date = today + timedelta(days=offset)
        for class_session in classes:
            if class_session.day_of_week != class_date.weekday():
                continue
            course_name = class_session.course.name if class_session.course else 'Class'
            events.append({
                'id': f'lecture-{class_session.id}-{class_date.isoformat()}',
                'type': 'lecture',
                'label': EVENT_TYPE_LABELS['lecture'],
                'title': f'{course_name} {class_session.class_type}',
                'short_title': class_session.class_type or 'Class',
                'date': class_date.isoformat(),
                'time': class_session.start_time.strftime('%H:%M'),
                'course': course_name,
                'link': 'timetable'
            })

    return sorted(events, key=lambda event: (event['date'], event.get('time') or '99:99', event['title']))[:90]

def build_student_notifications(student, dashboard_data):
    notifications = []

    active_assignment = next(
        (assignment for assignment in dashboard_data.get('assignments', []) if assignment.get('status') == 'Active'),
        None
    )
    if active_assignment:
        notifications.append({
            'id': 'assignment-active',
            'icon': 'fa-file-lines',
            'title': f"Assignment due: {active_assignment.get('title')}",
            'time': format_relative_date(active_assignment.get('due_date') or active_assignment.get('date')),
            'link': 'assignments',
            'unread': True,
            'tone': 'primary'
        })

    pending_fee = next((fee for fee in dashboard_data.get('fees', []) if fee.get('status') == 'Pending'), None)
    if pending_fee:
        notifications.append({
            'id': 'fee-pending',
            'icon': 'fa-indian-rupee-sign',
            'title': f"Fee payment reminder: Rs.{int(pending_fee.get('amount') or 0):,} due",
            'time': format_relative_date(pending_fee.get('due_date')),
            'link': 'fees',
            'unread': True,
            'tone': 'danger'
        })

    active_quiz = next(
        (quiz for quiz in dashboard_data.get('quizzes', []) if quiz.get('status') == 'Active'),
        None
    )
    if active_quiz:
        notifications.append({
            'id': 'quiz-active',
            'icon': 'fa-circle-question',
            'title': f"Quiz open: {active_quiz.get('title')}",
            'time': format_relative_date(active_quiz.get('deadline') or active_quiz.get('scheduled_at')),
            'link': 'quizzes',
            'unread': False,
            'tone': 'success'
        })

    return notifications[:3]

def format_relative_date(value):
    if not value:
        return 'Scheduled'
    try:
        target = datetime.fromisoformat(value) if isinstance(value, str) else value
    except ValueError:
        return str(value)
    if isinstance(target, date) and not isinstance(target, datetime):
        target = datetime.combine(target, time.min)

    delta = target - datetime.utcnow()
    days = delta.days
    if days < -1:
        return f'{abs(days)} days ago'
    if days == -1:
        return 'Yesterday'
    if days == 0:
        return 'Today'
    if days == 1:
        return 'Tomorrow'
    return f'In {days} days'

# ===== STUDENT ROUTES =====

@app.route('/api/students/login', methods=['POST'])
def login_student():
    """
    Login a student with email/roll number and password
    """
    try:
        data = request.json
        username = data.get('username')  # Can be email or roll number
        password = data.get('password')
        
        if not username or not password:
            return jsonify({
                'success': False,
                'message': 'Username and password are required'
            }), 400
        
        username = username.strip()
        email_username = username.lower()
        roll_username = username.upper()

        # Find student by email or roll number
        student = Student.query.filter(
            (Student.email == email_username) | (Student.roll_no == roll_username)
        ).first()
        
        if not student:
            return jsonify({
                'success': False,
                'message': 'Invalid credentials'
            }), 401
        
        # Check password
        if not student.check_password(password):
            return jsonify({
                'success': False,
                'message': 'Invalid credentials'
            }), 401
        
        # Check if account is active
        if not student.is_active:
            return jsonify({
                'success': False,
                'message': 'Account is inactive. Please contact administrator.'
            }), 403
        
        session.clear()
        session.permanent = True
        session['student_id'] = student.id
        
        # Return student data
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'student_id': student.id,
            'name': student.name,
            'email': student.email,
            'roll_number': student.roll_no,
            'department': student.department,
            'semester': student.semester,
            'batch': student.batch,
            'cgpa': student.cgpa,
            'has_face_data': student.has_face_data,
            'face_verification_enabled': student.face_verification_enabled,
            'face_encoding_count': student.face_encoding_count
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Login failed: {str(e)}'
        }), 500

@app.route('/api/students/logout', methods=['POST'])
def logout_student():
    session.clear()
    return jsonify({
        'success': True,
        'message': 'Logged out successfully'
    })

@app.route('/api/student/profile', methods=['GET'])
@require_student_session
def get_current_student_profile():
    return jsonify(get_authenticated_student().to_dict())

@app.route('/api/profile', methods=['GET'])
@require_student_session
def get_profile_alias():
    return get_current_student_profile()

@app.route('/api/students/<int:student_id>/face/register', methods=['POST'])
def register_student_face(student_id):
    """
    Register or re-register face data for a student
    Accepts: face_image_1 through face_image_5
    """
    try:
        student, error_response = require_same_student(student_id)
        if error_response:
            return error_response

        face_images = collect_face_images()

        try:
            message = register_student_face_files(student, face_images)
            db.session.commit()
            return jsonify({
                'success': True,
                'message': message,
                'student': student.to_dict()
            }), 200
        except Exception as face_error:
            db.session.rollback()
            return jsonify({
                'success': False,
                'message': str(face_error)
            }), 400
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Face registration failed: {str(e)}'
        }), 500

@app.route('/api/student/face/register', methods=['POST'])
@require_student_session
def register_current_student_face():
    student = get_authenticated_student()
    return register_student_face(student.id)

@app.route('/api/students/register', methods=['POST'])
def register_student():
    """
    Register a new student with face verification
    Requires: name, password, department, semester, batch
    Accepts: face_image_1 through face_image_5
    """
    try:
        # Get form data
        name = request.form.get('name')
        password = request.form.get('password')
        department = request.form.get('department')
        semester = request.form.get('semester')
        batch = request.form.get('batch')
        
        # Validate required fields
        if not all([name, password, department, semester, batch]):
            return jsonify({
                'success': False,
                'message': 'All fields are required'
            }), 400

        name = name.strip()
        department = department.strip()
        semester = int(semester)
        batch = batch.strip()
        roll_no = generate_roll_number(department, batch)
        email = generate_student_email(name, roll_no)
        
        face_images = collect_face_images()
        if len(face_images) < face_service.MIN_FACE_IMAGES:
            return jsonify({
                'success': False,
                'message': (
                    f'Registration requires at least {face_service.MIN_FACE_IMAGES} '
                    'face photos from slight angle changes.'
                )
            }), 400

        # Create new student
        student = Student(
            name=name,
            roll_no=roll_no,
            email=email,
            department=department,
            semester=semester,
            batch=batch,
            cgpa=generated_cgpa(name, roll_no),
            face_verification_enabled=True,
            is_active=True
        )
        student.set_password(password)
        
        # Add to database first to get student ID
        db.session.add(student)
        db.session.flush()  # Get the ID without committing

        face_verification_message = register_student_face_files(student, face_images)
        
        try:
            generate_student_academic_data(student)
        except Exception as e:
            db.session.rollback()
            face_service.delete_face_data(student.id)
            return jsonify({
                'success': False,
                'message': f'Student data generation failed: {str(e)}'
            }), 400

        db.session.commit()
        
        session.clear()
        session.permanent = True
        session['student_id'] = student.id
        
        return jsonify({
            'success': True,
            'message': 'Student registered successfully',
            'student': student.to_dict(),
            'student_id': student.id,
            'name': student.name,
            'roll_no': student.roll_no,
            'email': student.email,
            'face_verification_enabled': True,
            'face_verification_message': face_verification_message
        }), 201
        
    except Exception as e:
        db.session.rollback()
        if 'student' in locals():
            face_service.delete_face_data(student.id)
        return jsonify({
            'success': False,
            'message': f'Registration failed: {str(e)}'
        }), 500

def auto_enroll_student_courses(student_id, department, semester):
    """Auto-enroll student in courses based on department and semester"""
    courses = Course.query.filter_by(department=department, semester=semester).all()

    if not courses:
        raise ValueError(
            f'No courses configured for {department}, semester {semester}.'
        )

    for course in courses:
        existing = Enrollment.query.filter_by(
            student_id=student_id,
            course_id=course.id
        ).first()
        if existing:
            continue

        enrollment = Enrollment(
            student_id=student_id,
            course_id=course.id,
            grade=None,
            marks=None
        )
        db.session.add(enrollment)

def build_student_dashboard(student):
    ensure_student_dashboard_data(student)
    student_id = student.id
    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    course_ids = [enrollment.course_id for enrollment in enrollments]

    classes = []
    if course_ids:
        classes = Class.query.filter(Class.course_id.in_(course_ids)).all()

    attendances = Attendance.query.filter_by(student_id=student_id).order_by(
        Attendance.date.desc(),
        Attendance.time.desc()
    ).all()
    fees = FeeTransaction.query.filter_by(student_id=student_id).order_by(
        FeeTransaction.created_at.desc()
    ).all()
    tickets = Ticket.query.filter_by(student_id=student_id).order_by(
        Ticket.created_at.desc()
    ).all()
    attempts = QuizAttempt.query.filter_by(student_id=student_id).all()

    quizzes = []
    assignments = []
    if course_ids:
        quizzes = Quiz.query.filter(Quiz.course_id.in_(course_ids)).all()
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).order_by(
            Assignment.due_date.asc()
        ).all()

    total_classes = len(attendances)
    present_classes = sum(1 for attendance in attendances if attendance.status == 'Present')
    attendance_percentage = (present_classes / total_classes * 100) if total_classes else 0
    pending_fees = sum(fee.amount for fee in fees if fee.status == 'Pending')
    total_paid = sum(fee.amount for fee in fees if fee.status == 'Paid')

    attendance_by_course = []
    for enrollment in enrollments:
        course_records = [
            attendance for attendance in attendances
            if attendance.class_session and attendance.class_session.course_id == enrollment.course_id
        ]
        total = len(course_records)
        present = sum(1 for attendance in course_records if attendance.status == 'Present')
        attendance_by_course.append({
            'course': enrollment.course.to_dict() if enrollment.course else None,
            'total': total,
            'present': present,
            'percentage': round((present / total * 100) if total else 0, 2)
        })

    now = datetime.now()
    today = now.date()
    today_class_ids = {
        attendance.class_id for attendance in attendances if attendance.date == today
    }
    today_class_sessions = sorted(
        [class_session for class_session in classes if class_session.day_of_week == today.weekday()],
        key=lambda class_session: class_session.start_time
    )
    today_classes = []
    for class_session in today_class_sessions:
        class_payload = class_session.to_dict()
        class_payload.update(attendance_window_state(class_session, today_class_ids, now))
        today_classes.append(class_payload)

    active_attendance_class = next(
        (class_item for class_item in today_classes if class_item.get('attendance_state') == 'open'),
        None
    )
    next_attendance_class = next(
        (class_item for class_item in today_classes if class_item.get('attendance_state') == 'upcoming'),
        None
    )
    if active_attendance_class:
        attendance_window_message = active_attendance_class['attendance_message']
    elif next_attendance_class:
        attendance_window_message = next_attendance_class['attendance_message']
    elif today_classes and all(class_item.get('attendance_state') == 'marked' for class_item in today_classes):
        attendance_window_message = 'All scheduled attendance has been marked for today.'
    elif today_classes:
        attendance_window_message = 'No lecture attendance window is open right now.'
    else:
        attendance_window_message = 'No classes are scheduled today.'

    quiz_payload = build_quiz_payload(quizzes, attempts)
    assignment_payload = build_assignment_payload(assignments)

    dashboard_data = {
        'student': student.to_dict(),
        'courses': [enrollment.to_dict() for enrollment in enrollments],
        'course_count': len(enrollments),
        'timetable': [class_session.to_dict() for class_session in classes],
        'today_classes': today_classes,
        'today_attendance_class_ids': list(today_class_ids),
        'attendance_window': {
            'server_time': now.isoformat(),
            'is_open': active_attendance_class is not None,
            'message': attendance_window_message,
            'active_class': active_attendance_class,
            'next_class': next_attendance_class
        },
        'calendar_events': build_calendar_events(quiz_payload, assignment_payload, fees, classes, now),
        'attendances': [attendance.to_dict() for attendance in attendances],
        'attendance_by_course': attendance_by_course,
        'attendance_percentage': round(attendance_percentage, 2),
        'total_classes': total_classes,
        'present_classes': present_classes,
        'fees': [fee.to_dict() for fee in fees],
        'fee_summary': {
            'total_paid': total_paid,
            'total_pending': pending_fees,
            'total': total_paid + pending_fees
        },
        'pending_fees': pending_fees,
        'quizzes': quiz_payload,
        'assignments': assignment_payload,
        'tickets': [ticket.to_dict() for ticket in tickets],
        'recent_activity': [attendance.to_dict() for attendance in attendances[:5]]
    }
    dashboard_data['notifications'] = build_student_notifications(student, dashboard_data)
    return dashboard_data

@app.route('/api/students/<int:student_id>', methods=['GET'])
def get_student(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    return jsonify(student.to_dict())

@app.route('/api/students/<int:student_id>/dashboard', methods=['GET'])
def get_student_dashboard(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    return jsonify(build_student_dashboard(student))

@app.route('/api/student/dashboard', methods=['GET'])
@require_student_session
def get_current_student_dashboard():
    return jsonify(build_student_dashboard(get_authenticated_student()))

# ===== COURSE ROUTES =====

@app.route('/api/courses', methods=['GET'])
@require_student_session
def get_courses():
    student = get_authenticated_student()
    ensure_student_dashboard_data(student)
    enrollments = Enrollment.query.filter_by(student_id=student.id).all()
    return jsonify([enrollment.to_dict() for enrollment in enrollments])

@app.route('/api/student/courses', methods=['GET'])
@require_student_session
def get_current_student_courses():
    return get_courses()

@app.route('/api/students/<int:student_id>/courses', methods=['GET'])
def get_student_courses(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    ensure_student_dashboard_data(student)
    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    return jsonify([e.to_dict() for e in enrollments])

# ===== TIMETABLE ROUTES =====

@app.route('/api/students/<int:student_id>/timetable', methods=['GET'])
def get_student_timetable(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    ensure_student_dashboard_data(student)

    # Get student's enrolled courses
    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    course_ids = [e.course_id for e in enrollments]
    
    # Get classes for these courses
    classes = Class.query.filter(Class.course_id.in_(course_ids)).all()
    
    # Organize by day
    timetable = {}
    for day in range(7):
        timetable[day] = []
    
    for class_session in classes:
        timetable[class_session.day_of_week].append(class_session.to_dict())
    
    # Sort by start time
    for day in timetable:
        timetable[day].sort(key=lambda x: x['start_time'])
    
    return jsonify(timetable)

@app.route('/api/timetable', methods=['GET'])
@require_student_session
def get_timetable_alias():
    return get_student_timetable(current_student_id())

@app.route('/api/student/timetable', methods=['GET'])
@require_student_session
def get_current_student_timetable():
    return get_student_timetable(current_student_id())

# ===== ATTENDANCE ROUTES =====

@app.route('/api/students/<int:student_id>/attendance', methods=['GET'])
def get_student_attendance(student_id):
    _, error_response = require_same_student(student_id)
    if error_response:
        return error_response

    # Get query parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    course_id = request.args.get('course_id')
    
    query = Attendance.query.filter_by(student_id=student_id)
    
    if start_date:
        query = query.filter(Attendance.date >= datetime.fromisoformat(start_date).date())
    if end_date:
        query = query.filter(Attendance.date <= datetime.fromisoformat(end_date).date())
    if course_id:
        enrollment = Enrollment.query.filter_by(
            student_id=student_id,
            course_id=int(course_id)
        ).first()
        if not enrollment:
            return jsonify({
                'success': False,
                'message': 'Course is not enrolled for this student'
            }), 403
        # Join with Class to filter by course
        query = query.join(Class).filter(Class.course_id == int(course_id))
    
    attendances = query.order_by(Attendance.date.desc()).all()
    
    # Calculate statistics
    total = len(attendances)
    present = sum(1 for a in attendances if a.status == 'Present')
    percentage = (present / total * 100) if total > 0 else 0
    
    return jsonify({
        'attendances': [a.to_dict() for a in attendances],
        'statistics': {
            'total': total,
            'present': present,
            'absent': total - present,
            'percentage': round(percentage, 2)
        }
    })

@app.route('/api/attendance/mark', methods=['POST'])
@require_student_session
def mark_attendance():
    data = request.get_json(silent=True) or {}
    student_id = current_student_id()
    if not data.get('class_id'):
        return jsonify({
            'success': False,
            'message': 'Class is required for attendance marking'
        }), 400

    try:
        class_id = int(data['class_id'])
    except (TypeError, ValueError):
        return jsonify({
            'success': False,
            'message': 'Invalid class selected for attendance'
        }), 400
    class_session = require_enrolled_class(student_id, class_id)
    if not class_session:
        return jsonify({
            'success': False,
            'message': 'Class is not enrolled for this student'
        }), 403

    now = datetime.now()
    can_mark, window_message = can_mark_attendance(class_session, now)
    if not can_mark:
        return jsonify({
            'success': False,
            'message': window_message
        }), 400

    attendance_date = now.date()
    existing = Attendance.query.filter_by(
        student_id=student_id,
        class_id=class_id,
        date=attendance_date
    ).first()
    if existing:
        return jsonify({
            'success': False,
            'message': 'Attendance already marked for this class on this date'
        }), 400
    
    attendance = Attendance(
        student_id=student_id,
        class_id=class_id,
        date=attendance_date,
        time=now.time(),
        status=data.get('status', 'Present'),
        verification_method=data.get('verification_method', 'Manual'),
        confidence_score=data.get('confidence_score')
    )
    
    db.session.add(attendance)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Attendance marked successfully',
        'attendance': attendance.to_dict()
    }), 201

# ===== FACE RECOGNITION ROUTES =====

@app.route('/api/face/register', methods=['POST'])
@require_student_session
def register_face():
    return register_student_face(current_student_id())

@app.route('/api/face/verify', methods=['POST'])
@require_student_session
def verify_face():
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': 'No image provided'}), 400
    
    file = request.files['image']
    student_id = current_student_id()
    student = get_authenticated_student()
    if not student.face_verification_enabled:
        return jsonify({
            'success': False,
            'message': 'Face verification is disabled for this account'
        }), 403
    
    if file and allowed_file(file.filename):
        filepath = save_uploaded_file(file, f'verify_{student_id}')
        
        # Verify face
        success, confidence, message = face_service.verify_face(int(student_id), filepath)
        
        # Clean up temp file
        cleanup_files([filepath])
        
        return jsonify({
            'success': success,
            'confidence': confidence,
            'message': message
        })
    
    return jsonify({'success': False, 'message': 'Invalid file format'}), 400

@app.route('/api/face/validate', methods=['POST'])
def validate_face():
    file = request.files.get('image')
    if not file or not allowed_file(file.filename):
        return jsonify({'success': False, 'message': 'Valid image file required'}), 400

    filepath = save_uploaded_file(file, 'validate_face')
    try:
        details = face_service.validate_face_image(filepath)
        return jsonify({
            'success': True,
            'message': details.get('message', 'Image accepted for face training'),
            **details
        })
    except Exception as exc:
        return jsonify({
            'success': True,
            'accepted': True,
            'message': 'Image accepted; backend will use it if an embedding can be extracted.',
            'warnings': [str(exc)]
        })
    finally:
        cleanup_files([filepath])

@app.route('/api/face/identify', methods=['POST'])
def identify_face():
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': 'No image provided'}), 400
    
    file = request.files['image']
    
    if file and allowed_file(file.filename):
        filepath = save_uploaded_file(file, 'identify')
        
        # Identify face
        success, student_id, confidence, message = face_service.identify_face(
            filepath,
            student_ids=eligible_face_student_ids()
        )
        
        # Clean up temp file
        cleanup_files([filepath])
        
        if success:
            student = Student.query.get(student_id)
            if student and student.is_active and student.has_face_data and student.face_verification_enabled:
                session.clear()
                session.permanent = True
                session['student_id'] = student.id
                return jsonify({
                    'success': True,
                    'student_id': student_id,
                    'student_name': student.name,
                    'email': student.email,
                    'roll_number': student.roll_no,
                    'student': student.to_dict(),
                    'confidence': confidence,
                    'message': message
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Student not found or face login is disabled',
                    'confidence': confidence
                })
        else:
            return jsonify({
                'success': False,
                'message': message,
                'confidence': confidence
            })
    
    return jsonify({'success': False, 'message': 'Invalid file format'}), 400

@app.route('/api/face/identify-burst', methods=['POST'])
def identify_face_burst():
    face_images = collect_face_images()
    if not face_images:
        single_file = request.files.get('image')
        if single_file and allowed_file(single_file.filename):
            face_images = [single_file]

    if not face_images:
        return jsonify({'success': False, 'message': 'No image provided'}), 400

    temp_paths = []
    try:
        for index, face_file in enumerate(face_images, start=1):
            temp_paths.append(save_uploaded_file(face_file, f'identify_burst_{index}'))

        success, student_id, confidence, message = face_service.identify_faces(
            temp_paths,
            student_ids=eligible_face_student_ids()
        )

        if not success:
            return jsonify({
                'success': False,
                'message': message,
                'confidence': confidence
            }), 400

        student = Student.query.get(student_id)
        if not student or not student.is_active or not student.has_face_data or not student.face_verification_enabled:
            return jsonify({
                'success': False,
                'message': 'Student not found or face login is disabled',
                'confidence': confidence
            }), 403

        session.clear()
        session.permanent = True
        session['student_id'] = student.id
        return jsonify({
            'success': True,
            'student_id': student_id,
            'student_name': student.name,
            'email': student.email,
            'roll_number': student.roll_no,
            'student': student.to_dict(),
            'confidence': confidence,
            'message': message
        })
    finally:
        cleanup_files(temp_paths)

@app.route('/api/face/mark-attendance', methods=['POST'])
@require_student_session
def face_mark_attendance():
    """Mark attendance using face recognition"""
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': 'No image provided'}), 400
    
    file = request.files['image']
    class_id = request.form.get('class_id')
    authenticated_student_id = current_student_id()
    
    if file and allowed_file(file.filename):
        filepath = save_uploaded_file(file, 'attendance')
        
        # Verify against the authenticated student only. This prevents cross-account matches.
        success, confidence, message = face_service.verify_face(authenticated_student_id, filepath)
        
        # Clean up temp file
        cleanup_files([filepath])
        
        if success:
            # Verify student has face data enrolled
            student = Student.query.get(authenticated_student_id)
            if not student or not student.has_face_data:
                return jsonify({
                    'success': False,
                    'message': 'Face verification not enabled for this student. Please enable face verification first.'
                }), 400
            if not student.face_verification_enabled:
                return jsonify({
                    'success': False,
                    'message': 'Face verification is disabled for this student'
                }), 403

            student_id = student.id
            now = datetime.now()
            today = now.date()

            if class_id:
                try:
                    requested_class_id = int(class_id)
                except ValueError:
                    return jsonify({
                        'success': False,
                        'message': 'Invalid class selected for attendance'
                    }), 400
                class_session = require_enrolled_class(student_id, requested_class_id)
            else:
                enrolled_courses = Enrollment.query.filter_by(student_id=student_id).all()
                course_ids = [enrollment.course_id for enrollment in enrolled_courses]
                existing_class_ids = {
                    attendance.class_id for attendance in Attendance.query.filter_by(
                        student_id=student_id,
                        date=today
                    ).all()
                }
                class_session = None
                if course_ids:
                    candidate_classes = Class.query.filter(
                        Class.course_id.in_(course_ids),
                        Class.day_of_week == today.weekday(),
                        ~Class.id.in_(existing_class_ids)
                    ).order_by(Class.start_time.asc()).all()
                    class_session = next(
                        (
                            candidate
                            for candidate in candidate_classes
                            if can_mark_attendance(candidate, now)[0]
                        ),
                        None
                    )

            if not class_session:
                status_code = 403 if class_id else 400
                message_text = (
                    'Selected class is not enrolled for this student'
                    if class_id
                    else 'No active lecture is available for attendance marking right now'
                )
                return jsonify({
                    'success': False,
                    'message': message_text
                }), status_code

            can_mark, window_message = can_mark_attendance(class_session, now)
            if not can_mark:
                return jsonify({
                    'success': False,
                    'message': window_message
                }), 400
            
            # Check if attendance already marked today
            existing = Attendance.query.filter_by(
                student_id=student_id,
                class_id=class_session.id,
                date=today
            ).first()
            
            if existing:
                return jsonify({
                    'success': False,
                    'message': 'Attendance already marked for this class today'
                }), 400
            
            # Mark attendance
            attendance = Attendance(
                student_id=student_id,
                class_id=class_session.id,
                date=today,
                time=now.time(),
                status='Present',
                verification_method='FaceID',
                confidence_score=confidence
            )
            
            db.session.add(attendance)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': f'Attendance marked for {student.name}',
                'student': student.to_dict(),
                'attendance': attendance.to_dict(),
                'confidence': confidence
            })
        else:
            return jsonify({
                'success': False,
                'message': message
            }), 400
    
    return jsonify({'success': False, 'message': 'Invalid file format'}), 400

# ===== FEE ROUTES =====

@app.route('/api/students/<int:student_id>/fees', methods=['GET'])
def get_student_fees(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    ensure_student_dashboard_data(student)

    fees = FeeTransaction.query.filter_by(student_id=student_id).order_by(
        FeeTransaction.created_at.desc()
    ).all()
    
    total_paid = sum(f.amount for f in fees if f.status == 'Paid')
    total_pending = sum(f.amount for f in fees if f.status == 'Pending')
    
    return jsonify({
        'fees': [f.to_dict() for f in fees],
        'summary': {
            'total_paid': total_paid,
            'total_pending': total_pending,
            'total': total_paid + total_pending
        }
    })

@app.route('/api/fees', methods=['GET'])
@require_student_session
def get_fees_alias():
    return get_student_fees(current_student_id())

@app.route('/api/student/fees', methods=['GET'])
@require_student_session
def get_current_student_fees():
    return get_student_fees(current_student_id())

# ===== QUIZ ROUTES =====

@app.route('/api/students/<int:student_id>/quizzes', methods=['GET'])
def get_student_quizzes(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    ensure_student_dashboard_data(student)

    # Get student's enrolled courses
    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    course_ids = [e.course_id for e in enrollments]
    
    quizzes = []
    if course_ids:
        quizzes = Quiz.query.filter(Quiz.course_id.in_(course_ids)).all()

    attempts = QuizAttempt.query.filter_by(student_id=student_id).all()
    return jsonify(build_quiz_payload(quizzes, attempts))

@app.route('/api/quizzes', methods=['GET'])
@require_student_session
def get_quizzes_alias():
    return get_student_quizzes(current_student_id())

@app.route('/api/student/quizzes', methods=['GET'])
@require_student_session
def get_current_student_quizzes():
    return get_student_quizzes(current_student_id())

@app.route('/api/students/<int:student_id>/assignments', methods=['GET'])
def get_student_assignments(student_id):
    student, error_response = require_same_student(student_id)
    if error_response:
        return error_response
    ensure_student_dashboard_data(student)

    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    course_ids = [e.course_id for e in enrollments]
    assignments = []
    if course_ids:
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).order_by(
            Assignment.due_date.asc()
        ).all()
    return jsonify(build_assignment_payload(assignments))

@app.route('/api/student/assignments', methods=['GET'])
@require_student_session
def get_current_student_assignments():
    student = get_authenticated_student()
    ensure_student_dashboard_data(student)
    student_id = student.id
    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    course_ids = [e.course_id for e in enrollments]
    assignments = []
    if course_ids:
        assignments = Assignment.query.filter(Assignment.course_id.in_(course_ids)).order_by(
            Assignment.due_date.asc()
        ).all()
    return jsonify(build_assignment_payload(assignments))

@app.route('/api/assignments', methods=['GET'])
@require_student_session
def get_assignments_alias():
    return get_current_student_assignments()

@app.route('/api/quizzes/<int:quiz_id>', methods=['GET'])
@require_student_session
def get_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    enrollment = Enrollment.query.filter_by(
        student_id=current_student_id(),
        course_id=quiz.course_id
    ).first()
    if not enrollment:
        return jsonify({
            'success': False,
            'message': 'Quiz is not available for this student'
        }), 403

    questions = QuizQuestion.query.filter_by(quiz_id=quiz_id).all()
    
    quiz_data = quiz.to_dict()
    quiz_data['questions'] = [q.to_dict() for q in questions]
    
    return jsonify(quiz_data)

# ===== TICKET ROUTES =====

@app.route('/api/students/<int:student_id>/tickets', methods=['GET'])
def get_student_tickets(student_id):
    _, error_response = require_same_student(student_id)
    if error_response:
        return error_response

    tickets = Ticket.query.filter_by(student_id=student_id).order_by(
        Ticket.created_at.desc()
    ).all()
    
    return jsonify([t.to_dict() for t in tickets])

@app.route('/api/tickets', methods=['POST'])
@require_student_session
def create_ticket():
    data = request.json
    
    # Generate ticket number
    ticket_count = Ticket.query.count()
    ticket_no = f"TKT-{datetime.now().year}-{ticket_count + 1:04d}"
    
    ticket = Ticket(
        student_id=current_student_id(),
        ticket_no=ticket_no,
        category=data.get('category'),
        subject=data['subject'],
        description=data.get('description'),
        priority=data.get('priority', 'Medium')
    )
    
    db.session.add(ticket)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Ticket created successfully',
        'ticket': ticket.to_dict()
    }), 201

# ===== ADMIN AUTHENTICATION =====

import base64
import hashlib

def verify_admin_token(token):
    """Verify admin token (base64 encoded username:password)"""
    try:
        decoded = base64.b64decode(token).decode('utf-8')
        username, password = decoded.split(':', 1)
        return (username == app.config['ADMIN_USERNAME'] and 
                password == app.config['ADMIN_PASSWORD'])
    except Exception:
        return False

def require_admin(f):
    """Decorator to require admin authentication"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('X-Admin-Token') or request.args.get('admin_token')
        if not token or not verify_admin_token(token):
            return jsonify({'success': False, 'message': 'Admin authentication required'}), 401
        return f(*args, **kwargs)
    return decorated

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    """Admin login endpoint"""
    data = request.json
    username = data.get('username', '')
    password = data.get('password', '')
    if username == app.config['ADMIN_USERNAME'] and password == app.config['ADMIN_PASSWORD']:
        token = base64.b64encode(f"{username}:{password}".encode()).decode()
        return jsonify({'success': True, 'token': token, 'username': username})
    return jsonify({'success': False, 'message': 'Invalid admin credentials'}), 401

# ===== ADMIN STUDENT MANAGEMENT =====

@app.route('/api/admin/stats', methods=['GET'])
@require_admin
def admin_stats():
    """Get admin dashboard statistics"""
    total_students = Student.query.count()
    active_student_rows = Student.query.filter_by(is_active=True).all()
    active_students = len(active_student_rows)
    face_enabled = sum(
        1 for student in active_student_rows
        if student.has_face_data and student.face_verification_enabled
    )
    total_tickets = Ticket.query.count()
    open_tickets = Ticket.query.filter(Ticket.status.in_(['Open', 'In Progress'])).count()
    total_courses = Course.query.count()
    total_attendance = Attendance.query.count()
    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    return jsonify({
        'total_students': total_students,
        'active_students': active_students,
        'inactive_students': total_students - active_students,
        'face_enrolled': face_enabled,
        'face_pending': sum(1 for student in active_student_rows if not student.has_face_data),
        'face_disabled': sum(1 for student in active_student_rows if not student.face_verification_enabled),
        'total_tickets': total_tickets,
        'open_tickets': open_tickets,
        'total_courses': total_courses,
        'total_attendance': total_attendance,
        'recent_students': [s.to_dict() for s in recent_students]
    })

@app.route('/api/admin/students', methods=['GET'])
@require_admin
def admin_list_students():
    """List all students with search and pagination"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '')
    dept = request.args.get('department', '')
    face_filter = request.args.get('face_status', '')  # enabled, disabled, pending, enrolled, all

    query = Student.query
    if search:
        query = query.filter(
            Student.name.ilike(f'%{search}%') |
            Student.email.ilike(f'%{search}%') |
            Student.roll_no.ilike(f'%{search}%')
        )
    if dept:
        query = query.filter(Student.department == dept)

    if face_filter in ('enabled', 'disabled', 'pending', 'enrolled'):
        students = query.order_by(Student.created_at.desc()).all()
        if face_filter == 'enabled':
            students = [
                student for student in students
                if student.has_face_data and student.face_verification_enabled
            ]
        elif face_filter == 'disabled':
            students = [student for student in students if not student.face_verification_enabled]
        elif face_filter == 'pending':
            students = [student for student in students if not student.has_face_data]
        else:
            students = [student for student in students if student.has_face_data]

        total = len(students)
        start = (page - 1) * per_page
        end = start + per_page
        pages = (total + per_page - 1) // per_page if total else 0
        return jsonify({
            'students': [s.to_dict() for s in students[start:end]],
            'total': total,
            'pages': pages,
            'current_page': page,
            'per_page': per_page
        })

    pagination = query.order_by(Student.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify({
        'students': [s.to_dict() for s in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'per_page': per_page
    })

@app.route('/api/admin/students/<int:student_id>', methods=['GET'])
@require_admin
def admin_get_student(student_id):
    student = Student.query.get_or_404(student_id)
    data = student.to_dict()
    data['created_at'] = student.created_at.isoformat() if student.created_at else None
    enrollments = Enrollment.query.filter_by(student_id=student_id).all()
    data['enrollments'] = [e.to_dict() for e in enrollments]
    return jsonify(data)

@app.route('/api/admin/students/<int:student_id>', methods=['PUT'])
@require_admin
def admin_update_student(student_id):
    """Update student details (activate/deactivate, reset password, update info)"""
    student = Student.query.get_or_404(student_id)
    data = request.json
    if 'is_active' in data:
        student.is_active = data['is_active']
    if 'name' in data:
        student.name = data['name']
    if 'department' in data:
        student.department = data['department']
    if 'semester' in data:
        student.semester = data['semester']
    if 'cgpa' in data:
        student.cgpa = data['cgpa']
    if 'new_password' in data and data['new_password']:
        student.set_password(data['new_password'])
    db.session.commit()
    return jsonify({'success': True, 'message': 'Student updated', 'student': student.to_dict()})

@app.route('/api/admin/students/<int:student_id>', methods=['DELETE'])
@require_admin
def admin_delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    face_service.delete_face_data(student_id)
    db.session.delete(student)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Student deleted'})

@app.route('/api/admin/students/<int:student_id>/disable-face', methods=['POST'])
@require_admin
def admin_disable_face(student_id):
    """Disable face verification without removing stored face data."""
    student = Student.query.get_or_404(student_id)
    student.face_verification_enabled = False
    db.session.commit()
    return jsonify({
        'success': True,
        'message': 'Face verification disabled. Stored face data was preserved.',
        'student': student.to_dict()
    })

@app.route('/api/admin/students/<int:student_id>/enable-face', methods=['POST'])
@require_admin
def admin_enable_face(student_id):
    """Enable face verification using the student's existing stored face data."""
    student = Student.query.get_or_404(student_id)
    student.face_verification_enabled = True
    db.session.commit()
    return jsonify({
        'success': True,
        'message': (
            'Face verification enabled with existing face data.'
            if student.has_face_data
            else 'Face verification enabled. Student still needs to add face data.'
        ),
        'student': student.to_dict()
    })

def admin_ticket_payload(ticket):
    data = ticket.to_dict()
    data['student'] = ticket.student.to_dict() if ticket.student else None
    return data

@app.route('/api/admin/tickets', methods=['GET'])
@require_admin
def admin_list_tickets():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 25, type=int)
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '').strip()

    query = Ticket.query.join(Student)
    if search:
        query = query.filter(
            Ticket.ticket_no.ilike(f'%{search}%') |
            Ticket.subject.ilike(f'%{search}%') |
            Ticket.category.ilike(f'%{search}%') |
            Student.name.ilike(f'%{search}%') |
            Student.email.ilike(f'%{search}%') |
            Student.roll_no.ilike(f'%{search}%')
        )
    if status:
        query = query.filter(Ticket.status == status)

    pagination = query.order_by(Ticket.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    all_tickets = Ticket.query.all()
    return jsonify({
        'tickets': [admin_ticket_payload(ticket) for ticket in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'per_page': per_page,
        'summary': {
            'total': len(all_tickets),
            'open': sum(1 for ticket in all_tickets if ticket.status == 'Open'),
            'in_progress': sum(1 for ticket in all_tickets if ticket.status == 'In Progress'),
            'resolved': sum(1 for ticket in all_tickets if ticket.status in ('Resolved', 'Closed'))
        }
    })

@app.route('/api/admin/tickets/<int:ticket_id>', methods=['PUT'])
@require_admin
def admin_update_ticket(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    data = request.get_json(silent=True) or {}
    status = data.get('status')
    if status:
        allowed_statuses = {'Open', 'In Progress', 'Resolved', 'Closed'}
        if status not in allowed_statuses:
            return jsonify({'success': False, 'message': 'Invalid ticket status'}), 400
        ticket.status = status
        ticket.resolved_at = datetime.utcnow() if status in ('Resolved', 'Closed') else None

    if 'priority' in data:
        ticket.priority = data['priority']

    db.session.commit()
    return jsonify({
        'success': True,
        'message': 'Ticket updated',
        'ticket': admin_ticket_payload(ticket)
    })

@app.route('/api/admin/departments', methods=['GET'])
@require_admin
def admin_get_departments():
    """Get list of unique departments"""
    departments = db.session.query(Student.department).distinct().all()
    return jsonify([d[0] for d in departments if d[0]])

# ===== STATIC FILES =====

@app.route('/')
def index():
    """Serve login page as default"""
    return send_from_directory('.', 'login-new.html')

@app.route('/admin')
def admin_panel():
    """Serve admin panel"""
    return send_from_directory('.', 'admin.html')

@app.route('/register')
def register():
    """Serve registration page"""
    return send_from_directory('.', 'register.html')

@app.route('/face-verify')
def face_verify():
    """Serve face verification page"""
    return send_from_directory('.', 'face-reverify-new.html')

@app.route('/dashboard')
def dashboard():
    """Serve dashboard page"""
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    """Serve other static files"""
    return send_from_directory('.', path)

# ===== DATABASE INITIALIZATION =====

@app.cli.command()
def init_db():
    """Initialize the database."""
    ensure_database_schema()
    print("Database initialized!")

@app.cli.command()
def seed_db():
    """Seed the database with generated academic catalog data."""
    db.drop_all()
    ensure_database_schema()

    for department in COURSE_CATALOG:
        for semester in range(1, 9):
            courses = ensure_course_catalog(department, semester)
            ensure_semester_timetable(courses)
            ensure_course_quizzes_and_assignments(courses)

    db.session.commit()
    print("Database seeded with generated course, timetable, quiz, and assignment data.")

if __name__ == '__main__':
    with app.app_context():
        ensure_database_schema()
    app.run(debug=True, host='0.0.0.0', port=5000)
