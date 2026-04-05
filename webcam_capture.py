import cv2
import threading
import time
from datetime import datetime
from queue import Queue

class WebcamCapture:
    def __init__(self, camera_id=0, width=640, height=480, fps=30):
        """
        Initialize webcam capture thread
        
        Args:
            camera_id: Camera device ID (0 for default)
            width: Frame width
            height: Frame height
            fps: Frames per second
        """
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.fps = fps
        self.cap = None
        self.frame_queue = Queue(maxsize=2)
        self.running = False
        self.thread = None
        self.latest_frame = None
        self.error_message = None
        
    def start(self):
        """Start webcam capture thread"""
        try:
            print(f"[WebcamCapture] Opening camera {self.camera_id}...")
            self.cap = cv2.VideoCapture(self.camera_id)
            
            if not self.cap.isOpened():
                self.error_message = f"Cannot open camera {self.camera_id}"
                print(f"[ERROR] {self.error_message}")
                return False
            
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            self.running = True
            self.thread = threading.Thread(target=self._capture_frames, daemon=True)
            self.thread.start()
            print("[WebcamCapture] Camera started successfully")
            return True
        except Exception as e:
            self.error_message = str(e)
            print(f"[ERROR] Webcam initialization error: {e}")
            return False
        
    def _capture_frames(self):
        """Capture frames in background thread"""
        try:
            while self.running:
                ret, frame = self.cap.read()
                if ret:
                    self.latest_frame = frame
                    # Drop old frames if queue is full
                    if self.frame_queue.full():
                        try:
                            self.frame_queue.get_nowait()
                        except:
                            pass
                    self.frame_queue.put((frame, datetime.now()))
                else:
                    print("[WARNING] Failed to read frame from camera")
                time.sleep(1 / self.fps)
        except Exception as e:
            print(f"[ERROR] Frame capture error: {e}")
    
    def get_frame(self):
        """Get latest frame"""
        try:
            frame, timestamp = self.frame_queue.get(timeout=1)
            return frame, timestamp
        except:
            if self.latest_frame is not None:
                return self.latest_frame, datetime.now()
            else:
                # Return a blank frame
                return None, datetime.now()
    
    def stop(self):
        """Stop webcam capture"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        if self.cap:
            self.cap.release()
        print("[WebcamCapture] Camera stopped")
