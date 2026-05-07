from flask import Flask, render_template, request, redirect, url_for, session, Response, jsonify
import sqlite3
import cv2
import torch
import numpy as np
import threading
import os
import time

app = Flask(__name__)
app.secret_key = "smart_collision_secret"

# Global state for communication between video feed and frontend
alert_state = {
    "level": "GREEN",
    "object": "None",
    "distance_label": "FAR"
}
state_lock = threading.Lock()

# Set up local cache for model to save inside project folder
os.makedirs('models', exist_ok=True)
torch.hub.set_dir('models')

# Load YOLOv5 model
print("Loading YOLOv5 model...")
model = None
try:
    # Try loading from local weights first if available to save time
    if os.path.exists('yolov5s.pt'):
        print("Loading YOLOv5 from local yolov5s.pt...")
        # We still use hub to get the architecture/AutoShape but point to local file
        model = torch.hub.load('ultralytics/yolov5', 'custom', path='yolov5s.pt', trust_repo=True)
    else:
        print("Downloading YOLOv5 model from hub...")
        model = torch.hub.load('ultralytics/yolov5', 'yolov5s', pretrained=True, trust_repo=True)
    
    if model:
        model.conf = 0.4  # Default confidence threshold
        print("Model loaded successfully.")
except Exception as e:
    print(f"Error loading model: {e}")

# TARGET CLASSES: 0: person, 1: bicycle, 2: car, 3: motorcycle, 5: bus, 7: truck
TARGET_CLASSES = [0, 1, 2, 3, 5, 7]

class VideoCamera:
    def __init__(self):
        self.video = cv2.VideoCapture(0)
        self.lock = threading.Lock()
        if not self.video.isOpened():
            print("Error: Could not open camera.")
            
    def __del__(self):
        if self.video.isOpened():
            self.video.release()

    def get_frame(self):
        with self.lock:
            success, frame = self.video.read()
            if not success:
                return None
            return frame

# Global camera instance
global_camera = VideoCamera()

def init_db():
    """Initialize the SQLite database for user authentication."""
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        try:
            conn = sqlite3.connect('database.db')
            c = conn.cursor()
            c.execute('INSERT INTO users (username, email, password) VALUES (?, ?, ?)', (username, email, password))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return render_template('signup.html', error="Email already exists!")
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE email=? AND password=?', (email, password))
        user = c.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error="Invalid credentials!")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['username'])

def generate_frames():
    """Generator function to stream video frames and run object detection."""
    global alert_state
    
    while True:
        frame = global_camera.get_frame()
        if frame is None:
            time.sleep(0.1)
            continue
        
        if model:
            # YOLOv5 handles BGR to RGB conversion internally when passed a numpy array
            results = model(frame)
            df = results.pandas().xyxy[0]
            
            # Filter by target classes (vehicles/people) and confidence
            detections = df[(df['class'].isin(TARGET_CLASSES))]
            
            current_level = "GREEN"
            current_distance = "FAR"
            detected_object = "None"
            max_ratio = 0
            
            frame_h, frame_w, _ = frame.shape
            
            for index, row in detections.iterrows():
                x1, y1, x2, y2 = int(row['xmin']), int(row['ymin']), int(row['xmax']), int(row['ymax'])
                name = row['name']
                
                # Distance estimation logic based on bounding box height relative to frame height
                h = y2 - y1
                ratio = h / frame_h
                
                if ratio > max_ratio:
                    max_ratio = ratio
                    detected_object = name
                
                # Define colors based on distance ratio (BGR format for OpenCV)
                if ratio > 0.6:
                    box_color = (0, 0, 255) # RED
                elif ratio > 0.3:
                    box_color = (0, 255, 255) # YELLOW
                else:
                    box_color = (0, 255, 0) # GREEN
                    
                # Draw bounding box
                cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
                
                # Draw label background and text
                (tw, th), _ = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                cv2.rectangle(frame, (x1, y1 - 25), (x1 + tw, y1), box_color, -1)
                cv2.putText(frame, name, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

            # Update alert state
            if max_ratio > 0.6:
                current_level = "RED"
                current_distance = "NEAR"
            elif max_ratio > 0.3:
                current_level = "YELLOW"
                current_distance = "MEDIUM"
            else:
                if detected_object != "None":
                    current_level = "GREEN"
                    current_distance = "FAR"
                else:
                    current_level = "GREEN"
                    current_distance = "FAR"
                    detected_object = "None"
            
            with state_lock:
                alert_state['level'] = current_level
                alert_state['object'] = detected_object
                alert_state['distance_label'] = current_distance
        
        # Encode frame as JPEG
        ret, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/status')
def status():
    """Endpoint for the frontend to poll the current alert status."""
    with state_lock:
        return jsonify(alert_state)

if __name__ == '__main__':
    # threaded=True is required to handle video streaming and status polling concurrently
    app.run(debug=True, threaded=True, host='0.0.0.0', port=5000)
