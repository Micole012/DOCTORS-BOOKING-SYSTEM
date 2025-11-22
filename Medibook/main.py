import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, jsonify, flash, session
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# Initialize SQLAlchemy
db = SQLAlchemy()

def create_app():
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.secret_key = "supersecretkey"  # Change in production

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'medibook.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    # --- MODELS ---
    class Doctor(db.Model):
        id = db.Column(db.Integer, primary_key=True)
        name = db.Column(db.String(100), nullable=False)
        specialty = db.Column(db.String(100), nullable=False)
        rating = db.Column(db.Float, default=0.0)

    class Appointment(db.Model):
        id = db.Column(db.Integer, primary_key=True)
        patient_name = db.Column(db.String(100), nullable=False)
        date = db.Column(db.String(50), nullable=False)
        time = db.Column(db.String(50), nullable=False)
        doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
        doctor = db.relationship('Doctor', backref='appointments')
        # persistent status: 'upcoming' (default), 'done', or other states later
        status = db.Column(db.String(20), default='upcoming')

    class User(db.Model):
        id = db.Column(db.Integer, primary_key=True)
        username = db.Column(db.String(100), unique=True, nullable=False)
        email = db.Column(db.String(120), unique=True, nullable=False)
        password_hash = db.Column(db.String(255), nullable=False)
        role = db.Column(db.String(20), default="user")
        # optional link to a Doctor record for doctor users
        doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=True)
        doctor = db.relationship('Doctor', backref='users')

        def set_password(self, password):
            self.password_hash = generate_password_hash(password)

        def check_password(self, password):
            return check_password_hash(self.password_hash, password)

    # --- DECORATORS ---
    def login_required(role=None):
        def decorator(f):
            @wraps(f)
            def wrapped(*args, **kwargs):
                if 'user_id' not in session:
                    flash('Please log in first.', 'error')
                    return redirect(url_for('login'))
                if role and session.get('role') != role:
                    flash('Access denied!', 'error')
                    return redirect(url_for('home'))
                return f(*args, **kwargs)
            return wrapped
        return decorator

    # --- ROUTES ---
    @app.route('/')
    def home():
        user = None
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
            # Auto-redirect admin to admin dashboard
            if user.role == 'admin':
                return redirect(url_for('admin'))
        return render_template('home.html', user=user)

    @app.route('/signup', methods=['GET', 'POST'])
    def signup():
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            password = request.form.get('password')

            existing_user = User.query.filter((User.username == username) | (User.email == email)).first()
            if existing_user:
                flash('Username or email already exists!', 'error')
                return redirect(url_for('signup'))

            new_user = User(username=username, email=email)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()

            # Auto-login after successful signup
            session['user_id'] = new_user.id
            session['role'] = new_user.role
            flash('Account created and logged in!', 'success')
            # Redirect admin to admin dashboard, users to home
            if new_user.role == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('home'))

        return render_template('signup.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form.get('email')
            password = request.form.get('password')
            user = User.query.filter_by(email=email).first()

            if user and user.check_password(password):
                session['user_id'] = user.id
                session['role'] = user.role
                flash(f'Welcome, {user.username}!', 'success')
                # Auto-redirect admin
                if user.role == 'admin':
                    return redirect(url_for('admin'))
                return redirect(url_for('home'))
            else:
                flash('Invalid email or password!', 'error')
                return redirect(url_for('login'))
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('You have been logged out.', 'info')
        return redirect(url_for('home'))

    @app.route('/doctors')
    def doctors_page():
        doctors = Doctor.query.all()
        return render_template('doctors.html', doctors=doctors)

    @app.route('/doctor/<int:doctor_id>/schedule')
    def doctor_schedule(doctor_id):
        doctor = Doctor.query.get_or_404(doctor_id)
        # Fetch appointments
        appointments = Appointment.query.filter_by(doctor_id=doctor_id).all()

        # Parse and attach transient attributes:
        # - status: prefer DB 'status' if it's 'done', otherwise compute from date/time
        # - _parsed_dt: parsed datetime or None
        # - can_mark_done: True if admin may mark this appointment done (i.e., appointment time <= now and not already done)
        parsed = []
        for a in appointments:
            db_status = (getattr(a, 'status', '') or '').lower()
            parsed_dt = None
            try:
                parsed_dt = datetime.strptime(f"{a.date} {a.time}", "%Y-%m-%d %H:%M")
            except Exception:
                parsed_dt = None

            # Determine status: DB 'done' takes precedence
            if db_status == 'done':
                status = 'done'
            else:
                status = 'upcoming'
                if parsed_dt and parsed_dt <= datetime.now():
                    status = 'done'

            setattr(a, 'status', status)
            setattr(a, '_parsed_dt', parsed_dt)
            setattr(a, 'can_mark_done', (status != 'done' and parsed_dt is not None and parsed_dt <= datetime.now()))
            parsed.append(a)

        # sort: earliest first (placing unparsable items at the end)
        parsed.sort(key=lambda x: x._parsed_dt or datetime.max)

        return render_template('doctor_schedule.html', doctor=doctor, appointments=parsed)

    @app.route('/features')
    def features():
        return render_template('features.html')

    @app.route('/about')
    def about():
        return render_template('about.html')

    @app.route('/contact')
    def contact():
        return render_template('contact.html')

    @app.route('/appointments', methods=['GET', 'POST'])
    def appointments():
        doctor_id = request.args.get('doctor_id') or request.form.get('doctor_id')
        selected_doctor = Doctor.query.get(doctor_id) if doctor_id else None

        if request.method == 'POST' and selected_doctor:
            patient_name = request.form.get('patient_name')
            date = request.form.get('date')
            time = request.form.get('time')

            appointment = Appointment(
                patient_name=patient_name,
                date=date,
                time=time,
                doctor=selected_doctor
            )
            db.session.add(appointment)
            db.session.commit()

            return render_template(
                'appointments.html',
                doctor=selected_doctor,
                confirmed=True,
                date=date,
                time=time,
                patient_name=patient_name
            )

        return render_template('appointments.html', doctor=selected_doctor)

    @app.route('/doctor-dashboard')
    @login_required(role='doctor')
    def doctor_dashboard():
        # show schedule for the logged-in doctor user
        user = User.query.get(session['user_id'])
        if not user:
            flash('User not found.', 'error')
            return redirect(url_for('login'))

        if not getattr(user, 'doctor_id', None):
            # not linked to a Doctor record yet — show list of doctors for reference
            doctors = Doctor.query.all()
            return render_template('doctor_dashboard.html', user=user, doctor=None, appointments=[], doctors=doctors)

        doctor = Doctor.query.get_or_404(user.doctor_id)
        appointments = Appointment.query.filter_by(doctor_id=doctor.id).order_by(Appointment.date, Appointment.time).all()
        return render_template('doctor_dashboard.html', user=user, doctor=doctor, appointments=appointments)

    @app.route('/admin')
    @login_required(role='admin')
    def admin():
        user = User.query.get(session['user_id'])
        doctors = Doctor.query.all()
        appointments = Appointment.query.all()
        users = User.query.all()
        return render_template('admin.html', user=user, doctors=doctors, appointments=appointments, users=users)

    @app.route('/appointments/<int:appointment_id>/mark_done', methods=['POST'])
    @login_required()
    def mark_appointment_done(appointment_id):
        appt = Appointment.query.get_or_404(appointment_id)
        # only allow marking done if appointment datetime has already occurred
        try:
            appt_dt = datetime.strptime(f"{appt.date} {appt.time}", "%Y-%m-%d %H:%M")
        except Exception:
            flash('Cannot determine appointment datetime; cannot mark as done.', 'error')
            return redirect(url_for('doctor_schedule', doctor_id=appt.doctor_id))

        if appt_dt > datetime.now():
            flash('Cannot mark appointment as done before it has occurred.', 'error')
            return redirect(url_for('doctor_schedule', doctor_id=appt.doctor_id))

        # Authorization: admin may mark any appointment; doctor may mark only their own
        role = session.get('role')
        if role == 'admin':
            allowed = True
        elif role == 'doctor':
            user = User.query.get(session.get('user_id'))
            allowed = user and getattr(user, 'doctor_id', None) == appt.doctor_id
        else:
            allowed = False

        if not allowed:
            flash('You are not authorized to mark this appointment.', 'error')
            return redirect(url_for('doctor_schedule', doctor_id=appt.doctor_id))

        appt.status = 'done'
        db.session.commit()
        flash('Appointment marked as done.', 'success')
        # redirect back to the doctor's schedule page
        return redirect(url_for('doctor_schedule', doctor_id=appt.doctor_id))

    @app.route('/doctor-dashboard/link/<int:doctor_id>', methods=['POST'])
    @login_required(role='doctor')
    def link_doctor_profile(doctor_id):
        # let a logged-in doctor user link their account to a Doctor record
        user = User.query.get(session['user_id'])
        if not user:
            flash('User not found.', 'error')
            return redirect(url_for('login'))

        doc = Doctor.query.get_or_404(doctor_id)
        user.doctor_id = doc.id
        db.session.commit()
        flash(f'Your account is now linked to {doc.name}.', 'success')
        return redirect(url_for('doctor_dashboard'))

    # --- ADMIN USER MANAGEMENT ROUTES ---
    @app.route('/admin/users/create', methods=['POST'])
    @login_required(role='admin')
    def admin_create_user():
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role') or 'user'
        doctor_id = request.form.get('doctor_id')

        if not username or not email or not password:
            flash('Username, email and password are required.', 'error')
            return redirect(url_for('admin'))

        existing = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing:
            flash('Username or email already exists.', 'error')
            return redirect(url_for('admin'))

        new_user = User(username=username, email=email, role=role)
        if doctor_id:
            try:
                new_user.doctor_id = int(doctor_id)
            except Exception:
                pass
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        flash('User created successfully.', 'success')
        return redirect(url_for('admin'))

    @app.route('/admin/users/<int:user_id>/edit', methods=['POST'])
    @login_required(role='admin')
    def admin_edit_user(user_id):
        user_obj = User.query.get_or_404(user_id)
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role') or user_obj.role
        doctor_id = request.form.get('doctor_id')

        if username:
            user_obj.username = username
        if email:
            user_obj.email = email
        if role:
            user_obj.role = role
        if doctor_id is not None:
            try:
                user_obj.doctor_id = int(doctor_id) if doctor_id != '' else None
            except Exception:
                pass
        if password:
            user_obj.set_password(password)

        db.session.commit()
        flash('User updated successfully.', 'success')
        return redirect(url_for('admin'))

    @app.route('/admin/users/<int:user_id>/delete', methods=['POST'])
    @login_required(role='admin')
    def admin_delete_user(user_id):
        # Prevent deleting self
        if session.get('user_id') == user_id:
            flash('You cannot delete your own account.', 'error')
            return redirect(url_for('admin'))

        user_obj = User.query.get_or_404(user_id)
        db.session.delete(user_obj)
        db.session.commit()
        flash('User deleted.', 'info')
        return redirect(url_for('admin'))

    @app.route('/search', methods=['GET'])
    def search():
        query = request.args.get('query', '').lower()
        if not query:
            return jsonify([])

        results = Doctor.query.filter(
            (Doctor.name.ilike(f'%{query}%')) |
            (Doctor.specialty.ilike(f'%{query}%'))
        ).all()

        return jsonify([{"id": d.id, "name": d.name, "specialty": d.specialty, "rating": d.rating} for d in results])

    @app.route('/health')
    def health():
        return {'status': 'ok'}

    # --- DATABASE INIT ---
    with app.app_context():
        db.create_all()
        # Ensure DB has required columns for new features (idempotent PRAGMA checks)
        try:
            from sqlalchemy import text
            with db.engine.connect() as conn:
                # appointment.status
                res = conn.execute(text("PRAGMA table_info('appointment');"))
                cols = [row[1] for row in res.fetchall()]
                if 'status' not in cols:
                    conn.execute(text("ALTER TABLE appointment ADD COLUMN status VARCHAR(20) DEFAULT 'upcoming';"))
                    print('✅ Added missing `status` column to appointment table')

                # user.doctor_id
                res2 = conn.execute(text("PRAGMA table_info('user');"))
                user_cols = [row[1] for row in res2.fetchall()]
                if 'doctor_id' not in user_cols:
                    conn.execute(text("ALTER TABLE user ADD COLUMN doctor_id INTEGER;"))
                    print('✅ Added missing `doctor_id` column to user table')
        except Exception as e:
            print('⚠️ Could not run PRAGMA/ALTER checks automatically; run migrations manually')
            print('   error:', e)
        if Doctor.query.count() == 0:
            sample_doctors = [
                Doctor(name="Dr. Mary Jane Lirazan", specialty="Cardiologist", rating=4.8),
                Doctor(name="Dr. Maria Loicel Patagoc", specialty="Dermatologist", rating=4.9),
                Doctor(name="Dr. Anne Cheannypril Molejon", specialty="Neurologist", rating=4.7)
            ]
            db.session.bulk_save_objects(sample_doctors)
            db.session.commit()

        admin_email = "admin@medibook.com"
        admin_user = User.query.filter_by(email=admin_email).first()
        if not admin_user:
            admin_user = User(username="admin", email=admin_email, role="admin")
            admin_user.set_password("admin123")
            db.session.add(admin_user)
            db.session.commit()
            print("✅ Default admin account created: admin@medibook.com / admin123")

        # Provide `doctors` list to doctor_dashboard when user not linked
        # (templates expect `doctors` for rendering doctor list when not linked)

    return app

if __name__ == '__main__':
    app = create_app()
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('FLASK_PORT', '5000'))
    app.run(host=host, port=port, debug=debug)
