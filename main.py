from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import cv2
import base64
import json
import asyncio
import threading
from datetime import datetime
import os

from sleep_detector import SleepDetector
from webcam_capture import WebcamCapture
from alert_system import AlertSystem

# Initialize FastAPI app
app = FastAPI(title="Driver Sleep Detection System")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
sleep_detector = SleepDetector(eye_threshold=0.08, consecutive_frames=5)
webcam = None
alert_system = AlertSystem()

# Global state
is_monitoring = False
alert_active = False


def init_webcam():
    """Initialize webcam lazily"""
    global webcam
    if webcam is None:
        webcam = WebcamCapture(camera_id=0, width=640, height=480, fps=30)
        webcam.start()
    return webcam


@app.get("/")
async def root():
    """Serve main HTML page"""
    return HTMLResponse(get_html_page())


@app.get("/api/status")
async def get_status():
    """Get system status"""
    return {
        "status": "monitoring" if is_monitoring else "idle",
        "drowsy": sleep_detector.is_drowsy,
        "alert_active": alert_active,
        "logs_count": len(sleep_detector.get_logs())
    }


@app.post("/api/start-monitoring")
async def start_monitoring():
    """Start sleep monitoring"""
    global is_monitoring
    is_monitoring = True
    init_webcam()
    return {"message": "Monitoring started", "status": "success"}


@app.post("/api/stop-monitoring")
async def stop_monitoring():
    """Stop sleep monitoring"""
    global is_monitoring, alert_active
    is_monitoring = False
    alert_active = False
    alert_system.stop_alert()
    return {"message": "Monitoring stopped", "status": "success"}


@app.post("/api/trigger-alert")
async def trigger_alert():
    """Manually trigger alert"""
    global alert_active
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔔 Manual alert trigger requested")
    alert_active = True
    alert_system.trigger_alert()
    return {"message": "Alert triggered", "status": "success"}


@app.post("/api/stop-alert")
async def stop_alert():
    """Stop alert"""
    global alert_active
    alert_active = False
    alert_system.stop_alert()
    return {"message": "Alert stopped", "status": "success"}


@app.get("/api/logs")
async def get_logs():
    """Get all drowsy episodes"""
    return {
        "total_episodes": len(sleep_detector.get_logs()),
        "logs": sleep_detector.get_logs()
    }


@app.delete("/api/logs")
async def clear_logs():
    """Clear all logs"""
    sleep_detector.logs = []
    sleep_detector.save_logs()
    return {"message": "Logs cleared", "status": "success"}


@app.websocket("/ws/stream")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time video stream"""
    global is_monitoring, alert_active
    
    await websocket.accept()
    init_webcam()
    
    try:
        frame_count = 0
        while True:
            try:
                if is_monitoring and webcam:
                    frame, timestamp = webcam.get_frame()
                    
                    if frame is not None:
                        # Detect drowsiness
                        is_drowsy, annotated_frame, ear, face_detected = sleep_detector.detect_drowsiness(frame)
                        
                        # DEBUG: Print detection status
                        if frame_count % 30 == 0:  # Print every second at 30 FPS
                            print(f"[FRAME {frame_count}] Face: {face_detected}, EAR: {ear:.3f}, Drowsy: {is_drowsy}, AlertActive: {alert_active}, ClosedFrames: {sleep_detector.closed_eye_frames}")
                        
                        # Trigger alert if drowsy
                        if is_drowsy and not alert_active:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🚨 DROWSY DETECTED - TRIGGERING ALERT!")
                            alert_system.trigger_alert()
                            alert_active = True
                        elif not is_drowsy and alert_active:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Eyes open - stopping alert")
                            alert_system.stop_alert()
                            alert_active = False
                        
                        # Encode frame to base64
                        ret, buffer = cv2.imencode('.jpg', annotated_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                        frame_base64 = base64.b64encode(buffer).decode('utf-8')
                        
                        frame_count += 1
                        
                        # Send frame and data
                        await websocket.send_json({
                            "type": "frame",
                            "data": frame_base64,
                            "drowsy": is_drowsy,
                            "ear": round(ear, 3),
                            "face_detected": face_detected,
                            "timestamp": timestamp.isoformat(),
                            "alert_active": alert_active
                        })
                    
                    await asyncio.sleep(0.033)  # ~30 FPS
                else:
                    await asyncio.sleep(0.1)
            except Exception as e:
                print(f"Frame processing error: {e}")
                await asyncio.sleep(0.1)
                
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        await websocket.close()


def get_html_page():
    """Generate HTML page"""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Driver Sleep Detection</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                justify-content: center;
                align-items: center;
                padding: 20px;
            }
            
            .container {
                background: white;
                border-radius: 20px;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
                max-width: 900px;
                width: 100%;
                padding: 40px;
            }
            
            .header {
                text-align: center;
                margin-bottom: 30px;
            }
            
            .header h1 {
                color: #333;
                font-size: 2.5em;
                margin-bottom: 10px;
            }
            
            .header p {
                color: #666;
                font-size: 1.1em;
            }
            
            .video-container {
                position: relative;
                width: 100%;
                background: #000;
                border-radius: 15px;
                overflow: hidden;
                margin-bottom: 30px;
                aspect-ratio: 16/9;
            }
            
            #videoStream {
                width: 100%;
                height: 100%;
                display: block;
                object-fit: cover;
            }
            
            .status-bar {
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                background: rgba(0, 0, 0, 0.7);
                color: white;
                padding: 15px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            
            .status {
                display: flex;
                gap: 20px;
                align-items: center;
            }
            
            .status-item {
                display: flex;
                align-items: center;
                gap: 8px;
            }
            
            .indicator {
                width: 12px;
                height: 12px;
                border-radius: 50%;
                background: #4CAF50;
            }
            
            .indicator.active {
                background: #FF5722;
                animation: pulse 1s infinite;
            }
            
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            
            .controls {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 15px;
                margin-bottom: 30px;
            }
            
            button {
                padding: 12px 20px;
                border: none;
                border-radius: 8px;
                font-size: 1em;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.3s ease;
            }
            
            .btn-primary {
                background: #667eea;
                color: white;
            }
            
            .btn-primary:hover {
                background: #5568d3;
                transform: translateY(-2px);
                box-shadow: 0 10px 20px rgba(102, 126, 234, 0.3);
            }
            
            .btn-danger {
                background: #FF5722;
                color: white;
            }
            
            .btn-danger:hover {
                background: #E64A19;
                transform: translateY(-2px);
            }
            
            .btn-secondary {
                background: #999;
                color: white;
            }
            
            .btn-secondary:hover {
                background: #888;
            }
            
            .stats {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }
            
            .stat-card {
                background: #f5f5f5;
                padding: 20px;
                border-radius: 10px;
                border-left: 4px solid #667eea;
            }
            
            .stat-card h3 {
                color: #666;
                font-size: 0.9em;
                margin-bottom: 10px;
                text-transform: uppercase;
            }
            
            .stat-card .value {
                color: #333;
                font-size: 1.8em;
                font-weight: bold;
            }
            
            .logs-section {
                margin-top: 30px;
            }
            
            .logs-section h2 {
                color: #333;
                margin-bottom: 15px;
                font-size: 1.5em;
            }
            
            .logs-table {
                width: 100%;
                border-collapse: collapse;
                background: white;
                border-radius: 10px;
                overflow: hidden;
            }
            
            .logs-table th {
                background: #667eea;
                color: white;
                padding: 12px;
                text-align: left;
            }
            
            .logs-table td {
                padding: 12px;
                border-bottom: 1px solid #eee;
            }
            
            .logs-table tr:hover {
                background: #f9f9f9;
            }
            
            .severity-high {
                color: #FF5722;
                font-weight: bold;
            }
            
            .severity-low {
                color: #FFC107;
                font-weight: bold;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🚗 Driver Sleep Detection</h1>
                <p>Real-time drowsiness monitoring system</p>
            </div>
            
            <div class="video-container">
                <img id="videoStream" src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 640 360'%3E%3Crect fill='%23333' width='640' height='360'/%3E%3C/svg%3E" alt="Video Stream">
                <div class="status-bar">
                    <div class="status">
                        <div class="status-item">
                            <div class="indicator" id="connectionIndicator"></div>
                            <span id="connectionStatus">Connecting...</span>
                        </div>
                        <div class="status-item">
                            <div class="indicator" id="drowsyIndicator"></div>
                            <span id="drowsyStatus">Alert</span>
                        </div>
                    </div>
                    <div id="fps">FPS: 0</div>
                </div>
            </div>
            
            <div class="controls">
                <button class="btn-primary" onclick="startMonitoring()">▶ Start Monitoring</button>
                <button class="btn-danger" onclick="stopMonitoring()">⏹ Stop Monitoring</button>
                <button class="btn-secondary" onclick="testAlert()">🔔 Test Alert</button>
                <button class="btn-secondary" onclick="downloadLogs()">📥 Download Logs</button>
            </div>
            
            <div class="stats">
                <div class="stat-card">
                    <h3>System Status</h3>
                    <div class="value" id="systemStatus">Idle</div>
                </div>
                <div class="stat-card">
                    <h3>Drowsy Episodes</h3>
                    <div class="value" id="episodeCount">0</div>
                </div>
            </div>
            
            <div class="logs-section">
                <h2>Recent Activity</h2>
                <table class="logs-table">
                    <thead>
                        <tr>
                            <th>Timestamp</th>
                            <th>Duration (s)</th>
                            <th>Severity</th>
                        </tr>
                    </thead>
                    <tbody id="logsBody">
                        <tr>
                            <td colspan="3" style="text-align: center; color: #999;">No episodes recorded yet</td>
                        </tr>
                    </tbody>
                </table>
                <button class="btn-secondary" onclick="clearLogs()" style="margin-top: 15px;">🗑 Clear Logs</button>
            </div>
        </div>
        
        <script>
            let ws = null;
            let frameCount = 0;
            let lastTime = Date.now();
            
            function connectWebSocket() {
                const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                const host = window.location.host;
                ws = new WebSocket(`${protocol}//${host}/ws/stream`);
                
                ws.onopen = () => {
                    console.log('WebSocket connected');
                    document.getElementById('connectionIndicator').style.background = '#4CAF50';
                    document.getElementById('connectionStatus').textContent = 'Connected';
                };
                
                ws.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    if (data.type === 'frame') {
                        document.getElementById('videoStream').src = 'data:image/jpeg;base64,' + data.data;
                        
                        frameCount++;
                        const now = Date.now();
                        const elapsed = (now - lastTime) / 1000;
                        if (elapsed >= 1) {
                            const fps = Math.round(frameCount / elapsed);
                            document.getElementById('fps').textContent = `FPS: ${fps}`;
                            frameCount = 0;
                            lastTime = now;
                        }
                        
                        const drowsyInd = document.getElementById('drowsyIndicator');
                        if (data.drowsy) {
                            drowsyInd.classList.add('active');
                            document.getElementById('drowsyStatus').textContent = 'DROWSY!';
                        } else {
                            drowsyInd.classList.remove('active');
                            document.getElementById('drowsyStatus').textContent = 'Alert';
                        }
                    }
                };
                
                ws.onerror = (error) => {
                    console.error('WebSocket error:', error);
                    document.getElementById('connectionIndicator').style.background = '#FF5722';
                    document.getElementById('connectionStatus').textContent = 'Error';
                };
                
                ws.onclose = () => {
                    console.log('WebSocket closed');
                    document.getElementById('connectionIndicator').style.background = '#FF9800';
                    document.getElementById('connectionStatus').textContent = 'Disconnected';
                    setTimeout(connectWebSocket, 3000);
                };
            }
            
            async function startMonitoring() {
                const response = await fetch('/api/start-monitoring', { method: 'POST' });
                const data = await response.json();
                updateStatus();
            }
            
            async function stopMonitoring() {
                const response = await fetch('/api/stop-monitoring', { method: 'POST' });
                const data = await response.json();
                updateStatus();
            }
            
            async function testAlert() {
                const response = await fetch('/api/trigger-alert', { method: 'POST' });
                setTimeout(() => fetch('/api/stop-alert', { method: 'POST' }), 2000);
            }
            
            async function updateStatus() {
                const response = await fetch('/api/status');
                const data = await response.json();
                document.getElementById('systemStatus').textContent = data.status === 'monitoring' ? 'Monitoring' : 'Idle';
                document.getElementById('episodeCount').textContent = data.logs_count;
                loadLogs();
            }
            
            async function loadLogs() {
                const response = await fetch('/api/logs');
                const data = await response.json();
                const tbody = document.getElementById('logsBody');
                
                if (data.logs.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="3" style="text-align: center; color: #999;">No episodes recorded yet</td></tr>';
                } else {
                    tbody.innerHTML = data.logs.map(log => `
                        <tr>
                            <td>${new Date(log.timestamp).toLocaleString()}</td>
                            <td>${log.duration_seconds.toFixed(1)}</td>
                            <td><span class="severity-${log.severity}">${log.severity.toUpperCase()}</span></td>
                        </tr>
                    `).reverse().join('');
                }
            }
            
            async function clearLogs() {
                if (confirm('Are you sure you want to clear all logs?')) {
                    await fetch('/api/logs', { method: 'DELETE' });
                    loadLogs();
                    updateStatus();
                }
            }
            
            async function downloadLogs() {
                const response = await fetch('/api/logs');
                const data = await response.json();
                const json = JSON.stringify(data, null, 2);
                const blob = new Blob([json], { type: 'application/json' });
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `drowsy-logs-${new Date().toISOString()}.json`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);
            }
            
            // Initialize
            connectWebSocket();
            updateStatus();
            setInterval(updateStatus, 5000);
        </script>
    </body>
    </html>
    """


if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Driver Sleep Detection on http://localhost:8080")
    uvicorn.run(app, host="0.0.0.0", port=8080)


def get_html_page():
    """Generate HTML page"""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Driver Sleep Detection</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                justify-content: center;
                align-items: center;
                padding: 20px;
            }
            
            .container {
                background: white;
                border-radius: 20px;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
                max-width: 900px;
                width: 100%;
                padding: 40px;
            }
            
            .header {
                text-align: center;
                margin-bottom: 30px;
            }
            
            .header h1 {
                color: #333;
                font-size: 2.5em;
                margin-bottom: 10px;
            }
            
            .header p {
                color: #666;
                font-size: 1.1em;
            }
            
            .video-container {
                position: relative;
                width: 100%;
                background: #000;
                border-radius: 15px;
                overflow: hidden;
                margin-bottom: 30px;
            }
            
            #videoStream {
                width: 100%;
                height: auto;
                display: block;
            }
            
            .status-bar {
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                background: rgba(0, 0, 0, 0.7);
                color: white;
                padding: 15px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            
            .status {
                display: flex;
                gap: 20px;
                align-items: center;
            }
            
            .status-item {
                display: flex;
                align-items: center;
                gap: 8px;
            }
            
            .indicator {
                width: 12px;
                height: 12px;
                border-radius: 50%;
                background: #4CAF50;
            }
            
            .indicator.active {
                background: #FF5722;
                animation: pulse 1s infinite;
            }
            
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            
            .controls {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 15px;
                margin-bottom: 30px;
            }
            
            button {
                padding: 12px 20px;
                border: none;
                border-radius: 8px;
                font-size: 1em;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.3s ease;
            }
            
            .btn-primary {
                background: #667eea;
                color: white;
            }
            
            .btn-primary:hover {
                background: #5568d3;
                transform: translateY(-2px);
                box-shadow: 0 10px 20px rgba(102, 126, 234, 0.3);
            }
            
            .btn-danger {
                background: #FF5722;
                color: white;
            }
            
            .btn-danger:hover {
                background: #E64A19;
                transform: translateY(-2px);
            }
            
            .btn-secondary {
                background: #999;
                color: white;
            }
            
            .btn-secondary:hover {
                background: #888;
            }
            
            .stats {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }
            
            .stat-card {
                background: #f5f5f5;
                padding: 20px;
                border-radius: 10px;
                border-left: 4px solid #667eea;
            }
            
            .stat-card h3 {
                color: #666;
                font-size: 0.9em;
                margin-bottom: 10px;
                text-transform: uppercase;
            }
            
            .stat-card .value {
                color: #333;
                font-size: 1.8em;
                font-weight: bold;
            }
            
            .logs-section {
                margin-top: 30px;
            }
            
            .logs-section h2 {
                color: #333;
                margin-bottom: 15px;
                font-size: 1.5em;
            }
            
            .logs-table {
                width: 100%;
                border-collapse: collapse;
                background: white;
                border-radius: 10px;
                overflow: hidden;
            }
            
            .logs-table th {
                background: #667eea;
                color: white;
                padding: 12px;
                text-align: left;
            }
            
            .logs-table td {
                padding: 12px;
                border-bottom: 1px solid #eee;
            }
            
            .logs-table tr:hover {
                background: #f9f9f9;
            }
            
            .severity-high {
                color: #FF5722;
                font-weight: bold;
            }
            
            .severity-low {
                color: #FFC107;
                font-weight: bold;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🚗 Driver Sleep Detection</h1>
                <p>Real-time drowsiness monitoring system</p>
            </div>
            
            <div class="video-container">
                <img id="videoStream" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==" alt="Video Stream">
                <div class="status-bar">
                    <div class="status">
                        <div class="status-item">
                            <div class="indicator" id="connectionIndicator"></div>
                            <span id="connectionStatus">Connecting...</span>
                        </div>
                        <div class="status-item">
                            <div class="indicator" id="drowsyIndicator"></div>
                            <span id="drowsyStatus">Alert</span>
                        </div>
                    </div>
                    <div id="fps">FPS: 0</div>
                </div>
            </div>
            
            <div class="controls">
                <button class="btn-primary" onclick="startMonitoring()">▶ Start Monitoring</button>
                <button class="btn-danger" onclick="stopMonitoring()">⏹ Stop Monitoring</button>
                <button class="btn-secondary" onclick="testAlert()">🔔 Test Alert</button>
                <button class="btn-secondary" onclick="downloadLogs()">📥 Download Logs</button>
            </div>
            
            <div class="stats">
                <div class="stat-card">
                    <h3>System Status</h3>
                    <div class="value" id="systemStatus">Idle</div>
                </div>
                <div class="stat-card">
                    <h3>Drowsy Episodes</h3>
                    <div class="value" id="episodeCount">0</div>
                </div>
            </div>
            
            <div class="logs-section">
                <h2>Recent Activity</h2>
                <table class="logs-table">
                    <thead>
                        <tr>
                            <th>Timestamp</th>
                            <th>Duration (s)</th>
                            <th>Severity</th>
                        </tr>
                    </thead>
                    <tbody id="logsBody">
                        <tr>
                            <td colspan="3" style="text-align: center; color: #999;">No episodes recorded yet</td>
                        </tr>
                    </tbody>
                </table>
                <button class="btn-secondary" onclick="clearLogs()" style="margin-top: 15px;">🗑 Clear Logs</button>
            </div>
        </div>
        
        <script>
            let ws = null;
            let frameCount = 0;
            let lastTime = Date.now();
            
            function connectWebSocket() {
                const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                ws = new WebSocket(`${protocol}//${window.location.host}/ws/stream`);
                
                ws.onopen = () => {
                    console.log('WebSocket connected');
                    document.getElementById('connectionIndicator').style.background = '#4CAF50';
                    document.getElementById('connectionStatus').textContent = 'Connected';
                };
                
                ws.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    if (data.type === 'frame') {
                        document.getElementById('videoStream').src = 'data:image/jpeg;base64,' + data.data;
                        
                        frameCount++;
                        const now = Date.now();
                        const elapsed = (now - lastTime) / 1000;
                        if (elapsed >= 1) {
                            const fps = Math.round(frameCount / elapsed);
                            document.getElementById('fps').textContent = `FPS: ${fps}`;
                            frameCount = 0;
                            lastTime = now;
                        }
                        
                        const drowsyInd = document.getElementById('drowsyIndicator');
                        if (data.drowsy) {
                            drowsyInd.classList.add('active');
                            document.getElementById('drowsyStatus').textContent = 'DROWSY!';
                        } else {
                            drowsyInd.classList.remove('active');
                            document.getElementById('drowsyStatus').textContent = 'Alert';
                        }
                    }
                };
                
                ws.onerror = (error) => {
                    console.error('WebSocket error:', error);
                    document.getElementById('connectionIndicator').style.background = '#FF5722';
                    document.getElementById('connectionStatus').textContent = 'Error';
                };
                
                ws.onclose = () => {
                    console.log('WebSocket closed');
                    document.getElementById('connectionIndicator').style.background = '#FF9800';
                    document.getElementById('connectionStatus').textContent = 'Disconnected';
                    setTimeout(connectWebSocket, 3000);
                };
            }
            
            async function startMonitoring() {
                const response = await fetch('/api/start-monitoring', { method: 'POST' });
                const data = await response.json();
                updateStatus();
            }
            
            async function stopMonitoring() {
                const response = await fetch('/api/stop-monitoring', { method: 'POST' });
                const data = await response.json();
                updateStatus();
            }
            
            async function testAlert() {
                const response = await fetch('/api/trigger-alert', { method: 'POST' });
                setTimeout(() => fetch('/api/stop-alert', { method: 'POST' }), 2000);
            }
            
            async function updateStatus() {
                const response = await fetch('/api/status');
                const data = await response.json();
                document.getElementById('systemStatus').textContent = data.status === 'monitoring' ? 'Monitoring' : 'Idle';
                document.getElementById('episodeCount').textContent = data.logs_count;
                loadLogs();
            }
            
            async function loadLogs() {
                const response = await fetch('/api/logs');
                const data = await response.json();
                const tbody = document.getElementById('logsBody');
                
                if (data.logs.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="3" style="text-align: center; color: #999;">No episodes recorded yet</td></tr>';
                } else {
                    tbody.innerHTML = data.logs.map(log => `
                        <tr>
                            <td>${new Date(log.timestamp).toLocaleString()}</td>
                            <td>${log.duration_seconds.toFixed(1)}</td>
                            <td><span class="severity-${log.severity}">${log.severity.toUpperCase()}</span></td>
                        </tr>
                    `).reverse().join('');
                }
            }
            
            async function clearLogs() {
                if (confirm('Are you sure you want to clear all logs?')) {
                    await fetch('/api/logs', { method: 'DELETE' });
                    loadLogs();
                    updateStatus();
                }
            }
            
            async function downloadLogs() {
                const response = await fetch('/api/logs');
                const data = await response.json();
                const json = JSON.stringify(data, null, 2);
                const blob = new Blob([json], { type: 'application/json' });
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `drowsy-logs-${new Date().toISOString()}.json`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);
            }
            
            // Initialize
            connectWebSocket();
            updateStatus();
            setInterval(updateStatus, 5000);
        </script>
    </body>
    </html>
    """


if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Driver Sleep Detection on http://localhost:8080")
    uvicorn.run(app, host="0.0.0.0", port=8080)
