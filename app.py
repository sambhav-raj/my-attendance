from flask import Flask, render_template, redirect, url_for, request, flash
from flask_pymongo import PyMongo
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from bson.objectid import ObjectId
import datetime
import os
import cv2
import face_recognition
import numpy as np
import os

# ------------------ FLASK SETUP ------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'thisissecret'
app.config['MONGO_URI'] = "mongodb+srv://saksh:sESMKPdxKc915dum@cluster0.qj9z9l4.mongodb.net/sas?retryWrites=true&w=majority"
app.config['UPLOAD_FOLDER'] = 'static/photos'

mongo = PyMongo(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ------------------ USER CLASS ------------------
class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data['_id'])
        self.name = user_data['name']
        self.email = user_data['email']
        self.role = user_data['role']
        self.approved = user_data['approved']
        self.photo = user_data.get('photo', None)

@login_manager.user_loader
def load_user(user_id):
    try:
        user_data = mongo.db.users.find_one({"_id": ObjectId(user_id)})
        if user_data:
            return User(user_data)
    except:
        return None
    return None

# ------------------ ROUTES ------------------
@app.route('/')
def index():
    return render_template('index.html')

# ---------- REGISTER ----------
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')
        photo = request.files['photo']
        filename = photo.filename
        photo_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        photo.save(photo_path)

        mongo.db.users.insert_one({
            "name": name,
            "email": email,
            "password": password,
            "role": "student",
            "approved": False,
            "photo": photo_path
        })
        flash("Registered! Wait for admin approval.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

# ---------- LOGIN ----------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        # Admin static login
        if email == 'admin@example.com' and password == 'admin123':
            admin_user = mongo.db.users.find_one({"email": email})
            if not admin_user:
                admin_id = mongo.db.users.insert_one({
                    "name": "Admin",
                    "email": email,
                    "password": bcrypt.generate_password_hash(password).decode('utf-8'),
                    "role": "admin",
                    "approved": True
                }).inserted_id
                admin_user = mongo.db.users.find_one({"_id": admin_id})
            login_user(User(admin_user))
            return redirect(url_for('admin_dashboard'))

        user_data = mongo.db.users.find_one({"email": email})
        if user_data and bcrypt.check_password_hash(user_data['password'], password):
            if not user_data['approved']:
                flash("Admin has not approved your account yet.", "danger")
                return redirect(url_for('login'))
            login_user(User(user_data))
            if user_data['role'] == 'faculty':
                return redirect(url_for('faculty_dashboard'))
            elif user_data['role'] == 'student':
                return redirect(url_for('student_dashboard'))
        else:
            flash("Invalid Credentials", "danger")
    return render_template('login.html')

# ---------- LOGOUT ----------
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# ---------- DASHBOARDS ----------
@app.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return "Access Denied"

    pending_users = list(mongo.db.users.find({"approved": False}))
    for user in pending_users:
        user['id_str'] = str(user['_id'])

    classes = list(mongo.db.classes.find())
    
    faculties = list(mongo.db.users.find({"role": "faculty", "approved": True}))
    for fac in faculties:
        fac['id_str'] = str(fac['_id'])

    students = list(mongo.db.users.find({"role": "student", "approved": True}))
    for stu in students:
        stu['id_str'] = str(stu['_id'])

    return render_template('admin_dashboard.html', pending_users=pending_users, classes=classes, faculties=faculties, students=students)



@app.route('/faculty')
@login_required
def faculty_dashboard():
    if current_user.role != 'faculty':
        return "Access Denied"

    classes = list(mongo.db.classes.find({"faculty_id": ObjectId(current_user.id)}))  # Only assigned classes
    attendance_data = {}

    for cls in classes:
        cls['id_str'] = str(cls['_id'])

        att_list = list(mongo.db.attendance.find({"class_id": cls['_id']}))
        for att in att_list:
            student = mongo.db.users.find_one({"_id": att['student_id']})
            att['student_name'] = student['name'] if student else "Unknown"

        attendance_data[cls['id_str']] = att_list

    return render_template('faculty_dashboard.html', classes=classes, attendance_data=attendance_data)


@app.route('/student')
@login_required
def student_dashboard():
    if current_user.role != 'student':
        return "Access Denied"
    today_classes = list(mongo.db.classes.find({"schedule_date": datetime.date.today().strftime("%Y-%m-%d")}))
    return render_template('student_dashboard.html', classes=today_classes)

# ------------------ ADMIN ACTIONS ------------------
@app.route('/approve_user/<user_id>', methods=['POST'])
@login_required
def approve_user(user_id):
    if current_user.role != 'admin':
        return "Access Denied"

    role = request.form.get('role')
    if role not in ['student','faculty']:
        role = 'student'

    mongo.db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"approved": True, "role": role}}
    )
    flash("User approved successfully!", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/create_class', methods=['POST'])
@login_required
def create_class():
    if current_user.role != 'admin':
        return "Access Denied"

    class_name = request.form['class_name']
    schedule_date = request.form['schedule_date']
    schedule_time = request.form['schedule_time']
    faculty_id = request.form['faculty_id']
    student_ids = request.form.getlist('student_ids')  # Get multiple students

    # Insert class with faculty and student list
    mongo.db.classes.insert_one({
        "name": class_name,
        "schedule_date": schedule_date,
        "schedule_time": schedule_time,
        "faculty_id": ObjectId(faculty_id),
        "student_ids": [ObjectId(sid) for sid in student_ids]  # List of ObjectId of students
    })

    flash("Class created with assigned faculty and students!", "success")
    return redirect(url_for('admin_dashboard'))



# ------------------ ATTENDANCE SCANNER WITH FACE RECOGNITION ------------------
@app.route('/attendance_scanner', methods=['GET', 'POST'])
@login_required
def attendance_scanner():
    if current_user.role != 'student':
        return "Access Denied"

    message = None
    today_classes = list(mongo.db.classes.find({"schedule_date": datetime.date.today().strftime("%Y-%m-%d")}))

    if request.method == 'POST':
        class_id = request.form.get('class_id')
        if not class_id:
            message = "Please select a class."
        else:
            # Get student registered photo
            student = mongo.db.users.find_one({"_id": ObjectId(current_user.id)})
            if not student or not student.get('photo'):
                message = "No registered photo found!"
                return render_template('attendance_scanner.html', classes=today_classes, message=message)

            registered_image = face_recognition.load_image_file(student['photo'])
            registered_encoding = face_recognition.face_encodings(registered_image)
            if not registered_encoding:
                message = "Face not found in registered photo."
                return render_template('attendance_scanner.html', classes=today_classes, message=message)
            registered_encoding = registered_encoding[0]

            # Capture from webcam
            cap = cv2.VideoCapture(0)
            ret, frame = cap.read()
            cap.release()
            cv2.destroyAllWindows()

            if not ret:
                message = "Failed to capture image from camera."
            else:
                captured_encoding = face_recognition.face_encodings(frame)
                if not captured_encoding:
                    message = "No face detected. Please try again."
                else:
                    captured_encoding = captured_encoding[0]
                    match = face_recognition.compare_faces([registered_encoding], captured_encoding)[0]
                    if match:
                        # Check if already marked
                        existing = mongo.db.attendance.find_one({
                            "student_id": ObjectId(current_user.id),
                            "class_id": ObjectId(class_id)
                        })
                        if not existing:
                            mongo.db.attendance.insert_one({
                                "student_id": ObjectId(current_user.id),
                                "class_id": ObjectId(class_id),
                                "status": "Present",
                                "timestamp": datetime.datetime.utcnow()
                            })
                            message = "Attendance marked successfully!"
                        else:
                            message = "Attendance already marked."
                    else:
                        message = "Face did not match! Attendance not marked."

    return render_template('attendance_scanner.html', classes=today_classes, message=message)

# ------------------ RUN APP ------------------
if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
