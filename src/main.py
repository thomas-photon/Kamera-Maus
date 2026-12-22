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
import tomllib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from computer_vision import FrameGrabber, MediaPipe
from game import RunnerGame
from gesture_controll import Gesture_controll

DEBUG_OUT = False

stop_event = threading.Event()

# Fenster-Layout (wird im Vollbild auf den Bildschirm skaliert)
# links: GUI oben, Game darunter | rechts: Kamerabild
BG_COLOR = (18, 18, 18)

# Slider links in der GUI (Pixel im GUI-Bild)
SLIDER_X = (50, 250)  # linker und rechter Slider
SLIDER_TOP = 300
SLIDER_BOTTOM = 500
SLIDER_MAX = 3  # Wert ganz unten am Slider

# Reset-Button unter den Slidern (x1, y1, x2, y2)
RESET_BUTTON = (20, 535, 580, 585)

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
        user_input = input("Bitte Auflösung auswählen (Default = 3): ")
        match user_input:
            case "1":
                return (1920, 1080)
            case "2":
                return (2560, 1440)
            case "" | "3":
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
    background = np.zeros((800, 600, 3), dtype="uint8")  # y, x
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

    # text.extend(
    #     [
    #         "Steuerung:",
    #         "g: Wechsle Maus / Game Modus",
    #         "r: reset Schieber",
    #         "' ', w: Springen",
    #         "d: Gleiten",
    #         "e: Megasprung",
    #         "s: Ducken",
    #     ]
    # )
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


def prosses_useriput_key(gesture, game, config):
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
            if config["enable_mouse_mode"] and config["enable_game_mode"]:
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


def init_config():
    script_dir = Path(__file__).resolve().parent
    config_path = script_dir.parent / "config.toml"

    print("Versuche config zu laden ...")
    try:
        with open(config_path, "rb") as config_file:
            config = tomllib.load(config_file)
    except FileNotFoundError:
        print("Config couldn't be found.")
        sys.exit(1)
    except tomllib.TOMLDecodeError:
        print("Config has a format error.")
        sys.exit(1)

    if type(config.get("cam_id")) != int:
        print("Ungültige cam_ID!")
        raise SystemExit(1)
    if type(config.get("enable_mouse_mode")) != bool:
        print("enable_mouse_mode muss ein bool sein!")
        raise SystemExit(1)
    if type(config.get("enable_game_mode")) != bool:
        print("enable_game_mode muss ein bool sein!")
        raise SystemExit(1)
    if config.get("default_mode") not in ["game", "mouse"]:
        print("default_mode muss 'game' oder 'mouse' sein!")
        raise SystemExit(1)
    if config.get("screen_size") not in ["1920x1080", "1920x1200", "2560x1440", "2560x1600"]:
        print("Ungültige Monitorauflösung!")
        raise SystemExit(1)
    if config.get("render_device") not in ["GPU", "CPU"]:
        print("Ungültiges render_device!")
        raise SystemExit(1)


    print("Config successfully loaded.")
    return config


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    config: dict = init_config()
    window_size = str(config.get("screen_size")).split("x")
    WINDOW_W = int(window_size[0])
    WINDOW_H = int(window_size[1])

    if os.name == "nt":
        print("OS: Windows")
        if config["enable_mouse_mode"]:
            from mouse_windows import WindowsMouse
            mouse = WindowsMouse()

    else:
        print("OS: Linux")
        os.environ["QT_QPA_PLATFORM"] = "xcb"  # notwendig für mediapipe auf Linux
        if config["enable_mouse_mode"]:
            from mouse_linux import LinuxMouse
            mouse = LinuxMouse()

    # Kamera und Modell initialisieren
    frame_grabber = FrameGrabber(config["cam_id"])
    cpu_render = (config["render_device"] == "CPU")
    media_pipe = MediaPipe(cpu_render)

    gesture = Gesture_controll()
    # controll_mouse: True Mausmode, False gamemode
    if config["enable_mouse_mode"] and config["enable_game_mode"]:
        gesture.gesture_controll = (config["default_mode"] != "game")
    gesture.gesture_controll = not (config["enable_game_mode"])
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

    canvas = np.zeros((WINDOW_H, WINDOW_W, 3), dtype="uint8")  # y, x
    canvas[:, :] = BG_COLOR

    last_frame_id = 0

    while not stop_event.is_set():
        ret, bgr_frame, frame_id = frame_grabber.read_latest()
        # noch kein Bild von der Kamera (z.B. direkt nach dem Start) oder kein neues
        if not ret or bgr_frame is None or frame_id == last_frame_id:
            time.sleep(0.01)
            continue
        last_frame_id = frame_id
        rgb_frame = media_pipe.get_rgb_frame(bgr_frame)

        cam_frame, points = media_pipe.hand_detection(rgb_frame)

        gesture.check_gestures(points)

        if gesture.gesture_controll:
            gesture.controll_mouse(mouse)
        else:
            last_click, last_fist = game_mode(game, last_click, last_fist)

        gui = draw_gui(gesture, fps_display)
        # canvas[0:1200, 0:600] = gui
        canvas[0:800, 0:600] = gui

        # cam target 1920x1080
        cam_w = WINDOW_W - 640
        cam_h = 1080 if WINDOW_W == 2560 else 720
        fhd_frame = cv2.resize(cam_frame, (cam_w, cam_h))
        canvas[0:cam_h, 640:WINDOW_W] = fhd_frame

        # draw_game(canvas, game)
        game_img = game.draw(font_normal)
        game_h = WINDOW_H - cam_h
        game_img = cv2.resize(game_img, (WINDOW_W, game_h), interpolation=cv2.INTER_NEAREST)
        canvas[cam_h:WINDOW_H, 0:WINDOW_W] = game_img

        frame = cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR)

        cv2.imshow(window_name, frame)
        prosses_useriput_key(gesture, game, config)

        fps += 1
        if (time.time() - fps_time) > 1:
            fps_display = fps
            fps = 0
            fps_time = time.time()

    frame_grabber.stop()
    cv2.destroyAllWindows()
