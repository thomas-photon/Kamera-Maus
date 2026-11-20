#!/usr/bin/env python3

# ==============================================================================
# PROJEKT:          Kamera-Maus (Bildverarbeitung 2 Projektarbeit)
# BESCHREIBUNG:     PC-Maus steuerung mittels Kamera
#
# AUTOR:            Gulia Benz & Thomas Zwicker
# DATUM:            21.10.2026
# VERSION:          1.0
#
# SYSTEM-REQ:       Windows, Linux
# ==============================================================================

import os
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from PIL import Image, ImageDraw, ImageFont

# fmt: off
# Verbindungen zwischen den 21 Handpunkten
connections = [
    (0, 1), (1, 2), (2, 3), (3, 4),  # Daumen
    (0, 5), (5, 6), (6, 7), (7, 8),  # Zeigefinger
    (5, 9), (9, 10), (10, 11), (11, 12),  # Mittelfinger
    (9, 13), (13, 14), (14, 15), (15, 16),  # Ringfinger
    (13, 17), (17, 18), (18, 19), (19, 20),  # Kleiner Finger
    (0, 17),  # Handkante
]
# fmt: on

font_normal: ImageFont.FreeTypeFont
font_title: ImageFont.FreeTypeFont


def init_font():
    global font_normal, font_title
    script_dir = Path(__file__).resolve().parent.parent
    font_path = script_dir / "assets" / "fonts" / "CommitMono-400-Regular.otf"

    try:
        font_normal = ImageFont.truetype(font_path, 32)
        font_title = ImageFont.truetype(font_path, 52)
    except OSError:
        font_normal = ImageFont.load_default()
        font_title = ImageFont.load_default()


def init_model():
    # Modellpfad
    script_dir = Path(__file__).resolve().parent.parent
    model_path = str(script_dir / "assets" / "models" / "hand_landmarker.task")

    # MediaPipe Optionen
    base_options = python.BaseOptions(model_asset_path=model_path)

    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    # Hand Landmarker erstellen
    landmarker = vision.HandLandmarker.create_from_options(options)
    return landmarker


def init_cam(cam_num):
    # Kamera öffnen
    cap = cv2.VideoCapture(cam_num)

    if not cap.isOpened():
        print(f"\nKamera {cam_num} konnte nicht geöffnet werden.")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)  # 720p für 16:9
    cap.set(cv2.CAP_PROP_FPS, 30)

    if 1:
        width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        fps = cap.get(cv2.CAP_PROP_FPS)
        print(f"Auflösung: {width}x{height} bei {fps} FPS")

    return cap


def get_frame(cap):
    ret, frame = cap.read()

    if not ret:
        print("Kamerabild konnte nicht gelesen werden.")
        return

    # Bild spiegeln
    frame = cv2.flip(frame, 1)

    # OpenCV verwendet BGR, MediaPipe braucht RGB
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return rgb_frame


def hand_detection(rgb_frame):
    # MediaPipe Image erstellen
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

    # Hand erkennen
    result = landmarker.detect(mp_image)
    points = []  # Landmark-Koordinaten

    # Wenn eine Hand erkannt wurde
    if result.hand_landmarks:
        for hand_landmarks in result.hand_landmarks:
            height, width, _ = rgb_frame.shape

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


class Gesture_controll:
    def __init__(self):
        self.BNT_R = False
        self.BNT_L = False
        self.pos_x = 0
        self.pos_y = 0
        self.dist_left = 0
        self.dist_right = 0

        # relative Thresholds
        self.click_threshold_ON = 0.35
        self.click_threshold_OFF = 0.55

    def check_gestures(self, points):
        pts = np.array(points, dtype=float)

        if len(pts) < 21:
            self.BNT_L = False
            self.BNT_R = False
            self.reset_stats()
            return

        hand_size = np.linalg.norm(pts[9] - pts[0])

        # normalisierte Fingerabstände
        self.dist_left = np.linalg.norm(pts[8] - pts[4]) / hand_size
        self.dist_right = np.linalg.norm(pts[12] - pts[4]) / hand_size

        # Linksklick
        if not self.BNT_L and self.dist_left < self.click_threshold_ON:
            self.BNT_L = True
            print("Linksklick")

        elif self.BNT_L and self.dist_left > self.click_threshold_OFF:
            self.BNT_L = False

        # Rechtsklick
        if not self.BNT_R and self.dist_right < self.click_threshold_ON:
            self.BNT_R = True
            print("Rechtsklick")

        elif self.BNT_R and self.dist_right > self.click_threshold_OFF:
            self.BNT_R = False

        self.pos_x, self.pos_y = pts[8]

    def reset_stats(self):
        # self.pos_x = 0
        # self.pos_y = 0
        self.dist_left = 0
        self.dist_right = 0


def get_cam_num():
    try:
        user_input = input("Bitte Kamera ID auswählen (Default = 0): ")
        if user_input == "":
            return 0

        else:
            return int(user_input)
    except KeyboardInterrupt:
        sys.exit(1)
    except ValueError:
        print("Keine gültige cap!")
        sys.exit(1)


def gui_add_slider(background, x, gesture, dist):
    cv2.line(background, (x, 500), (x, 300), (150, 150, 150), 10)

    y_on = int(300 + 200 / 3 * gesture.click_threshold_ON)
    cv2.line(background, (x - 10, y_on), (x + 10, y_on), (250, 0, 150), 10)

    y_off = int(300 + 200 / 3 * gesture.click_threshold_OFF)
    cv2.line(background, (x - 10, y_off), (x + 10, y_off), (250, 150, 0), 10)

    y = dist if dist > 0 else 3
    y_pos = int(300 + 200 / 3 * y)
    cv2.line(background, (x, 500), (x, y_pos), (0, 0, 250), 10)


def draw_gui(rgb_frame, gesture: Gesture_controll, fps: int):
    background = np.zeros((600, 400, 3), dtype="uint8")  # y, x
    background[:, :] = (18, 18, 18)

    pil_img = Image.fromarray(background)
    draw = ImageDraw.Draw(pil_img)
    draw.text((20, 20), "Kamera-Maus", font=font_title, fill=(277, 277, 277))
    draw.text((20, 80), f"FPS: {fps}", font=font_normal, fill=(277, 277, 277))
    draw.text(
        (20, 120), f"x: {gesture.pos_x:.0f}", font=font_normal, fill=(277, 277, 277)
    )
    draw.text(
        (200, 120), f"y: {gesture.pos_y:.0f}", font=font_normal, fill=(277, 277, 277)
    )
    draw.text(
        (20, 180), f"l: {gesture.dist_left:.2f}", font=font_normal, fill=(277, 277, 277)
    )
    draw.text(
        (200, 180),
        f"r: {gesture.dist_right:.2f}",
        font=font_normal,
        fill=(277, 277, 277),
    )

    background[:] = pil_img

    gui_add_slider(background, 50, gesture, gesture.dist_left)
    gui_add_slider(background, 250, gesture, gesture.dist_right)

    if gesture.BNT_L:
        cv2.circle(background, (50, 250), 20, (0, 200, 200), -1)
    else:
        cv2.circle(background, (50, 250), 20, (0, 200, 200), 5)

    if gesture.BNT_R:
        cv2.circle(background, (250, 250), 20, (0, 200, 200), -1)
    else:
        cv2.circle(background, (250, 250), 20, (0, 200, 200), 5)

    rgb_frame[: background.shape[0], : background.shape[1]] = background


def controll_windows():
    # Bildschirmgrösse holen
    screen_width, screen_height = pyautogui.size()

    # Zeigefingerspitze = Landmark 8
    index_x, index_y = points[8]
    print(index_x, index_y)

    # Kamerakoordinaten auf Bildschirmkoordinaten umrechnen
    mouse_x = int(index_x / width * screen_width)
    mouse_y = int(index_y / height * screen_height)

    # Maus bewegen
    pyautogui.moveTo(mouse_x, mouse_y)


if __name__ == "__main__":
    if os.name == "nt":
        # print("Windows")
        import pyautogui

    else:
        # print("linux")
        # import evdev
        # from evdev import ecodes as e

        os.environ["QT_QPA_PLATFORM"] = "xcb"  # notwendig für mediapipe auf Linux

    # Kamera auswählen
    cam_num = get_cam_num()
    print(f"Gewählte Kamera: {cam_num}")

    # Kamera und Modell initialisieren
    cap = init_cam(cam_num)
    landmarker = init_model()

    gesture = Gesture_controll()

    init_font()

    # OpenCV-Fenster und Trackbars erstellen
    window_name = "Kamera-Maus"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(window_name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    fps = 0
    fps_time = 0
    fps_display = 0

    while True:
        rgb_frame = get_frame(cap)
        if rgb_frame is None:
            continue

        rgb_frame, points = hand_detection(rgb_frame)

        gesture.check_gestures(points)

        draw_gui(rgb_frame, gesture, fps_display)

        frame = cv2.cvtColor(rgb_frame, cv2.COLOR_RGB2BGR)

        cv2.imshow(window_name, frame)

        key = cv2.waitKey(1) & 0xFF
        match chr(key):
            case "q":
                break
            case "j":
                gesture.click_threshold_OFF += 0.1
            case "k":
                gesture.click_threshold_OFF -= 0.1
            case "h":
                gesture.click_threshold_ON -= 0.1
            case "l":
                gesture.click_threshold_ON += 0.1

        gesture.click_threshold_ON = max(0, gesture.click_threshold_ON)
        gesture.click_threshold_OFF = max(
            gesture.click_threshold_ON, gesture.click_threshold_OFF
        )
        gesture.click_threshold_OFF = min(3, gesture.click_threshold_OFF)
        gesture.click_threshold_ON = min(
            gesture.click_threshold_ON, gesture.click_threshold_OFF
        )

        fps += 1
        if (time.time() - fps_time) > 1:
            fps_display = fps
            fps = 0
            fps_time = time.time()

    cap.release()
    cv2.destroyAllWindows()
    landmarker.close()
