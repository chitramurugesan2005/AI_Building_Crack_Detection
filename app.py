from flask import Flask, request, jsonify, send_file, session
from flask_cors import CORS
import subprocess
import os
import glob
import mysql.connector
import uuid
import mimetypes
import sys


app = Flask(__name__, static_folder='frontend', static_url_path='')
app.secret_key = 'crackdetection123'
CORS(app)

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Database connection
def get_db():
    return mysql.connector.connect(
        host='localhost',
        user='root',
        password='Chitra@2005',
        database='crackdetection'
    )

# Home route
@app.route('/')
def home():
    return app.send_static_file('login.html')

# Signup route
@app.route('/signup', methods=['POST'])
def signup():
    data = request.get_json()
    name = data['name']
    email = data['email']
    password = data['password']

    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                      (name, email, password))
        db.commit()
        return jsonify({'success': True, 'message': 'Account created!'})
    except mysql.connector.IntegrityError:
        return jsonify({'success': False, 'message': 'Email already exists!'})
    finally:
        db.close()

# Login route
@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data['email']
    password = data['password']

    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT name FROM users WHERE email=%s AND password=%s",
                  (email, password))
    user = cursor.fetchone()
    db.close()

    if user:
        return jsonify({'success': True, 'name': user[0]})
    else:
        return jsonify({'success': False, 'message': 'Invalid credentials!'})

# Detect route
@app.route('/detect', methods=['POST'])
def detect():
    if 'image' not in request.files:
        return jsonify({'error': 'No image uploaded'}), 400

    file = request.files['image']
    email = request.form.get('email', 'unknown')

    # Give unique name to each uploaded image
    unique_name = str(uuid.uuid4()) + os.path.splitext(file.filename)[1]
    filepath = os.path.join(UPLOAD_FOLDER, unique_name)
    file.save(filepath)

    # Unique output folder for each detection
    output_folder = 'results/' + str(uuid.uuid4())

    # ✅ Run YOLOv5 detection
    subprocess.run([
        sys.executable,
        'yolov5_project/yolov5/detect.py',
        '--weights', 'yolov5_project/yolov5/runs/train/exp5/weights/best.pt',
        '--img', '640',
        '--conf', '0.1',
        '--source', filepath,
        '--project', output_folder,
        '--name', 'output',
        '--save-txt',
        '--exist-ok'
    ], check=True)

    # ✅ PASTE YOUR CODE HERE — after subprocess.run
    result_images = glob.glob(
    os.path.join(output_folder, 'output', unique_name)
)
    if result_images:
        # Check if any crack was detected
        label_files = glob.glob(output_folder + '/output/labels/*.txt')

        crack_detected = False
        if label_files:
            for lf in label_files:
                if os.path.getsize(lf) > 0:
                    crack_detected = True
                    break

        # Save to database
        db = get_db()
        cursor = db.cursor()
        result_text = 'crack detected' if crack_detected else 'no crack detected'
        cursor.execute("INSERT INTO detections (user_email, image_name, result) VALUES (%s, %s, %s)",
                      (email, file.filename, result_text))
        db.commit()
        db.close()

        if crack_detected:
            return send_file(result_images[0], mimetype='image/jpeg')
        else:
            return jsonify({'result': 'no_crack'})
    else:
        return jsonify({'error': 'Detection failed'}), 500
if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)