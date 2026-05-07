# Smart Collision Warning System using Color Alerts

## Overview
A complete FULL STACK AI project that treats your laptop as a vehicle and the webcam as a sensor. The system uses YOLOv5 for real-time object detection and estimates distance to provide visual and auditory collision warnings.

## Setup Instructions

1. **Create and Activate Virtual Environment (Recommended)**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

2. **Install Requirements**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Application**
   ```bash
   python app.py
   ```
   *Note: On the first run, the YOLOv5 model will be automatically downloaded to the `models/` directory.*

4. **Access the System**
   Open your browser and navigate to `http://127.0.0.1:5000`

## Features Included
- **Full Stack Architecture:** HTML/CSS/JS frontend, Flask backend, SQLite database.
- **AI/ML:** Real-time object detection using YOLOv5 and OpenCV.
- **Dynamic Distance Estimation:** Bounding box calculations simulate depth and distance.
- **Dynamic Alerts:** 
  - **GREEN:** Safe. No sound.
  - **YELLOW:** Medium Risk. Voice warning up to 3 times.
  - **RED:** Danger. Continuous buzzer and voice alert.
- **UI:** Modern glassmorphism design with color transitions and dynamic HUD.
