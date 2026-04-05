import threading
import time
import winsound
from datetime import datetime


class AlertSystem:
    def __init__(self):
        """Initialize alert system"""
        self.alert_active = False
        self.alert_thread = None
        self.stop_event = threading.Event()
    
    def trigger_alert(self):
        """Trigger audio alert"""
        if not self.alert_active:
            self.alert_active = True
            self.stop_event.clear()
            self.alert_thread = threading.Thread(target=self._play_alert, daemon=True)
            self.alert_thread.start()
            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔔 ALERT TRIGGERED!")
    
    def _play_alert(self):
        """Play alert sound in loop"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔴 [ALERT] BUZZER ACTIVATED! DRIVER IS DROWSY!")
        beep_count = 0
        while self.alert_active and not self.stop_event.is_set():
            try:
                # LOUD buzzer pattern with multiple rapid beeps
                for i in range(5):
                    winsound.Beep(1500, 250)  # 1500 Hz, 250ms - LOUD
                    time.sleep(0.05)
                    beep_count += 1
                time.sleep(0.2)
                print(f"[BUZZER] Played {beep_count} beeps so far...")
                
            except Exception as e:
                print(f"[ALERT ERROR] {e}")
                break
    
    def stop_alert(self):
        """Stop alert"""
        if self.alert_active:
            self.alert_active = False
            self.stop_event.set()
            if self.alert_thread:
                self.alert_thread.join(timeout=1)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Alert stopped")
    
    def stop(self):
        """Cleanup"""
        self.stop_alert()
