import threading

import numpy as np

DEBUG_OUT = False

# Maus
DEADZONE: float = 2.0

# Standardwerte für die Schwellen
DEFAULT_THRESHOLD_ON = 0.35
DEFAULT_THRESHOLD_OFF = 0.55


class GestureControl:
    def __init__(self):
        self.gesture_control = True  # if true game disabled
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
        """try to detect a hand and calc the distance between the fingers.
        returns True if a hand was detected"""
        pts = np.array(points, dtype=float)

        if len(pts) < 21:
            # Hand verloren -> alle Zustände zurücksetzen,
            # sonst bleibt z.B. is_fist für immer hängen
            self.BNT_L = False
            self.BNT_R = False
            self.is_fist = False
            self._reset_stats()
            return False

        hand_size = np.linalg.norm(pts[9] - pts[0])
        if hand_size <= 0:
            # degenerate Landmarks (alle Punkte gleich) -> wie "keine Hand" behandeln
            return False

        palm_center = (pts[0] + pts[9]) * 0.5
        self.pos_x, self.pos_y = palm_center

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

        # wenn eine Faust gemacht wird sollen keine Finger detektiert werden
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

    def control_mouse(self, mouse):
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
