
import math
import random
import time
from PySide6.QtCore import QObject, QThread, Signal

from statemanager import StateManager
class CorneringData(QObject):
    dataUpdated = Signal(dict)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

    def update(self, raw: dict) -> None:
        self.dataUpdated.emit(raw)


class TcpDataThread(QThread):
    dataReceived = Signal(dict)

    def __init__(self, state: StateManager, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._interval  = int(state.get("telemetry", "update_interval_ms", default=100))
        self._stop_flag = False

    def run(self) -> None:
        t = 0.0
        while not self._stop_flag:
            t += 0.05
            
            # --- Base dynamics ---
            speed = max(0.0, 80 + math.sin(t * 0.25) * 50 + random.gauss(0, 0.5))
            g_force = abs(math.sin(t * 0.4)) * 2.1 + random.gauss(0, 0.02)
            
            # --- Engine & Drivetrain ---
            # Simulate gear changes based on speed (roughly 1 gear every 30 km/h)
            gear = max(1, min(6, int((speed + 10) / 30))) if speed > 5 else 0 
            # Simulate RPM sweeps climbing with speed in the current gear, plus some vibration
            rpm = 1200 if speed < 5 else 3500 + ((speed % 30) / 30.0) * 4000 + random.gauss(0, 50)
            
            # --- Lap Timings (Simulating a ~1:35.000 lap) ---
            lap_time_ms = (t * 1000) % 95000 # Loops continuously from 0 to 95,000 ms
            
            self.dataReceived.emit({
                # --- Original Nav/Base Data ---
                "speed":     speed,
                "latitude":  11.1271 + math.sin(t * 0.08) * 0.012,
                "longitude": 78.6569 + math.cos(t * 0.08) * 0.012,
                "direction": (t * 18) % 360,
                "fog":       max(0.0, min(100.0, 25 + math.sin(t * 0.18) * 22)),
                "doppler":   speed + math.sin(t * 0.7) * 8,
                "g_force":   g_force,
                "yaw_rate":  math.sin(t * 0.35) * 45,
                "timestamp": time.time(),
                
                # --- RPM & Gear ---
                "rpm":  rpm,
                "gear": gear,
                
                # --- Temperatures (°C) ---
                "coolant_temp": 88.0 + math.sin(t * 0.1) * 4.0 + random.gauss(0, 0.2),
                "oil_temp":     105.0 + math.sin(t * 0.08) * 6.0 + random.gauss(0, 0.3),
                "intake_temp":  38.0 + math.sin(t * 0.05) * 2.0,
                
                # --- Lap Timings (in ms) ---
                "lap_time_ms": lap_time_ms,
                "last_lap_ms": 95450,       # 1:35.450
                "best_lap_ms": 94120,       # 1:34.120
                "sector1_ms":  31500,       # Static mock sector 1
                "sector2_ms":  32200,       # Static mock sector 2
                "sector3_ms":  31750 if lap_time_ms > 63700 else 0, # Only populate if past s2
                "delta_ms":    math.sin(t * 0.2) * 450, # +/- 450ms delta variance
                
                # --- Tyres: Temperatures (°C) and Pressures (PSI) ---
                # Adding some slight variances depending on the corner (e.g. front left works harder)
                "tyre_temp_fl": 85.0 + g_force * 5 + random.gauss(0, 0.5),
                "tyre_pres_fl": 26.5 + math.sin(t * 0.1) * 0.5,
                
                "tyre_temp_fr": 82.0 + g_force * 3 + random.gauss(0, 0.5),
                "tyre_pres_fr": 26.2 + math.sin(t * 0.11) * 0.5,
                
                "tyre_temp_rl": 88.0 + (speed/160)*10 + random.gauss(0, 0.5),
                "tyre_pres_rl": 25.8 + math.sin(t * 0.09) * 0.5,
                
                "tyre_temp_rr": 87.0 + (speed/160)*10 + random.gauss(0, 0.5),
                "tyre_pres_rr": 25.6 + math.sin(t * 0.12) * 0.5,
            })
            self.msleep(self._interval)

    def stop(self) -> None:
        self._stop_flag = True
        self.quit()
        self.wait(3000)