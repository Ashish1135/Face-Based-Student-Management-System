from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    roll_no = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255))
    department = db.Column(db.String(50))
    semester = db.Column(db.Integer)
    batch = db.Column(db.String(20))
    cgpa = db.Column(db.Float, default=0.0)
    face_encodings = db.Column(db.JSON, default=list)  # Metadata for all stored face embeddings
    face_verification_enabled = db.Column(db.Boolean, default=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    attendances = db.relationship('Attendance', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    enrollments = db.relationship('Enrollment', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    fees = db.relationship('FeeTransaction', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    quiz_attempts = db.relationship('QuizAttempt', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    tickets = db.relationship('Ticket', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def has_face_data(self):
        return bool(self.face_encodings or [])

    @property
    def face_encoding_count(self):
        return len(self.face_encodings or [])
    
    def to_dict(self):
        return {
            'id': self.id,
            'roll_no': self.roll_no,
            'name': self.name,
            'email': self.email,
            'department': self.department,
            'semester': self.semester,
            'batch': self.batch,
            'cgpa': self.cgpa,
            'has_face_data': self.has_face_data,
            'face_encoding_count': self.face_encoding_count,
            'face_verification_enabled': self.face_verification_enabled,
            'face_status': self.face_status,
            'is_active': self.is_active
        }

    @property
    def face_status(self):
        if not self.face_verification_enabled:
            return 'Disabled'
        return 'Enabled' if self.has_face_data else 'Pending'


class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    credits = db.Column(db.Integer, default=4)
    department = db.Column(db.String(50))
    semester = db.Column(db.Integer)
    professor = db.Column(db.String(100))
    description = db.Column(db.Text)
    
    # Relationships
    enrollments = db.relationship('Enrollment', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    classes = db.relationship('Class', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    quizzes = db.relationship('Quiz', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    assignments = db.relationship('Assignment', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'credits': self.credits,
            'department': self.department,
            'semester': self.semester,
            'professor': self.professor,
            'description': self.description
        }


class Enrollment(db.Model):
    __tablename__ = 'enrollments'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'course_id', name='uq_enrollment_student_course'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    grade = db.Column(db.String(5))
    marks = db.Column(db.Float)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'course_id': self.course_id,
            'course': self.course.to_dict() if self.course else None,
            'grade': self.grade,
            'marks': self.marks,
            'enrolled_at': self.enrolled_at.isoformat()
        }


class Class(db.Model):
    __tablename__ = 'classes'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Monday, 6=Sunday
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room = db.Column(db.String(50))
    class_type = db.Column(db.String(20), default='Lecture')  # Lecture, Lab, Tutorial
    
    # Relationships
    attendances = db.relationship('Attendance', backref='class_session', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'course': self.course.to_dict() if self.course else None,
            'day_of_week': self.day_of_week,
            'start_time': self.start_time.strftime('%H:%M'),
            'end_time': self.end_time.strftime('%H:%M'),
            'room': self.room,
            'class_type': self.class_type
        }


class Attendance(db.Model):
    __tablename__ = 'attendances'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'class_id', 'date', name='uq_attendance_student_class_date'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('classes.id'), nullable=False)
    date = db.Column(db.Date, nullable=False, default=lambda: datetime.utcnow().date())
    time = db.Column(db.Time, default=lambda: datetime.utcnow().time())
    status = db.Column(db.String(20), default='Present')  # Present, Absent, Late
    verification_method = db.Column(db.String(20), default='Manual')  # Manual, FaceID, RFID
    confidence_score = db.Column(db.Float)  # For face recognition confidence
    marked_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'class_id': self.class_id,
            'class': self.class_session.to_dict() if self.class_session else None,
            'date': self.date.isoformat(),
            'time': self.time.strftime('%H:%M:%S'),
            'status': self.status,
            'verification_method': self.verification_method,
            'confidence_score': self.confidence_score,
            'marked_at': self.marked_at.isoformat()
        }


class FeeTransaction(db.Model):
    __tablename__ = 'fee_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    receipt_no = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    amount = db.Column(db.Float, nullable=False)
    payment_mode = db.Column(db.String(50))  # Online, Cash, Cheque, DD
    status = db.Column(db.String(20), default='Pending')  # Pending, Paid, Failed
    transaction_date = db.Column(db.DateTime)
    due_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'receipt_no': self.receipt_no,
            'description': self.description,
            'amount': self.amount,
            'payment_mode': self.payment_mode,
            'status': self.status,
            'transaction_date': self.transaction_date.isoformat() if self.transaction_date else None,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'created_at': self.created_at.isoformat()
        }


class Quiz(db.Model):
    __tablename__ = 'quizzes'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    duration_minutes = db.Column(db.Integer, default=30)
    total_marks = db.Column(db.Float, default=100)
    scheduled_at = db.Column(db.DateTime)
    deadline = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    questions = db.relationship('QuizQuestion', backref='quiz', lazy='dynamic', cascade='all, delete-orphan')
    attempts = db.relationship('QuizAttempt', backref='quiz', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'course': self.course.to_dict() if self.course else None,
            'title': self.title,
            'description': self.description,
            'date': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'marks': self.total_marks,
            'duration': self.duration_minutes,
            'duration_minutes': self.duration_minutes,
            'total_marks': self.total_marks,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'deadline': self.deadline.isoformat() if self.deadline else None,
            'is_active': self.is_active,
            'question_count': self.questions.count()
        }


class QuizQuestion(db.Model):
    __tablename__ = 'quiz_questions'
    
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quizzes.id'), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500))
    option_b = db.Column(db.String(500))
    option_c = db.Column(db.String(500))
    option_d = db.Column(db.String(500))
    correct_option = db.Column(db.String(1))  # A, B, C, D
    marks = db.Column(db.Float, default=1)
    
    def to_dict(self):
        return {
            'id': self.id,
            'quiz_id': self.quiz_id,
            'question_text': self.question_text,
            'option_a': self.option_a,
            'option_b': self.option_b,
            'option_c': self.option_c,
            'option_d': self.option_d,
            'marks': self.marks
        }


class QuizAttempt(db.Model):
    __tablename__ = 'quiz_attempts'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quizzes.id'), nullable=False)
    score = db.Column(db.Float)
    percentage = db.Column(db.Float)
    answers = db.Column(db.JSON)  # Store answers as JSON
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'quiz_id': self.quiz_id,
            'quiz': self.quiz.to_dict() if self.quiz else None,
            'score': self.score,
            'percentage': self.percentage,
            'started_at': self.started_at.isoformat(),
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None
        }


class Assignment(db.Model):
    __tablename__ = 'assignments'

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    due_date = db.Column(db.DateTime, nullable=False)
    total_marks = db.Column(db.Float, default=100)
    duration_minutes = db.Column(db.Integer, default=120)
    status = db.Column(db.String(20), default='Open')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'course': self.course.to_dict() if self.course else None,
            'title': self.title,
            'description': self.description,
            'date': self.due_date.isoformat(),
            'due_date': self.due_date.isoformat(),
            'marks': self.total_marks,
            'total_marks': self.total_marks,
            'duration': self.duration_minutes,
            'duration_minutes': self.duration_minutes,
            'status': self.status,
            'created_at': self.created_at.isoformat()
        }


class Ticket(db.Model):
    __tablename__ = 'tickets'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    ticket_no = db.Column(db.String(50), unique=True, nullable=False)
    category = db.Column(db.String(50))  # Attendance, Fees, Courses, Technical, Other
    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(20), default='Medium')  # Low, Medium, High, Urgent
    status = db.Column(db.String(20), default='Open')  # Open, In Progress, Resolved, Closed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'ticket_no': self.ticket_no,
            'category': self.category,
            'subject': self.subject,
            'description': self.description,
            'priority': self.priority,
            'status': self.status,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None
        }
