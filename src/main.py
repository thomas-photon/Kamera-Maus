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
import signal
import sys
import threading
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from PIL import Image, ImageDraw, ImageFont

from game import RunnerGame

DEBUG_OUT = True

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

stop_event = threading.Event()

# Fenster-Layout (wird im Vollbild auf den Bildschirm skaliert)
# links: GUI oben, Kamerabild darunter | rechts: Spiel
WINDOW_W = 1920
WINDOW_H = 1080
BG_COLOR = (18, 18, 18)

# Slider links in der GUI (Pixel im GUI-Bild)
SLIDER_X = (50, 250)  # linker und rechter Slider
SLIDER_TOP = 300
SLIDER_BOTTOM = 500
SLIDER_MAX = 3  # Wert ganz unten am Slider

# Reset-Button unter den Slidern (x1, y1, x2, y2)
RESET_BUTTON = (20, 535, 580, 585)

# Standardwerte für die Schwellen
DEFAULT_THRESHOLD_ON = 0.35
DEFAULT_THRESHOLD_OFF = 0.55

# Maus
DEADZONE: float = 2.0

font_normal: ImageFont.FreeTypeFont
font_title: ImageFont.FreeTypeFont


def handle_sigterm(signum, frame):
    stop_event.set()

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


def get_bg_size():
    try:
        print("Wähle die Monitor grösse:")
        print("1: 1920x1080")
        print("2: 2560x1440")
        print("3: 2560x1600")
        user_input = input("Bitte Auflösung auswählen (Default = 2): ")
        match user_input:
            case "" | "2":
                return (2560, 1440)
            case "1":
                return (1920, 1080)
            case "3":
                return (2560, 1600)
            case _:  # fallback bei falschem input
                return (1920, 1080)

    except KeyboardInterrupt:
        sys.exit(1)

def get_render_device():
    try:
        print("Render Gerät wählen:")
        user_input = input("1: CPU\t2: GPU (Default = 2): ")
        return user_input == "1"

    except KeyboardInterrupt:
        sys.exit(1)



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


def init_model(cpu_render):
    # Modellpfad
    script_dir = Path(__file__).resolve().parent.parent
    model_path = str(script_dir / "assets" / "models" / "hand_landmarker.task")

    # MediaPipe Optionen
    if cpu_render:
        base_options = python.BaseOptions(
            model_asset_path=model_path,
            delegate=python.BaseOptions.Delegate.CPU
        )
    else:
        base_options = python.BaseOptions(
            model_asset_path=model_path,
            delegate=python.BaseOptions.Delegate.GPU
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
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)  # 720p für 16:9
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

    def read_latest(self):
        with self._lock:
            return self._ret, self._frame, self._frame_id

    def stop(self) -> None:
        self._stopped = True
        self._thread.join(timeout=1.0)

def get_rgb_frame(frame):
    # Bild spiegeln
    frame = cv2.flip(frame, 1)

    # OpenCV verwendet BGR, MediaPipe braucht RGB
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return rgb_frame


def hand_detection(rgb_frame):
    height, width, _ = rgb_frame.shape

    # MediaPipe Image erstellen
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

    # Hand erkennen (im VIDEO Modus braucht es einen Zeitstempel in ms)
    timestamp_ms = int(time.monotonic() * 1000)
    result = landmarker.detect_for_video(mp_image, timestamp_ms)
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


class Gesture_controll:
    def __init__(self):
        self.gesture_controll = True  # if true game disabled
        self.BNT_R = False
        self.BNT_L = False
        self.BNT_R_old = False
        self.BNT_L_old = False
        self.pos_x = 0
        self.pos_y = 0
        self.pos_x_old = 0
        self.pos_y_old = 0
        self.dist_left = 0
        self.dist_right = 0

        self.fist_threshold_ON = 0.3
        self.fist_threshold_OFF = 0.40
        self.fist_ratio = 0
        self.is_fist = False

        # relative Thresholds
        self.reset_thresholds()

    def reset_thresholds(self):
        self.click_threshold_ON = DEFAULT_THRESHOLD_ON
        self.click_threshold_OFF = DEFAULT_THRESHOLD_OFF

    def _reset_stats(self):
        self.dist_left = 0
        self.dist_right = 0
        self.fist_ratio = 0

    def _calc_hand_dist(self, points):
        """try to detect a hand and calc the distanz between the fingers.
        returns True if a hand was detectet"""
        pts = np.array(points, dtype=float)

        if len(pts) < 21:
            self.BNT_L = False
            self.BNT_R = False
            self._reset_stats()
            return False

        hand_size = np.linalg.norm(pts[9] - pts[0])

        # self.pos_x, self.pos_y = pts[8]
        self.pos_x, self.pos_y = np.mean(pts, axis=0)

        # normalisierte Fingerabstände
        self.dist_left = np.linalg.norm(pts[8] - pts[4]) / hand_size
        self.dist_right = np.linalg.norm(pts[12] - pts[4]) / hand_size

        # Faust-Erkennung (Zeige-, Mittel-, Ring-, Kleinfinger zur Handfläche eingeklappt)
        fingertip_indices = (8, 12, 16, 20)
        # fingertip_indices = (16, 20)
        palm_center = (pts[0] + pts[9]) * 0.5
        dist_fists = []
        for idx in fingertip_indices:
            dist_fists.append(np.linalg.norm(pts[idx] - palm_center) / hand_size)
        self.fist_ratio = np.mean(dist_fists)

        return True

    def _check_clicks(self):
        """detect fist, left or right click"""
        if not self.is_fist and self.fist_ratio < self.fist_threshold_ON:
            self.is_fist = True
            if DEBUG_OUT:
                print("Faust erkannt")
        elif self.is_fist and self.fist_ratio > self.fist_threshold_OFF:
            self.is_fist = False
            if DEBUG_OUT:
                print("Hand geöffnet")

        # wenn eine faust gemacht wird sollen keine finger detekeirt werden
        # da eh beide True wären
        if self.is_fist:
            return

        # Linksklick
        if not self.BNT_L and self.dist_left < self.click_threshold_ON:
            self.BNT_L = True
            if DEBUG_OUT:
                print("Linksklick")

        elif self.BNT_L and self.dist_left > self.click_threshold_OFF:
            self.BNT_L = False

        # Rechtsklick
        if not self.BNT_R and self.dist_right < self.click_threshold_ON:
            self.BNT_R = True
            if DEBUG_OUT:
                print("Rechtsklick")

        elif self.BNT_R and self.dist_right > self.click_threshold_OFF:
            self.BNT_R = False


    def check_gestures(self, points):
        found_hand = self._calc_hand_dist(points)
        if not found_hand:
            return

        self._check_clicks()

    def _calc_mouse_move(self, p_ist, p_old) -> float:
        delta = p_ist - p_old

        if abs(delta) <= DEADZONE:
            return 0.0

        return delta

    def controll_mouse(self, mouse):
        if self.is_fist:
            delta_x = self._calc_mouse_move(self.pos_x, self.pos_x_old)
            delta_y = self._calc_mouse_move(self.pos_y, self.pos_y_old)

            mouse.move_mouse(delta_x, delta_y)
            self.pos_x_old = self.pos_x
            self.pos_y_old = self.pos_y
        else:
            self.pos_x_old = self.pos_x
            self.pos_y_old = self.pos_y

        if self.BNT_L and not self.BNT_L_old:
            threading.Thread(target=mouse.click_left, daemon=True).start()
            self.BNT_L_old = True
        elif not self.BNT_L:
            self.BNT_L_old = False

        if self.BNT_R and not self.BNT_R_old:
            threading.Thread(target=mouse.click_right, daemon=True).start()
            self.BNT_R_old = True
        elif not self.BNT_R:
            self.BNT_R_old = False


def value_to_slider_y(value):
    return int(SLIDER_TOP + (SLIDER_BOTTOM - SLIDER_TOP) / SLIDER_MAX * value)


def slider_y_to_value(y):
    return (y - SLIDER_TOP) / (SLIDER_BOTTOM - SLIDER_TOP) * SLIDER_MAX


def gui_add_slider(background, x, gesture, dist):
    cv2.line(background, (x, SLIDER_BOTTOM), (x, SLIDER_TOP), (150, 150, 150), 10)

    y_on = value_to_slider_y(gesture.click_threshold_ON)
    cv2.line(background, (x - 10, y_on), (x + 10, y_on), (250, 0, 150), 10)

    y_off = value_to_slider_y(gesture.click_threshold_OFF)
    cv2.line(background, (x - 10, y_off), (x + 10, y_off), (250, 150, 0), 10)

    y = dist if dist > 0 else SLIDER_MAX
    cv2.line(background, (x, SLIDER_BOTTOM), (x, value_to_slider_y(y)), (0, 0, 250), 10)


# welcher Marker gerade mit der Maus gezogen wird ("on", "off" oder None)
dragged_marker = None


def on_mouse(event, x, y, flags, gesture):
    # Schwellwerte mit der Maus an den Slidern verschieben
    global dragged_marker

    # Klick auf Reset-Button
    x1, y1, x2, y2 = RESET_BUTTON
    if event == cv2.EVENT_LBUTTONDOWN and x1 <= x <= x2 and y1 <= y <= y2:
        gesture.reset_thresholds()
        return

    if event == cv2.EVENT_LBUTTONDOWN:
        on_slider = any(abs(x - sx) < 25 for sx in SLIDER_X)
        if not on_slider or not (SLIDER_TOP - 10 <= y <= SLIDER_BOTTOM + 10):
            return

        # den Marker nehmen der näher an der Maus ist
        value = slider_y_to_value(y)
        dist_on = abs(value - gesture.click_threshold_ON)
        dist_off = abs(value - gesture.click_threshold_OFF)
        dragged_marker = "on" if dist_on < dist_off else "off"

    elif event == cv2.EVENT_LBUTTONUP:
        dragged_marker = None

    if dragged_marker is None:
        return

    if event in (cv2.EVENT_LBUTTONDOWN, cv2.EVENT_MOUSEMOVE):
        value = min(max(slider_y_to_value(y), 0), SLIDER_MAX)
        if dragged_marker == "on":
            gesture.click_threshold_ON = value
        else:
            gesture.click_threshold_OFF = value


def draw_active_indicator(canvas, pos_x, state):
    if state:
        cv2.circle(canvas, (pos_x, 250), 20, (0, 200, 200), -1)
    else:
        cv2.circle(canvas, (pos_x, 250), 20, (0, 200, 200), 5)


def draw_gui(gesture: Gesture_controll, fps: int):
    """return a 600x400 px info box"""
    background = np.zeros((900, 600, 3), dtype="uint8")  # y, x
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
    draw.text(
        (380, 180),
        f"f: {gesture.fist_ratio:.2f}",
        font=font_normal,
        fill=(277, 277, 277),
    )

    # Reset-Button
    draw.rectangle(RESET_BUTTON, outline=(150, 150, 150), width=3)
    button_center = (
        (RESET_BUTTON[0] + RESET_BUTTON[2]) // 2,
        (RESET_BUTTON[1] + RESET_BUTTON[3]) // 2,
    )
    draw.text(
        button_center, "Reset (r)", font=font_normal, fill=(230, 230, 230), anchor="mm"
    )

    if gesture.gesture_controll:
        text = ["Mode: Mausmodus"]
    else:
        text = ["Mode: Gamemodus"]

    text.extend(["Steuerung:", "g: Wechsle Maus / Game Modus",
            "r: reset Schieber", "' ', w: Springen", "s: Ducken", "e: Gleiten"])
    for n, i in enumerate(text):
        draw.text((20, 600 + n * 40), i, font=font_normal, fill=(230, 230, 230))

    background[:] = pil_img

    gui_add_slider(background, 50, gesture, gesture.dist_left)
    gui_add_slider(background, 250, gesture, gesture.dist_right)
    gui_add_slider(background, 450, gesture, gesture.fist_ratio)

    draw_active_indicator(background, 50, gesture.BNT_L)
    draw_active_indicator(background, 250, gesture.BNT_R)
    draw_active_indicator(background, 450, gesture.is_fist)

    return background


def prosses_useriput_key(gesture, game):
    key = cv2.waitKey(1) & 0xFF
    match chr(key):
        case "q":
            stop_event.set()
        case "r":
            gesture.reset_thresholds()
        case " " | "w":
            game.jump()
        case "s":
            game.duck_delay(0.3)
        case "d":
            game.glide_delay(0.8)
        case "e":
            game.mega_jump()
        case "j":
            gesture.click_threshold_OFF += 0.1
        case "k":
            gesture.click_threshold_OFF -= 0.1
        case "h":
            gesture.click_threshold_ON -= 0.1
        case "l":
            gesture.click_threshold_ON += 0.1
        case "g":
            gesture.gesture_controll = not gesture.gesture_controll

    gesture.click_threshold_ON = max(0, gesture.click_threshold_ON)
    gesture.click_threshold_OFF = max(
        gesture.click_threshold_ON, gesture.click_threshold_OFF
    )
    gesture.click_threshold_OFF = min(3, gesture.click_threshold_OFF)
    gesture.click_threshold_ON = min(
        gesture.click_threshold_ON, gesture.click_threshold_OFF
    )


def game_mode(game, last_click, last_fist):
    # bei einer Faust werden die Pinch-Buttons nicht mehr aktualisiert
    # (bleiben auf dem alten Wert) -> im Spiel dann ignorieren
    fist = gesture.is_fist
    left = gesture.BNT_L and not fist
    right = gesture.BNT_R and not fist

    # nur beim Übergang offen -> zu springen, nicht dauerhaft
    if left and not last_click:
        game.jump()

    # Faust ballen = Megasprung (auch nur beim Übergang)
    if fist and not last_fist:
        game.mega_jump()

    # beide Finger gleichzeitig = gleiten (oder Taste "d")
    both = left and right
    game.glide(both)

    # Ducken solange Daumen + Mittelfinger zusammen sind (oder Taste "s" kurz gedrückt)
    game.duck(right and not both)

    game.update()
    return left, fist

if __name__ == "__main__":
    if os.name == "nt":
        print("OS: Windows")
        from mouse_windows import WindowsMouse

        mouse = WindowsMouse()

    else:
        print("OS: Linux")
        from mouse_linux import LinuxMouse

        mouse = LinuxMouse()
        os.environ["QT_QPA_PLATFORM"] = "xcb"  # notwendig für mediapipe auf Linux

    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    cpu_render = get_render_device()
    WINDOW_W, WINDOW_H = get_bg_size()

    # Kamera auswählen
    cam_num = get_cam_num()
    print(f"Gewählte Kamera: {cam_num}")

    # Kamera und Modell initialisieren
    # cap = init_cam(cam_num)
    frame_grabber = FrameGrabber(cam_num)
    landmarker = init_model(cpu_render)

    gesture = Gesture_controll()
    game = RunnerGame()
    last_click = False  # für Flankenerkennung beim Springen
    last_fist = False  # für Flankenerkennung beim Megasprung

    init_font()

    # OpenCV-Fenster und Trackbars erstellen
    window_name = "Kamera-Maus"
    cv2.namedWindow(
        window_name,
        cv2.WINDOW_NORMAL | cv2.WINDOW_GUI_NORMAL,
    )
    cv2.setWindowProperty(
        window_name,
        cv2.WND_PROP_FULLSCREEN,
        cv2.WINDOW_FULLSCREEN,
    )
    cv2.setMouseCallback(window_name, on_mouse, gesture)

    fps = 0
    fps_time = 0
    fps_display = 0

    canvas = np.zeros((1440, 2560, 3), dtype="uint8")  # y, x
    canvas[:, :] = BG_COLOR

    last_frame_id = 0

    while not stop_event.is_set():
        ret, bgr_frame, frame_id = frame_grabber.read_latest()
        if ret and frame_id == last_frame_id:
            time.sleep(0.01)
            continue
        last_frame_id = frame_id
        rgb_frame = get_rgb_frame(bgr_frame)

        cam_frame, points = hand_detection(rgb_frame)

        gesture.check_gestures(points)

        if gesture.gesture_controll:
            gesture.controll_mouse(mouse)
        else:
            last_click, last_fist = game_mode(game, last_click, last_fist)

        gui = draw_gui(gesture, fps_display)
        canvas[0:900, 0:600] = gui

        # cam target 1920x1080
        fhd_frame = cv2.resize(cam_frame, (1920, 1080))
        canvas[0:1080, 640:2560] = fhd_frame

        # draw_game(canvas, game)
        game_img = game.draw(font_normal)
        game_img = cv2.resize(game_img, (2560, 360), interpolation=cv2.INTER_NEAREST)
        canvas[1080:1440, 0:2560] = game_img

        frame = cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR)
        frame = cv2.resize(frame, (WINDOW_W, WINDOW_H), interpolation=cv2.INTER_NEAREST)

        cv2.imshow(window_name, frame)
        prosses_useriput_key(gesture, game)

        fps += 1
        if (time.time() - fps_time) > 1:
            fps_display = fps
            fps = 0
            fps_time = time.time()

    frame_grabber.stop()
    cv2.destroyAllWindows()
    landmarker.close()
