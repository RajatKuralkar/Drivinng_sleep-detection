# 🚗 Driver Sleep Detection System - Complete Setup Guide

## 📋 Project Overview

A real-time **driver drowsiness detection system** that monitors a webcam feed and triggers audio alerts when the driver's eyes are closed or showing signs of drowsiness. Built with FastAPI, OpenCV, and Python.

**Key Features:**
- ✅ Real-time face and eye detection
- ✅ Drowsiness indicator (Eye Aspect Ratio)
- ✅ Audio alert system (buzzer)
- ✅ Beautiful web dashboard with live video feed
- ✅ Automatic logging of drowsy episodes
- ✅ WebSocket-based real-time streaming (30 FPS)

---

## 🛠️ System Requirements

| Requirement | Specification |
|------------|---------------|
| **OS** | Windows (uses `winsound` for alerts) |
| **Python** | 3.8 or higher |
| **Webcam** | USB or built-in camera |
| **RAM** | 2GB minimum |
| **Processor** | Multi-core recommended |

---

## 📦 Installation Steps

### Step 1: Download and Extract Project
```bash
# Navigate to your desired directory
cd path/to/project

# Extract the project files
# (or clone if using git)
```

### Step 2: Create Virtual Environment
```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
.\venv\Scripts\activate

# You should see: (venv) in your terminal
```

### Step 3: Install Dependencies
```bash
# Upgrade pip
python -m pip install --upgrade pip

# Install required packages
pip install -r requirements.txt
```

**Expected packages:**
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
opencv-python==4.8.1.78
numpy>=1.26.0
scipy>=1.11.0
websockets>=12.0
python-multipart==0.0.6
```

### Step 4: Verify Installation
```bash
# Test if packages installed correctly
python -c "import cv2, fastapi, numpy; print('✅ All dependencies installed!')"
```

---

## 🚀 Running the Project

### Start the Server
```bash
# Make sure virtual environment is activated
.\venv\Scripts\activate

# Run the server
python main.py
```

**Expected Output:**
```
🚀 Starting Driver Sleep Detection on http://localhost:8080
INFO:     Started server process [12345]
INFO:     Uvicorn running on http://0.0.0.0:8080
```

### Access the Dashboard
Open your web browser and go to:
```
http://localhost:8080
```

---

## 📱 Using the Dashboard

### Dashboard Interface
1. **Live Video Feed** - Shows real-time camera capture with:
   - Face detection boxes
   - Eye detection boxes
   - Status indicator (Open Eyes / Drowsy)
   - Eye Aspect Ratio (EAR) value

2. **Control Buttons**
   - **▶ Start Monitoring** - Begin drowsiness detection
   - **⏹ Stop Monitoring** - Stop monitoring
   - **🔊 Test Alert** - Manually test the buzzer alarm
   - **📥 Download Logs** - Save drowsy episodes as JSON

3. **Statistics Panel**
   - Current status (Idle / Monitoring / Drowsy)
   - Alert status (Active / Inactive)
   - Total episodes detected
   - Real-time frame rate

4. **Drowsy Episodes Log**
   - Timestamp of each drowsy episode
   - Duration of drowsiness
   - Severity level
   - Search and filter options

---

## 🧠 How Detection Works

### Eye Detection Algorithm
1. **Face Detection** - Uses OpenCV Haar Cascade to locate face
2. **Eye Region Detection** - Locates both eyes within face
3. **Eye Closure Analysis** - Calculates "Eye Aspect Ratio" (EAR):
   - **EAR = 0** → Eyes completely closed
   - **EAR = 1** → Eyes fully open
   - **EAR < 0.08** → Drowsy/Closed eyes

### Drowsiness Confirmation
- System requires **5 consecutive frames** of closed eyes before triggering alert
- This prevents false alarms from blinks or brief eye closures

### Alert System
- **Frequency**: 1500 Hz
- **Pattern**: 5 rapid beeps
- **Duration**: 250ms per beep
- **Interval**: 0.2 seconds between patterns
- **Sound**: Loud continuous buzzer (uses Windows `winsound` module)

---

## 📂 File-wise Working

### 1️⃣ **main.py** - FastAPI Server & Web Interface
**Purpose**: Main application server that handles HTTP requests, WebSocket streaming, and API endpoints

**Key Components:**
- **FastAPI App**: REST API server
- **WebSocket Endpoint** (`/ws/stream`): Real-time video streaming
- **API Endpoints**:
  - `GET /` - Serve HTML dashboard
  - `GET /api/status` - Get current monitoring status
  - `POST /api/start-monitoring` - Start drowsiness detection
  - `POST /api/stop-monitoring` - Stop monitoring
  - `POST /api/trigger-alert` - Manually trigger alert
  - `POST /api/stop-alert` - Stop alert
  - `GET /api/logs` - Retrieve all logged episodes
  - `DELETE /api/logs` - Clear all logs

**Configuration Parameters:**
```python
sleep_detector = SleepDetector(
    eye_threshold=0.08,      # Drowsiness threshold (lower = more sensitive)
    consecutive_frames=5     # Frames needed to confirm drowsiness
)
```

**Key Functions:**
- `init_webcam()` - Lazily initialize camera
- `websocket_endpoint()` - Handle real-time frame processing
- `get_html_page()` - Generate dashboard HTML

**Dependencies:**
```python
from sleep_detector import SleepDetector
from webcam_capture import WebcamCapture
from alert_system import AlertSystem
```

---

### 2️⃣ **sleep_detector.py** - Eye Detection & Drowsiness Analysis
**Purpose**: Computer vision module that detects faces, eyes, and analyzes drowsiness

**Key Class**: `SleepDetector`

**Constructor Parameters:**
```python
__init__(self, eye_threshold=0.2, consecutive_frames=20)
```

**Important Methods:**

#### `eye_aspect_ratio(eye_region)`
Calculates eye closure metric (0 = closed, 1 = open)
```
1. Convert eye region to grayscale
2. Apply Gaussian blur (5x5 kernel)
3. Binary threshold (value = 50)
4. Count dark pixels vs total pixels
5. Calculate: openness = 1.0 - (dark_pixels / total_pixels)
6. Return value clamped between 0-1
```

#### `detect_drowsiness(frame)`
Main detection function
```
1. Convert frame to grayscale
2. Detect faces using Haar Cascade
3. For each face, detect eyes
4. Calculate Eye Aspect Ratio for each eye
5. Check if both eyes are below threshold
6. Confirm with consecutive_frames check
7. Log episode if drowsiness confirmed
8. Return: (is_drowsy, annotated_frame, ear_value, face_detected)
```

**State Variables:**
- `closed_eye_frames` - Counter for consecutive closed eye frames
- `is_drowsy` - Current drowsiness state
- `logs` - List of drowsy episodes
- `drowsy_start_time` - When current drowsy episode started

**Detection Models Used:**
- `haarcascade_frontalface_default.xml` - Face detection
- `haarcascade_eye.xml` - Eye detection

**Current Sensitivity Settings:**
- `eye_threshold = 0.08` (very sensitive, detects even slightly closed eyes)
- `consecutive_frames = 5` (requires only 5 frames at 30 FPS = ~0.17 seconds)

---

### 3️⃣ **alert_system.py** - Audio Alert Handler
**Purpose**: Manages audio buzzer alerts when drowsiness is detected

**Key Class**: `AlertSystem`

**Constructor:**
```python
__init__(self)
# Initializes:
# - alert_active: Boolean flag
# - alert_thread: Thread for async buzzer
# - stop_event: Threading event for graceful shutdown
```

**Important Methods:**

#### `trigger_alert()`
Initiates the alert sequence
```
1. Check if alert already active (prevents duplicate alerts)
2. Set alert_active = True
3. Create new thread for sound
4. Start thread (daemon mode)
```

#### `_play_alert()`
Core buzzer logic (runs in separate thread)
```
1. Print alert message to console
2. Loop continuously while alert_active:
   - Play 5 beeps at 1500 Hz, 250ms each
   - 0.05s pause between beeps
   - 0.2s pause before next cycle
   - If error occurs, print error and exit
```

#### `stop_alert()`
Gracefully stops the buzzer
```
1. Set alert_active = False
2. Signal stop_event
3. Wait for thread to finish (timeout: 1s)
4. Print confirmation message
```

**Audio Configuration:**
```python
Frequency: 1500 Hz    # High frequency for loudness
Duration:  250 ms     # 250 milliseconds per beep
Pattern:   5 beeps    # 5 rapid beeps per cycle
Interval:  0.2 sec    # 200ms between cycles (continuous)
```

**Dependencies:**
- `winsound` - Windows audio module (built-in)
- `threading` - Async alert handling
- `time` - Timing between beeps

---

### 4️⃣ **webcam_capture.py** - Camera Frame Capture
**Purpose**: Background thread for non-blocking real-time webcam frame capture

**Key Class**: `WebcamCapture`

**Constructor Parameters:**
```python
__init__(self, camera_id=0, width=640, height=480, fps=30)
# camera_id: 0 = default camera
# width: 640 pixels
# height: 480 pixels
# fps: Target 30 frames per second
```

**Important Methods:**

#### `start()`
Initialize and start webcam capture
```
1. Create VideoCapture object
2. Check if camera opened successfully
3. Set frame width/height/fps properties
4. Start background capture thread
5. Return True/False for success
```

#### `get_frame()`
Retrieve latest frame (non-blocking)
```
1. Try to get latest frame from queue (non-blocking)
2. If queue empty, return previously cached frame
3. Return: (frame, timestamp)
4. Always returns a frame (cached if necessary)
```

#### `_capture_frames()` (Background Thread)
Continuous frame capture
```
1. Loop while running
2. Read frame from camera
3. Store in latest_frame (cache)
4. Try to put in queue (drops if full)
5. Sleep briefly to control CPU usage
```

**Queue Management:**
- `frame_queue` - Queue of latest 2 frames
- `latest_frame` - Cached frame for when queue is empty
- Non-blocking design prevents frame acquisition from blocking processing

**Features:**
- ✅ Background threading (non-blocking)
- ✅ Frame caching (fallback)
- ✅ Error handling
- ✅ Graceful shutdown

---

### 5️⃣ **requirements.txt** - Python Dependencies
**Purpose**: Lists all required Python packages and versions

```
fastapi==0.104.1              # Web framework
uvicorn[standard]==0.24.0     # ASGI server with WebSocket support
opencv-python==4.8.1.78       # Computer vision library
numpy>=1.26.0                 # Numerical computations
scipy>=1.11.0                 # Scientific computing
websockets>=12.0              # WebSocket protocol support
python-multipart==0.0.6       # Multipart form data handling
```

**Installation:**
```bash
pip install -r requirements.txt
```

---

### 6️⃣ **drowsy_logs.json** - Episode Log File
**Purpose**: Persistent storage of all detected drowsy episodes

**Format:**
```json
[
  {
    "timestamp": "2025-01-15 14:30:45",
    "duration": 2.5,
    "severity": "moderate",
    "eye_aspect_ratio": 0.05
  },
  {
    "timestamp": "2025-01-15 14:35:12",
    "duration": 1.8,
    "severity": "high",
    "eye_aspect_ratio": 0.02
  }
]
```

**Fields:**
- `timestamp` - When drowsiness was detected
- `duration` - How long the drowsy state lasted (seconds)
- `severity` - Level (low/moderate/high)
- `eye_aspect_ratio` - Average EAR during episode

**Auto-saved** by `sleep_detector.py` when drowsy episodes occur

---

## 🔧 Configuration & Tuning

### Adjust Detection Sensitivity

**More Sensitive Detection** (detects earlier drowsiness):
```python
# In main.py
sleep_detector = SleepDetector(
    eye_threshold=0.05,      # Lower = more sensitive
    consecutive_frames=3     # Fewer frames needed
)
```

**Less Sensitive Detection** (fewer false positives):
```python
# In main.py
sleep_detector = SleepDetector(
    eye_threshold=0.15,      # Higher = less sensitive
    consecutive_frames=10    # More frames needed
)
```

### Adjust Alert Sound

**Louder/Different Frequency**:
```python
# In alert_system.py _play_alert()
winsound.Beep(2000, 300)  # 2000 Hz, 300ms (even louder)
```

**Longer Duration**:
```python
# In alert_system.py _play_alert()
time.sleep(0.5)  # Increase pause between cycles
```

---

## 🐛 Troubleshooting

### ❌ Camera Not Opening
```
Error: "Cannot open camera 0"
Solution:
1. Check if camera is connected
2. Try different camera_id (1, 2, etc.)
3. Restart the application
4. Check if another app is using the camera
```

### ❌ No Audio Alert
```
Error: No buzzer sound when drowsy detected
Solutions:
1. Test alert manually: Click "🔊 Test Alert" button
2. Check Windows speaker volume (not muted)
3. Check if winsound module works: python -c "import winsound; winsound.Beep(1500, 250)"
4. Verify eye_threshold is not too high (try 0.08)
```

### ❌ Detection Not Working
```
Error: "Drowsy" status not showing even with closed eyes
Solutions:
1. Make sure face is clearly visible in camera
2. Try different lighting conditions
3. Lower eye_threshold: 0.08 → 0.05
4. Check console for messages like "Face detected: False"
5. Ensure webcam resolution is 640x480
```

### ❌ High CPU Usage
```
Solutions:
1. Reduce fps from 30 to 15
2. Increase frame size check interval
3. Close other applications
4. Use lighter processing (already optimized)
```

---

## 📊 Performance Metrics

| Metric | Value |
|--------|-------|
| **Frame Rate** | ~30 FPS |
| **Detection Latency** | ~100-150ms |
| **CPU Usage** | 15-25% (single core) |
| **RAM Usage** | 200-300 MB |
| **Alert Response Time** | 150-250ms |
| **Dashboard Update Rate** | 30 FPS (WebSocket) |

---

## 🎮 API Endpoints Reference

### Get Status
```
GET http://localhost:8080/api/status

Response:
{
  "status": "monitoring",
  "drowsy": false,
  "alert_active": false,
  "logs_count": 5
}
```

### Start Monitoring
```
POST http://localhost:8080/api/start-monitoring

Response:
{
  "message": "Monitoring started",
  "status": "success"
}
```

### Stop Monitoring
```
POST http://localhost:8080/api/stop-monitoring

Response:
{
  "message": "Monitoring stopped",
  "status": "success"
}
```

### Trigger Alert
```
POST http://localhost:8080/api/trigger-alert

Response:
{
  "message": "Alert triggered",
  "status": "success"
}
```

### Get Logs
```
GET http://localhost:8080/api/logs

Response:
{
  "total_episodes": 5,
  "logs": [...]
}
```

### Delete Logs
```
DELETE http://localhost:8080/api/logs

Response:
{
  "message": "Logs cleared",
  "status": "success"
}
```

---

## 🔐 Security Notes

⚠️ **Current Setup (Development):**
- CORS enabled for all origins (`*`)
- No authentication
- Localhost only (recommended)

✅ **For Production Deployment:**
1. Restrict CORS to specific domains
2. Add authentication/authorization
3. Use HTTPS
4. Implement rate limiting
5. Add input validation
6. Use reverse proxy (nginx)

---

## 📝 Typical Usage Workflow

### 1. Start Server
```bash
.\venv\Scripts\activate
python main.py
```

### 2. Open Dashboard
```
http://localhost:8080
```

### 3. Start Monitoring
- Click "▶ Start Monitoring" button

### 4. Test Detection
- Close eyes
- Listen for buzzer alert
- Check logs for episodes

### 5. Stop Monitoring
- Click "⏹ Stop Monitoring" button

### 6. Download Logs
- Click "📥 Download Logs" to export episodes

---

## 🎯 Tips for Best Results

1. **Lighting**: Ensure good lighting on your face
2. **Camera Angle**: Position camera at eye level
3. **Distance**: Sit 30-60 cm from camera
4. **Calibration**: Test with "Test Alert" first
5. **Adjustment**: If too many false alarms, increase `eye_threshold`
6. **Monitoring**: Keep console visible to see debug messages

---

## 📞 Support

### Common Issues Checklist
- [ ] Python 3.8+ installed
- [ ] Virtual environment activated
- [ ] All dependencies installed (pip install -r requirements.txt)
- [ ] Camera is connected and working
- [ ] Port 8080 is not blocked
- [ ] Windows speaker volume is not muted
- [ ] Browser is updated (Chrome/Edge recommended)

### Debug Mode
Check console output for messages:
```
[FRAME 30] Face: True, EAR: 0.05, Drowsy: True, AlertActive: True
```

---

## 📄 License & Credits

**Built with:**
- FastAPI - Web framework
- OpenCV - Computer vision
- NumPy/SciPy - Scientific computing
- WebSockets - Real-time streaming

**Project**: Driver Sleep Detection System
**Status**: Active Development
**Last Updated**: 2025

---

## 🚀 Next Steps

1. ✅ Install and run the project
2. ✅ Test the alert system
3. ✅ Calibrate detection sensitivity
4. ✅ Monitor logs and performance
5. 🔄 Fine-tune parameters based on usage
6. 📊 Analyze drowsy episodes for patterns

**Happy monitoring! Stay safe on the road! 🚗💤→🚨**
