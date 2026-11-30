# ==============================================================================
# Kleines Jump-and-Run Spiel, gesteuert über die Klick-Geste.
# Alles wird direkt in ein numpy Array gezeichnet (nur Text kommt über PIL).
# ==============================================================================

import random
import time

import numpy as np
from PIL import Image, ImageDraw

# Spielfeld (Pixel)
WIDTH = 800
HEIGHT = 250
GROUND_Y = 210

# Farben (RGB, gleiche wie im Rest der GUI)
BG_COLOR = (18, 18, 18)
GROUND_COLOR = (150, 150, 150)
PLAYER_COLOR = (0, 200, 200)
OBSTACLE_COLOR = (250, 0, 150)
TEXT_COLOR = (230, 230, 230)

# Spieler
PLAYER_X = 80
PLAYER_W = 30
PLAYER_H = 40

# Physik (alles in Pixel pro Sekunde)
GRAVITY = 2500
JUMP_SPEED = 750
START_SPEED = 220
SPEED_INCREASE = 4  # wie viel schneller pro Sekunde

# kleine Toleranz, damit es sich nicht unfair anfühlt
HITBOX_MARGIN = 4


class RunnerGame:
    def __init__(self):
        self.highscore = 0
        self.started = False
        self.reset()

    def reset(self):
        self.player_y = GROUND_Y - PLAYER_H  # obere Kante vom Spieler
        self.vel_y = 0
        self.on_ground = True

        self.obstacles = []  # jedes Hindernis: [x, breite, höhe]
        self.next_spawn = 1.0  # Sekunden bis zum nächsten Hindernis

        self.speed = START_SPEED
        self.score = 0
        self.game_over = False
        self.last_time = time.time()

    def jump(self):
        # erster Sprung startet das Spiel
        if not self.started:
            self.started = True
            self.reset()
            return

        # nach Game Over -> Neustart
        if self.game_over:
            self.reset()
            return

        if self.on_ground:
            self.vel_y = -JUMP_SPEED
            self.on_ground = False

    def update(self):
        now = time.time()
        dt = now - self.last_time
        self.last_time = now

        # bei Rucklern nicht durch Hindernisse durchspringen
        dt = min(dt, 0.1)

        if not self.started or self.game_over:
            return

        self.update_player(dt)
        self.update_obstacles(dt)

        self.speed += SPEED_INCREASE * dt
        self.score += self.speed * dt / 10

        if self.check_collision():
            self.game_over = True
            self.highscore = max(self.highscore, int(self.score))

    def update_player(self, dt):
        self.vel_y += GRAVITY * dt
        self.player_y += self.vel_y * dt

        # auf dem Boden landen
        if self.player_y >= GROUND_Y - PLAYER_H:
            self.player_y = GROUND_Y - PLAYER_H
            self.vel_y = 0
            self.on_ground = True

    def update_obstacles(self, dt):
        for obs in self.obstacles:
            obs[0] -= self.speed * dt

        # Hindernisse die links raus sind löschen
        self.obstacles = [obs for obs in self.obstacles if obs[0] + obs[1] > 0]

        self.next_spawn -= dt
        if self.next_spawn <= 0:
            # deutlich kleiner als der Spieler
            width = random.randint(10, 18)
            height = random.randint(15, 28)
            self.obstacles.append([WIDTH, width, height])
            self.next_spawn = random.uniform(1.4, 2.8)

    def check_collision(self):
        m = HITBOX_MARGIN
        p_left = PLAYER_X + m
        p_right = PLAYER_X + PLAYER_W - m
        p_top = self.player_y + m
        p_bottom = self.player_y + PLAYER_H - m

        for x, w, h in self.obstacles:
            o_left = x
            o_right = x + w
            o_top = GROUND_Y - h

            # Rechtecke überlappen sich
            if p_left < o_right and p_right > o_left and p_bottom > o_top:
                return True

        return False

    def draw(self, font):
        img = np.zeros((HEIGHT, WIDTH, 3), dtype="uint8")  # y, x
        img[:, :] = BG_COLOR

        # Rahmen, damit man das Spielfeld vom Kamerabild unterscheiden kann
        img[:2, :] = GROUND_COLOR
        img[-2:, :] = GROUND_COLOR
        img[:, :2] = GROUND_COLOR
        img[:, -2:] = GROUND_COLOR

        # Boden
        img[GROUND_Y : GROUND_Y + 3, :] = GROUND_COLOR

        # Hindernisse
        for x, w, h in self.obstacles:
            x1 = max(int(x), 0)
            x2 = min(int(x + w), WIDTH)
            img[GROUND_Y - h : GROUND_Y, x1:x2] = OBSTACLE_COLOR

        # Spieler mit Auge
        y = int(self.player_y)
        img[y : y + PLAYER_H, PLAYER_X : PLAYER_X + PLAYER_W] = PLAYER_COLOR
        img[y + 8 : y + 14, PLAYER_X + 18 : PLAYER_X + 24] = BG_COLOR

        # Text geht mit PIL schöner (eigene Schrift)
        pil_img = Image.fromarray(img)
        draw = ImageDraw.Draw(pil_img)

        draw.text((15, 10), f"Score: {int(self.score)}", font=font, fill=TEXT_COLOR)
        draw.text((WIDTH - 15, 10), f"Best: {self.highscore}", font=font, fill=TEXT_COLOR, anchor="ra")

        center = (WIDTH // 2, 100)
        if not self.started:
            draw.text(center, "Pinch zum Starten", font=font, fill=PLAYER_COLOR, anchor="mm")
        elif self.game_over:
            draw.text(center, "GAME OVER", font=font, fill=OBSTACLE_COLOR, anchor="mm")
            draw.text((WIDTH // 2, 140), "Pinch = Neustart", font=font, fill=TEXT_COLOR, anchor="mm")

        return np.array(pil_img)
