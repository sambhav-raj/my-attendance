from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
from flask_sqlalchemy import SQLAlchemy
import face_recognition
import os
import datetime
import pandas as pd

app = Flask(__name__)
app.secret_key = "supersecretkey"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['UPLOAD_FOLDER'] = 'static/photos'
db = SQLAlchemy(app)

# ---------------- Models ---------------- #
class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    photo_filename = db.Column(db.String(100), nullable=False)
with app.app_context():
    db.create_all()


# ---------------- Routes ---------------- #
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        photo = request.files['photo']

        if photo.filename == '':
            flash('Please upload a photo!', 'danger')
            return redirect(request.url)

        filename = photo.filename
        photo_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        photo.save(photo_path)

        new_student = Student(name=name, email=email, photo_filename=filename)
        db.session.add(new_student)
        db.session.commit()
        flash(f'Student {name} registered successfully!', 'success')
        return redirect(url_for('index'))

    return render_template('register.html')


@app.route('/attendance', methods=['GET', 'POST'])
def attendance():
    if request.method == 'POST':
        uploaded_photo = request.files['photo']
        img = face_recognition.load_image_file(uploaded_photo)
        uploaded_encodings = face_recognition.face_encodings(img)

        if not uploaded_encodings:
            return jsonify({'success': False, 'message': 'No face detected!'})

        uploaded_encoding = uploaded_encodings[0]
        students = Student.query.all()
        for student in students:
            student_img_path = os.path.join(app.config['UPLOAD_FOLDER'], student.photo_filename)
            student_img = face_recognition.load_image_file(student_img_path)
            student_encoding = face_recognition.face_encodings(student_img)[0]

            result = face_recognition.compare_faces([student_encoding], uploaded_encoding, tolerance=0.6)
            if result[0]:
                timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                record = pd.DataFrame([[student.name, student.email, timestamp]], columns=['Name','Email','Timestamp'])
                if not os.path.exists('attendance.csv'):
                    record.to_csv('attendance.csv', index=False)
                else:
                    record.to_csv('attendance.csv', mode='a', header=False, index=False)

                return jsonify({'success': True, 'message': f'Attendance marked for {student.name}'})

        return jsonify({'success': False, 'message': 'Face not recognized!'})

    return render_template('attendance.html')


@app.route('/admin')
def admin_dashboard():
    students = Student.query.all()
    attendance_df = pd.read_csv('attendance.csv') if os.path.exists('attendance.csv') else pd.DataFrame(columns=['Name','Email','Timestamp'])
    if not attendance_df.empty:
        attendance_df['Date'] = pd.to_datetime(attendance_df['Timestamp']).dt.date
        attendance_by_date = attendance_df.groupby('Date')
    else:
        attendance_by_date = {}
    return render_template('admin.html', students=students, attendance_by_date=attendance_by_date)


@app.route('/delete/<int:id>')
def delete_student(id):
    student = Student.query.get_or_404(id)
    photo_path = os.path.join(app.config['UPLOAD_FOLDER'], student.photo_filename)
    if os.path.exists(photo_path):
        os.remove(photo_path)
    db.session.delete(student)
    db.session.commit()
    flash('Student removed successfully!', 'success')
    return redirect(url_for('admin_dashboard'))


if __name__ == '__main__':
    app.run(debug=True)
