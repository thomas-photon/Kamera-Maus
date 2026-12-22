import sys
import threading
import time
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

DEBUG_OUT = False

# fmt: off
# Verbindungen zwischen den 21 Handpunkten
connections = [
    (0, 1),   (1, 2),   (2, 3),   (3, 4),    # Daumen
    (0, 5),   (5, 6),   (6, 7),   (7, 8),    # Zeigefinger
    (5, 9),   (9, 10),  (10, 11), (11, 12),  # Mittelfinger
    (9, 13),  (13, 14), (14, 15), (15, 16),  # Ringfinger
    (13, 17), (17, 18), (18, 19), (19, 20),  # Kleiner Finger
    (0, 17),  # Handkante
]
# fmt: on


class FrameGrabber:
    def __init__(self, cam_num: int) -> None:
        self._lock = threading.Lock()
        self._frame = None
        self._frame_id = 0
        self._ret = False
        self._stopped = False
        self._thread = threading.Thread(target=self._loop, daemon=True)

        # Kamera öffnen
        self._cap = cv2.VideoCapture(cam_num)

        if not self._cap.isOpened():
            print(f"\nKamera {cam_num} konnte nicht geöffnet werden.")
            sys.exit(1)

        self._cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)  # 1080p für 16:9
        self._cap.set(cv2.CAP_PROP_FPS, 30)

        if DEBUG_OUT:
            width = self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)
            height = self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
            fps = self._cap.get(cv2.CAP_PROP_FPS)
            print(f"Auflösung: {width}x{height} bei {fps} FPS")

        self.start()

    def __del__(self):
        self._cap.release()

    def start(self):
        self._thread.start()

    def _loop(self) -> None:
        while not self._stopped:
            ret, frame = self._cap.read()
            with self._lock:
                self._ret = ret
                if ret:
                    self._frame = frame
                    self._frame_id += 1

            if not ret:
                # Kamera liefert gerade kein Bild (z.B. abgesteckt):
                # kurz warten, statt mit 100% CPU zu rotieren
                time.sleep(0.05)

    def read_latest(self):
        with self._lock:
            return self._ret, self._frame, self._frame_id

    def stop(self) -> None:
        self._stopped = True
        self._thread.join(timeout=1.0)


class MediaPipe:
    def __init__(self, cpu_render):
        self.landmarker = None
        try:
            self.landmarker = self.init_model(cpu_render)
        except NotImplementedError:
            # z.B. unter Windows: MediaPipe ist ohne GPU-Support gebaut
            if cpu_render:
                raise
            print("GPU wird nicht unterstützt -> CPU wird benutzt.")
            self.landmarker = self.init_model(True)
        except FileNotFoundError:
            # Modelldatei fehlt (assets/models/hand_landmarker.task)
            print("Hand-Modell wurde nicht gefunden.")
            print("Datei erwartet unter: assets/models/hand_landmarker.task")
            sys.exit(1)

    def __del__(self):
        if self.landmarker is not None:
            self.landmarker.close()

    @staticmethod
    def init_model(cpu_render: bool):
        # Modellpfad
        script_dir = Path(__file__).resolve().parent.parent
        model_path = str(script_dir / "assets" / "models" / "hand_landmarker.task")

        # MediaPipe Optionen
        if cpu_render:
            base_options = python.BaseOptions(
                model_asset_path=model_path, delegate=python.BaseOptions.Delegate.CPU
            )
        else:
            base_options = python.BaseOptions(
                model_asset_path=model_path, delegate=python.BaseOptions.Delegate.GPU
            )

        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,  # nutzt Tracking zwischen Frames -> schneller
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        # Hand Landmarker erstellen
        landmarker = vision.HandLandmarker.create_from_options(options)
        return landmarker

    def get_rgb_frame(self, frame):
        # Bild spiegeln
        frame = cv2.flip(frame, 1)

        # OpenCV verwendet BGR, MediaPipe braucht RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return rgb_frame

    def hand_detection(self, rgb_frame):
        height, width, _ = rgb_frame.shape

        # MediaPipe Image erstellen
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        # Hand erkennen (im VIDEO Modus braucht es einen Zeitstempel in ms)
        timestamp_ms = int(time.monotonic() * 1000)
        result = self.landmarker.detect_for_video(mp_image, timestamp_ms)
        points = []  # Landmark-Koordinaten

        # Wenn eine Hand erkannt wurde
        if result.hand_landmarks:
            for hand_landmarks in result.hand_landmarks:
                for landmark in hand_landmarks:
                    x = int(landmark.x * width)
                    y = int(landmark.y * height)

                    points.append((x, y))

                # Linien zeichnen
                for start, end in connections:
                    cv2.line(rgb_frame, points[start], points[end], (255, 0, 0), 2)

                # Punkte zeichnen
                for x, y in points:
                    cv2.circle(rgb_frame, (x, y), 5, (0, 255, 0), -1)

        return rgb_frame, points
