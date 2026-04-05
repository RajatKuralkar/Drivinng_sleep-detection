import cv2
import numpy as np
from scipy.spatial import distance
from datetime import datetime
import json
import os

class SleepDetector:
    def __init__(self, eye_threshold=0.2, consecutive_frames=20):
        """
        Initialize the sleep detector using OpenCV cascades
        
        Args:
            eye_threshold: Eye Aspect Ratio threshold below which eye is considered closed
            consecutive_frames: Number of consecutive frames to confirm sleep
        """
        self.eye_threshold = eye_threshold
        self.consecutive_frames = consecutive_frames
        self.closed_eye_frames = 0
        self.is_drowsy = False
        self.drowsy_start_time = None
        self.logs = []
        
        # Load cascade classifiers
        cascade_path = cv2.data.haarcascades
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_eye.xml'
        )
        
    def eye_aspect_ratio(self, eye_region):
        """
        Calculate a simple closure metric for eyes
        Returns value between 0 (closed) and 1 (open)
        """
        if eye_region is None or eye_region.size == 0:
            return 0.5
        
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(eye_region, cv2.COLOR_BGR2GRAY)
            
            # Apply Gaussian blur
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # Threshold to binary - eyes are darker
            _, thresh = cv2.threshold(blurred, 50, 255, cv2.THRESH_BINARY)
            
            # Count dark pixels (eye area)
            dark_pixels = np.count_nonzero(thresh == 0)
            total_pixels = thresh.size
            
            # Ratio of dark pixels (eye closure ratio)
            if total_pixels > 0:
                closure_ratio = dark_pixels / total_pixels
                # Invert: when eyes are closed, dark_pixels are high
                # So we return 0 when closed, 1 when open
                openness = 1.0 - closure_ratio
            else:
                openness = 0.5
            
            return max(0, min(1, openness))  # Clamp between 0-1
        except:
            return 0.5
    
    def detect_drowsiness(self, frame):
        """
        Detect drowsiness in frame
        
        Args:
            frame: Input video frame
            
        Returns:
            tuple: (is_drowsy, frame_with_annotations, ear_value, face_detected)
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
        
        ear_value = 0
        face_detected = False
        
        if len(faces) > 0:
            face_detected = True
            # Use the first (largest) face
            x, y, w, h = faces[0]
            roi_gray = gray[y:y+h, x:x+w]
            roi_color = frame[y:y+h, x:x+w]
            
            # Detect eyes in face region
            eyes = self.eye_cascade.detectMultiScale(roi_gray)
            
            if len(eyes) >= 2:
                # Get the two largest eyes
                eyes = sorted(eyes, key=lambda e: e[2] * e[3], reverse=True)[:2]
                
                eye_values = []
                for (ex, ey, ew, eh) in eyes:
                    eye_region = roi_color[ey:ey+eh, ex:ex+ew]
                    eye_val = self.eye_aspect_ratio(eye_region)
                    eye_values.append(eye_val)
                    
                    # Draw eye rectangle
                    cv2.rectangle(roi_color, (ex, ey), (ex+ew, ey+eh), (0, 255, 0), 2)
                
                ear_value = np.mean(eye_values) if eye_values else 0
                
            # Draw face rectangle
            cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 0, 0), 2)
            
            # Check if eyes are closed (low openness threshold)
            # If both eyes have low openness, increment counter
            if ear_value < self.eye_threshold:
                self.closed_eye_frames += 1
            else:
                # Eyes open - reset counter
                if self.is_drowsy:
                    self.log_drowsy_episode()
                self.closed_eye_frames = max(0, self.closed_eye_frames - 2)  # Gradual reset
                if self.closed_eye_frames == 0:
                    self.is_drowsy = False
                    self.drowsy_start_time = None
            
            # Confirm drowsiness if threshold met
            if self.closed_eye_frames >= self.consecutive_frames:
                self.is_drowsy = True
                if self.drowsy_start_time is None:
                    self.drowsy_start_time = datetime.now()
        
        # Add status text
        frame = self.draw_status(frame, ear_value, face_detected)
        
        return self.is_drowsy, frame, ear_value, face_detected
    
    def draw_status(self, frame, ear_value, face_detected):
        """Draw status on frame"""
        status = "DROWSY!" if self.is_drowsy else "ALERT"
        color = (0, 0, 255) if self.is_drowsy else (0, 255, 0)
        
        cv2.putText(frame, f"Status: {status}", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        cv2.putText(frame, f"Eye Openness: {ear_value:.2f}", (10, 70),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Closed Frames: {self.closed_eye_frames}", (10, 110),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        if not face_detected:
            cv2.putText(frame, "No face detected", (10, 150),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
        
        return frame
    
    def log_drowsy_episode(self):
        """Log a drowsy episode"""
        if self.drowsy_start_time:
            episode = {
                "timestamp": self.drowsy_start_time.isoformat(),
                "duration_seconds": (datetime.now() - self.drowsy_start_time).total_seconds(),
                "severity": "high" if (datetime.now() - self.drowsy_start_time).total_seconds() > 5 else "low"
            }
            self.logs.append(episode)
            self.save_logs()
    
    def save_logs(self):
        """Save logs to JSON file"""
        log_file = "drowsy_logs.json"
        with open(log_file, 'w') as f:
            json.dump(self.logs, f, indent=2)
    
    def get_logs(self):
        """Get all logged drowsy episodes"""
        return self.logs
