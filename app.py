import os, json, random
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-change-me')

DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql+psycopg2://', 1)
elif DATABASE_URL.startswith('postgresql://'):
    DATABASE_URL = DATABASE_URL.replace('postgresql://', 'postgresql+psycopg2://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL or 'sqlite:///miyar_exam.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='student')


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(120), nullable=False)
    grade = db.Column(db.String(80), nullable=False)
    topic = db.Column(db.String(120), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.Text, nullable=False)
    option_b = db.Column(db.Text, nullable=False)
    option_c = db.Column(db.Text, nullable=False)
    option_d = db.Column(db.Text, nullable=False)
    correct_answer = db.Column(db.String(1), nullable=False)


class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(120), nullable=False)
    grade = db.Column(db.String(80), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    question_count = db.Column(db.Integer, nullable=False)
    easy_count = db.Column(db.Integer, default=0)
    medium_count = db.Column(db.Integer, default=0)
    hard_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class Attempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id', ondelete='CASCADE'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    started_at = db.Column(db.DateTime, nullable=False)
    submitted_at = db.Column(db.DateTime, nullable=True)
    score = db.Column(db.Integer, default=0)
    total = db.Column(db.Integer, default=0)
    answers_json = db.Column(db.Text, default='{}')
    question_ids_json = db.Column(db.Text, default='[]')
    option_orders_json = db.Column(db.Text, default='{}')

    __table_args__ = (db.UniqueConstraint('exam_id', 'student_id', name='uq_exam_student'),)

    exam = db.relationship('Exam')
    student = db.relationship('User')


def now_utc():
    return datetime.now(timezone.utc)


def login_required(role=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash('غير مسموح لك بالدخول إلى هذه الصفحة.', 'danger')
                return redirect(url_for('index'))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def choose_questions(exam):
    selected = []
    used = set()
    requested = [('Easy', exam.easy_count), ('Medium', exam.medium_count), ('Hard', exam.hard_count)]
    for difficulty, count in requested:
        if count <= 0:
            continue
        pool = Question.query.filter_by(subject=exam.subject, grade=exam.grade, difficulty=difficulty).all()
        random.shuffle(pool)
        for q in pool[:count]:
            if q.id not in used:
                selected.append(q); used.add(q.id)
    if len(selected) < exam.question_count:
        pool = Question.query.filter_by(subject=exam.subject, grade=exam.grade).all()
        random.shuffle(pool)
        for q in pool:
            if q.id not in used:
                selected.append(q); used.add(q.id)
            if len(selected) >= exam.question_count:
                break
    return selected[:exam.question_count]


def seed_database():
    db.create_all()
    if not User.query.filter_by(role='admin').first():
        admin_password = os.environ.get('ADMIN_PASSWORD', 'admin123')
        db.session.add(User(username='admin', full_name='System Administrator', role='admin', password_hash=generate_password_hash(admin_password)))
    if Question.query.count() == 0:
        samples = [
            ('Mathematics','Grade 10','Algebra','Easy','What is 5 × 6?','20','25','30','35','C'),
            ('Mathematics','Grade 10','Algebra','Easy','What is 12 + 8?','18','20','22','24','B'),
            ('Mathematics','Grade 10','Geometry','Medium','A triangle has angles 50° and 60°. What is the third angle?','60°','70°','80°','90°','B'),
            ('Mathematics','Grade 10','Algebra','Medium','If 3x = 21, what is x?','6','7','8','9','B'),
            ('Mathematics','Grade 10','Geometry','Hard','A square has an area of 144 cm². What is its perimeter?','36 cm','48 cm','72 cm','144 cm','B'),
            ('Science','Grade 10','Physics','Easy','What is the SI unit of force?','Joule','Watt','Newton','Pascal','C'),
            ('Science','Grade 10','Physics','Medium','Which quantity is calculated as distance divided by time?','Force','Speed','Mass','Energy','B'),
            ('Science','Grade 10','Biology','Easy','Which organ pumps blood around the body?','Lung','Brain','Heart','Liver','C'),
            ('Science','Grade 10','Chemistry','Hard','What is the chemical symbol for sodium?','So','Na','S','N','B'),
            ('Computer Science','Grade 10','ICT','Easy','Which device commonly connects a computer to a network wirelessly?','Router','Printer','Scanner','Projector','A'),
        ]
        for row in samples:
            db.session.add(Question(subject=row[0], grade=row[1], topic=row[2], difficulty=row[3], question_text=row[4], option_a=row[5], option_b=row[6], option_c=row[7], option_d=row[8], correct_answer=row[9]))
    if Exam.query.count() == 0:
        db.session.add(Exam(title='Sample Mathematics Test', subject='Mathematics', grade='Grade 10', duration_minutes=30, question_count=5, easy_count=2, medium_count=2, hard_count=1))
    db.session.commit()


@app.context_processor
def common_context():
    return {'current_user': session.get('full_name'), 'role': session.get('role')}


@app.route('/')
def index():
    if session.get('role') == 'admin':
        return redirect(url_for('admin_dashboard'))
    if session.get('role') == 'student':
        return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear()
            session['user_id'] = user.id
            session['full_name'] = user.full_name
            session['role'] = user.role
            return redirect(url_for('index'))
        flash('اسم المستخدم أو كلمة المرور غير صحيحة.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))


@app.route('/admin')
@login_required('admin')
def admin_dashboard():
    stats = {
        'questions': Question.query.count(),
        'students': User.query.filter_by(role='student').count(),
        'exams': Exam.query.count(),
        'attempts': Attempt.query.filter(Attempt.submitted_at.isnot(None)).count()
    }
    exams = Exam.query.order_by(Exam.id.desc()).all()
    return render_template('admin_dashboard.html', stats=stats, exams=exams)


@app.route('/admin/questions', methods=['GET', 'POST'])
@login_required('admin')
def questions():
    if request.method == 'POST':
        q = Question(subject=request.form['subject'].strip(), grade=request.form['grade'].strip(), topic=request.form['topic'].strip(), difficulty=request.form['difficulty'], question_text=request.form['question_text'].strip(), option_a=request.form['option_a'].strip(), option_b=request.form['option_b'].strip(), option_c=request.form['option_c'].strip(), option_d=request.form['option_d'].strip(), correct_answer=request.form['correct_answer'])
        db.session.add(q); db.session.commit(); flash('تمت إضافة السؤال بنجاح.', 'success'); return redirect(url_for('questions'))
    rows = Question.query.order_by(Question.id.desc()).all()
    return render_template('questions.html', questions=rows)


@app.route('/admin/questions/delete/<int:q_id>', methods=['POST'])
@login_required('admin')
def delete_question(q_id):
    q = db.session.get(Question, q_id)
    if q:
        db.session.delete(q); db.session.commit(); flash('تم حذف السؤال.', 'success')
    return redirect(url_for('questions'))


@app.route('/admin/students', methods=['GET', 'POST'])
@login_required('admin')
def students():
    if request.method == 'POST':
        username = request.form['username'].strip()
        if User.query.filter_by(username=username).first():
            flash('اسم المستخدم موجود بالفعل.', 'danger')
        else:
            db.session.add(User(username=username, full_name=request.form['full_name'].strip(), role='student', password_hash=generate_password_hash(request.form['password'])))
            db.session.commit(); flash('تم إنشاء حساب الطالب.', 'success')
        return redirect(url_for('students'))
    rows = User.query.filter_by(role='student').order_by(User.id.desc()).all()
    return render_template('students.html', students=rows)


@app.route('/admin/exams/new', methods=['GET', 'POST'])
@login_required('admin')
def new_exam():
    if request.method == 'POST':
        try:
            count = int(request.form['question_count']); easy = int(request.form.get('easy_count', 0)); medium = int(request.form.get('medium_count', 0)); hard = int(request.form.get('hard_count', 0)); duration = int(request.form['duration_minutes'])
            if count < 1 or duration < 1 or easy + medium + hard != count:
                raise ValueError
            exam = Exam(title=request.form['title'].strip(), subject=request.form['subject'].strip(), grade=request.form['grade'].strip(), duration_minutes=duration, question_count=count, easy_count=easy, medium_count=medium, hard_count=hard)
            db.session.add(exam); db.session.commit(); flash('تم إنشاء الاختبار.', 'success'); return redirect(url_for('admin_dashboard'))
        except ValueError:
            flash('راجع عدد الأسئلة والمدة وتوزيع مستوى الصعوبة.', 'danger')
    return render_template('new_exam.html')


@app.route('/admin/results')
@login_required('admin')
def results():
    rows = Attempt.query.filter(Attempt.submitted_at.isnot(None)).order_by(Attempt.id.desc()).all()
    return render_template('results.html', results=rows)


@app.route('/student')
@login_required('student')
def student_dashboard():
    exams = Exam.query.order_by(Exam.id.desc()).all()
    attempts = {a.exam_id: a for a in Attempt.query.filter_by(student_id=session['user_id']).all()}
    return render_template('student_dashboard.html', exams=exams, attempts=attempts)


@app.route('/student/exam/<int:exam_id>/start')
@login_required('student')
def start_exam(exam_id):
    exam = db.session.get(Exam, exam_id)
    if not exam:
        flash('الاختبار غير موجود.', 'danger'); return redirect(url_for('student_dashboard'))
    existing = Attempt.query.filter_by(exam_id=exam_id, student_id=session['user_id']).first()
    if existing:
        if existing.submitted_at:
            return redirect(url_for('student_result', attempt_id=existing.id))
        return redirect(url_for('take_exam', attempt_id=existing.id))
    qs = choose_questions(exam)
    if len(qs) < exam.question_count:
        flash(f'لا يوجد عدد كافٍ من الأسئلة لهذا الاختبار. المطلوب {exam.question_count} والمتاح {len(qs)}.', 'danger')
        return redirect(url_for('student_dashboard'))
    option_orders = {}
    for q in qs:
        labels = ['A', 'B', 'C', 'D']; random.shuffle(labels); option_orders[str(q.id)] = labels
    attempt = Attempt(exam_id=exam.id, student_id=session['user_id'], started_at=now_utc(), total=len(qs), question_ids_json=json.dumps([q.id for q in qs]), option_orders_json=json.dumps(option_orders))
    db.session.add(attempt); db.session.commit()
    return redirect(url_for('take_exam', attempt_id=attempt.id))


def get_attempt(attempt_id):
    return Attempt.query.filter_by(id=attempt_id, student_id=session['user_id']).first()


@app.route('/student/exam/<int:attempt_id>', methods=['GET', 'POST'])
@login_required('student')
def take_exam(attempt_id):
    attempt = get_attempt(attempt_id)
    if not attempt:
        return redirect(url_for('student_dashboard'))
    if attempt.submitted_at:
        return redirect(url_for('student_result', attempt_id=attempt.id))
    exam = attempt.exam
    question_ids = json.loads(attempt.question_ids_json)
    orders = json.loads(attempt.option_orders_json)
    questions = [db.session.get(Question, qid) for qid in question_ids]
    questions = [q for q in questions if q]
    deadline = attempt.started_at + timedelta(minutes=exam.duration_minutes)
    if now_utc() >= deadline:
        return finalize_attempt(attempt, questions, {})
    if request.method == 'POST':
        answers = {str(q.id): request.form.get(f'q_{q.id}', '') for q in questions}
        return finalize_attempt(attempt, questions, answers)
    remaining = max(0, int((deadline - now_utc()).total_seconds()))
    return render_template('take_exam.html', attempt=attempt, exam=exam, questions=questions, orders=orders, remaining=remaining)


@app.route('/student/exam/<int:attempt_id>/autosave', methods=['POST'])
@login_required('student')
def autosave(attempt_id):
    attempt = get_attempt(attempt_id)
    if not attempt or attempt.submitted_at:
        return jsonify({'ok': False}), 403
    payload = request.get_json(silent=True) or {}
    attempt.answers_json = json.dumps(payload.get('answers', {}))
    db.session.commit()
    return jsonify({'ok': True})


def finalize_attempt(attempt, questions, answers):
    if attempt.submitted_at:
        return redirect(url_for('student_result', attempt_id=attempt.id))
    if not answers and attempt.answers_json:
        answers = json.loads(attempt.answers_json)
    score = sum(1 for q in questions if answers.get(str(q.id)) == q.correct_answer)
    attempt.answers_json = json.dumps(answers)
    attempt.score = score
    attempt.submitted_at = now_utc()
    db.session.commit()
    return redirect(url_for('student_result', attempt_id=attempt.id))


@app.route('/student/result/<int:attempt_id>')
@login_required('student')
def student_result(attempt_id):
    attempt = get_attempt(attempt_id)
    if not attempt:
        return redirect(url_for('student_dashboard'))
    percentage = round((attempt.score / attempt.total) * 100) if attempt.total else 0
    return render_template('student_result.html', attempt=attempt, percentage=percentage)


with app.app_context():
    seed_database()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
