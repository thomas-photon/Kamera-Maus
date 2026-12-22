# Kleines Jump-and-Run Spiel mit einem Dino, gesteuert über Handgesten.
# Pinch (Daumen + Zeigefinger) = springen
# Daumen + Mittelfinger halten = ducken
# beide zusammen halten (Zeige- + Mittelfinger) = gleiten (ganz flach)
# Faust = Megasprung (z.B. über Riesenbäume)
#
# Alles wird direkt in ein numpy Array gezeichnet (nur Text kommt über PIL).
# Die Figuren sind kleine Pixel-Bilder aus Text (siehe unten).

import random
import time

import numpy as np
from PIL import Image, ImageDraw

# Spielfeld (Pixel)
WIDTH = 1260
HEIGHT = 360
GROUND_Y = HEIGHT - 30  # Boden weit unten -> viel Platz nach oben (Megasprung)

# Farben (RGB)
BG_COLOR = (18, 18, 18)
GROUND_COLOR = (150, 150, 150)
TEXT_COLOR = (230, 230, 230)
DINO_COLOR = (0, 200, 200)
GAME_OVER_COLOR = (250, 0, 150)

# Welcher Buchstabe in den Pixel-Bildern welche Farbe hat
# "." ist durchsichtig
COLORS = {
    "d": DINO_COLOR,  # Dino
    "g": (40, 160, 60),  # Blätter vom Baum
    "b": (130, 80, 40),  # Baumstamm
    "r": (220, 50, 30),  # Drache
    "y": (250, 200, 0),  # Feuer / Auge vom Drachen
}

# jeder Pixel im Bild wird so gross gezeichnet
SCALE = 2

# ---------------- Pixel-Bilder ----------------

# Dino schaut nach rechts, mit Zacken auf dem Rücken
DINO_RUN_1 = [
    "..........####.",
    ".........######",
    ".........#.####",
    ".........######",
    "..........####.",
    "...........##..",
    "..#.#.#....##..",
    ".#########.##..",
    "#############..",
    "#############..",
    ".############..",
    "..###########..",
    "...#########...",
    "....#######....",
    "....##...##....",
    "....##...##....",
    "....##...##....",
    "...###..###....",
]

# zweites Bild zum Laufen (ein Bein vorne)
DINO_RUN_2 = DINO_RUN_1[:14] + [
    "....##...##....",
    "....##....##...",
    "...###.....##..",
    "..........###..",
]

# geduckt: Kopf nach vorne, ganz flach
DINO_DUCK = [
    "...#.#.#..............",
    "..#########......####.",
    ".#################.###",
    "######################",
    ".#################....",
    "..###############.....",
    "...##...##............",
    "..###..###............",
]

# Gleiten: Dino liegt ganz flach in der Luft, Arme und Beine ausgestreckt
DINO_GLIDE = [
    "....#.#.#..........####.",
    ".##################.####",
    "########################",
    "...####.........####....",
    "..##............##......",
]

# Riesenbaum: so hoch, dass ein normaler Sprung nicht reicht -> Megasprung (Faust)
# Krone oben, darunter ein langer Stamm (Liste * Zahl = Zeile wiederholen)
TREE_GIANT = (
    [
        "....gggg....",
        "...gggggg...",
        "..gggggggg..",
        ".gggggggggg.",
        "..gggggggg..",
        ".gggggggggg.",
    ]
    + ["gggggggggggg", ".gggggggggg."] * 8
    + [
        "..gggggggg..",
        "....gggg....",
    ]
    + [".....bb....."] * 42
    + [
        "....bbbb....",
        "...bbbbbb...",
    ]
)

TREE_BIG = [
    "..gggg..",
    ".gggggg.",
    "gggggggg",
    "gggggggg",
    ".gggggg.",
    "gggggggg",
    "gggggggg",
    ".gggggg.",
    "...bb...",
    "...bb...",
    "...bb...",
    "..bbbb..",
]

TREE_SMALL = [
    "..ggg..",
    ".ggggg.",
    "ggggggg",
    ".ggggg.",
    "ggggggg",
    ".ggggg.",
    "...b...",
    "...b...",
    "..bbb..",
]

# Drache fliegt nach links, Kopf ist links
DRAGON_UP = [
    ".......rr........",
    ".......rrr.......",
    "........rrr......",
    ".rrr....rrrr.....",
    "rryrrrrrrrrrrr...",
    "rrrrrrrrrrrrrrr.r",
    "..rrrrrrrrrrrrr.r",
    "......rrrrrrrr.rr",
]

DRAGON_DOWN = [
    ".................",
    ".................",
    ".................",
    ".rrr.............",
    "rryrrrrrrrrrrr...",
    "rrrrrrrrrrrrrrr.r",
    "..rrrrrrrrrrrrr.r",
    ".......rrrr...rr.",
]

# ---------------- Einstellungen ----------------

# Spieler
DINO_X = 80  # wo der Dino horizontal steht
DINO_W = len(DINO_RUN_1[0]) * SCALE
DINO_H = len(DINO_RUN_1) * SCALE

# Physik (alles in Pixel pro Sekunde)
GRAVITY = 2500
JUMP_SPEED = 750

# am Anfang ist es einfacher: weniger Schwerkraft, der Dino fliegt länger
# danach wird es langsam normal (GRAVITY und JUMP_SPEED von oben)
EASY_GRAVITY = 1600
EASY_JUMP_SPEED = 650
EASY_TIME = 30  # nach so vielen Sekunden ist die Physik normal

# Megasprung (Faust): so hoch springt die Unterkante vom Dino (Pixel)
# zum Vergleich: normaler Sprung ca. 112-132 Pixel
MEGA_JUMP_HEIGHT = 170
# Faust wird oft erst ein paar Frames nach dem Pinch erkannt ->
# kurz nach einem normalen Sprung darf noch auf Megasprung erhöht werden
MEGA_UPGRADE_TIME = 0.3
START_SPEED = 220
SPEED_INCREASE = 4  # wie viel schneller pro Sekunde

# Drachen fliegen auf Kopfhöhe -> man muss sich ducken
DRAGON_CHANCE = 0.35  # Wahrscheinlichkeit, dass statt einem Baum ein Drache kommt
DRAGON_HEIGHT = 26  # Abstand vom Boden bis zur Unterkante vom Drachen

# Drachen-Tunnel: zwei Reihen Drachen übereinander, mehrere hintereinander.
# Dazwischen ist nur ein dünner Spalt -> da passt man nur gleitend durch.
# Unten: zu tief zum Drunterlaufen/Ducken. Oben: zu hoch/lang zum Drüberspringen.
TUNNEL_CHANCE = 0.15
TUNNEL_START_TIME = 10  # erst nach so vielen Sekunden kommen Tunnel
TUNNEL_LOW = 8  # Abstand Boden -> Unterkante untere Drachen
TUNNEL_GAP = 22  # Spalt zwischen unterer und oberer Reihe
TUNNEL_SPACING = 6  # Abstand zwischen den Drachen in einer Reihe
TUNNEL_SECONDS = 0.8  # so lange dauert es ungefähr, durch den Tunnel zu fliegen
# (so lang, dass man auch mit dem Megasprung nicht drüber kommt)

# Riesenbäume
GIANT_CHANCE = 0.15
GIANT_START_TIME = 5

# Gleiten: der Dino schwebt auf einer festen Höhe (Unterkante über dem Boden),
# genau mittig im Spalt vom Drachen-Tunnel
GLIDE_HEIGHT = TUNNEL_LOW + 16 + 6  # 16 = Höhe vom Drachen
GLIDE_STIFFNESS = 8  # wie schnell er zur Gleithöhe zieht

# nach Game Over so viele Sekunden warten, bis Pinch/Faust neu startet
RESTART_DELAY = 1.5

# kleine Toleranz, damit es sich nicht unfair anfühlt
HITBOX_MARGIN = 4


def draw_sprite(img, sprite, x, y):
    # Pixel-Bild an die Stelle x, y (obere linke Ecke) zeichnen
    for row in range(len(sprite)):
        for col in range(len(sprite[row])):
            char = sprite[row][col]
            if char == ".":
                continue

            px = int(x) + col * SCALE
            py = int(y) + row * SCALE

            # nichts ausserhalb vom Bild zeichnen
            # (py < 0 wäre sonst stillschweigend unten im Bild, wegen
            # negativen NumPy-Indizes)
            if px < 0 or px + SCALE > WIDTH or py < 0 or py + SCALE > HEIGHT:
                continue

            color = COLORS.get(char, DINO_COLOR)  # "#" ist der Dino
            img[py : py + SCALE, px : px + SCALE] = color


def sprite_size(sprite):
    return len(sprite[0]) * SCALE, len(sprite) * SCALE


class RunnerGame:
    def __init__(self):
        self.highscore = 0
        self.started = False
        self.reset()

    def reset(self):
        self.dino_y = GROUND_Y - DINO_H  # obere Kante vom Dino (stehend)
        self.vel_y = 0
        self.on_ground = True
        self.ducking = False
        self.duck_until = 0  # Zeitpunkt, bis zu dem per Taste geduckt wird
        self.gliding = False
        self.jump_time = 0  # wann zuletzt gesprungen wurde
        self.mega = False  # ist der aktuelle Sprung ein Megasprung?
        self.glide_until = 0  # wie duck_until, nur fürs Gleiten

        # jedes Hindernis ist ein dict mit "x", "y" und "type" ("baum" oder "drache")
        self.obstacles = []
        self.next_spawn = 1.0  # Sekunden bis zum nächsten Hindernis

        self.speed = START_SPEED
        self.play_time = 0  # Sekunden seit Spielstart
        self.score = 0
        self.game_over = False
        self.game_over_time = 0  # wann man gestorben ist
        self.last_time = time.time()

    def jump(self):
        # erster Sprung startet das Spiel
        if not self.started:
            self.started = True
            self.reset()
            return

        # nach Game Over -> Neustart (erst nach kurzer Pause, damit ein
        # Pinch/Faust, der noch vom Sterben kommt, nicht sofort neu startet)
        if self.game_over:
            if time.time() - self.game_over_time >= RESTART_DELAY:
                self.reset()
            return

        if self.on_ground:
            self.vel_y = -self.get_jump_speed()
            self.on_ground = False
            self.jump_time = time.time()
            self.mega = False

    def mega_jump(self):
        # Start / Neustart wie beim normalen Sprung
        if not self.started or self.game_over:
            self.jump()
            return

        # vom Boden aus, oder gerade erst normal abgesprungen (Upgrade)
        just_jumped = (
            not self.on_ground
            and not self.mega
            and self.vel_y < 0
            and time.time() - self.jump_time < MEGA_UPGRADE_TIME
        )
        if self.on_ground or just_jumped:
            # v = Wurzel(2 * g * h), damit die Höhe immer gleich ist
            self.vel_y = -((2 * self.get_gravity() * MEGA_JUMP_HEIGHT) ** 0.5)
            self.on_ground = False
            self.jump_time = time.time()
            self.mega = True

    def duck(self, active):
        # wird jedes Frame aufgerufen, True solange die Geste gehalten wird
        # zusätzlich bleibt man geduckt, solange duck_delay() noch läuft
        self.ducking = active or time.time() < self.duck_until

    def duck_delay(self, seconds=0.3):
        # Ducken für eine feste Zeit (z.B. per Taste, da OpenCV kein Loslassen kennt)
        self.duck_until = time.time() + seconds

    def glide(self, active):
        # True solange Zeige- und Mittelfinger beide gedrückt sind
        self.gliding = active or time.time() < self.glide_until

    def glide_delay(self, seconds=0.8):
        self.glide_until = time.time() + seconds

    def get_dino_sprite(self):
        if self.gliding:
            return DINO_GLIDE
        if self.ducking:
            return DINO_DUCK
        if not self.on_ground:
            return DINO_RUN_1
        # Beine abwechseln, damit es nach Laufen aussieht
        if int(time.time() * 8) % 2 == 0:
            return DINO_RUN_1
        return DINO_RUN_2

    def get_obstacle_sprite(self, obs):
        if obs["type"] == "drache":
            # Flügel schlagen
            if int(time.time() * 6) % 2 == 0:
                return DRAGON_UP
            return DRAGON_DOWN
        if obs["type"] == "baum_gross":
            return TREE_BIG
        if obs["type"] == "baum_riesig":
            return TREE_GIANT
        return TREE_SMALL

    def easy_factor(self):
        # 0 = ganz am Anfang (einfach), 1 = nach EASY_TIME Sekunden (normal)
        return min(self.play_time / EASY_TIME, 1)

    def get_gravity(self):
        return EASY_GRAVITY + (GRAVITY - EASY_GRAVITY) * self.easy_factor()

    def get_jump_speed(self):
        return EASY_JUMP_SPEED + (JUMP_SPEED - EASY_JUMP_SPEED) * self.easy_factor()

    def update(self):
        now = time.time()
        dt = now - self.last_time
        self.last_time = now

        # bei Rucklern nicht durch Hindernisse durchspringen
        dt = min(dt, 0.1)

        if not self.started or self.game_over:
            return

        self.play_time += dt
        self.update_dino(dt)
        self.update_obstacles(dt)

        self.speed += SPEED_INCREASE * dt
        self.score += self.speed * dt / 10

        if self.check_collision():
            self.game_over = True
            self.game_over_time = now
            self.highscore = max(self.highscore, int(self.score))

    def update_dino(self, dt):
        if self.gliding:
            # sanft zur Gleithöhe ziehen (von oben und von unten)
            target_y = GROUND_Y - GLIDE_HEIGHT - DINO_H
            self.vel_y = (target_y - self.dino_y) * GLIDE_STIFFNESS
            self.on_ground = False
        else:
            self.vel_y += self.get_gravity() * dt
        self.dino_y += self.vel_y * dt

        # auf dem Boden landen
        if self.dino_y >= GROUND_Y - DINO_H:
            self.dino_y = GROUND_Y - DINO_H
            self.vel_y = 0
            self.on_ground = True
            self.mega = False

    def update_obstacles(self, dt):
        for obs in self.obstacles:
            obs["x"] -= self.speed * dt

        # Hindernisse die links raus sind löschen
        self.obstacles = [obs for obs in self.obstacles if obs["x"] > -50]

        self.next_spawn -= dt
        if self.next_spawn <= 0:
            self.next_spawn = random.uniform(1.4, 2.8)

            r = random.random()
            if self.play_time > TUNNEL_START_TIME:
                if r < TUNNEL_CHANCE:
                    self.spawn_tunnel()
                    return
                # Tunnel-Wahrscheinlichkeit "verbrauchen",
                # damit die restlichen Hindernisse korrekt verteilt werden
                r -= TUNNEL_CHANCE

            if self.play_time > GIANT_START_TIME and r < GIANT_CHANCE:
                _, h = sprite_size(TREE_GIANT)
                self.obstacles.append(
                    {"x": WIDTH, "y": GROUND_Y - h, "type": "baum_riesig"}
                )
            # Drache hat eine eigene Wahrscheinlichkeit:
            # mit DRAGON_CHANCE kommt er "statt einem Baum"
            elif random.random() < DRAGON_CHANCE:
                _, h = sprite_size(DRAGON_UP)
                y = GROUND_Y - DRAGON_HEIGHT - h
                self.obstacles.append({"x": WIDTH, "y": y, "type": "drache"})
            else:
                tree_type = random.choice(["baum_gross", "baum_klein"])
                if tree_type == "baum_gross":
                    _, h = sprite_size(TREE_BIG)
                else:
                    _, h = sprite_size(TREE_SMALL)
                self.obstacles.append(
                    {"x": WIDTH, "y": GROUND_Y - h, "type": tree_type}
                )

    def spawn_tunnel(self):
        # zwei Reihen Drachen übereinander, mehrere hintereinander
        w, h = sprite_size(DRAGON_UP)
        step = w + TUNNEL_SPACING

        # je schneller das Spiel, desto länger der Tunnel,
        # damit man nicht einfach drüberspringen kann (mindestens 2)
        count = max(2, int(self.speed * TUNNEL_SECONDS / step) + 1)

        y_low = GROUND_Y - TUNNEL_LOW - h
        y_high = y_low - TUNNEL_GAP - h
        for i in range(count):
            x = WIDTH + i * step
            self.obstacles.append({"x": x, "y": y_low, "type": "drache"})
            self.obstacles.append({"x": x, "y": y_high, "type": "drache"})

        # nach dem Tunnel etwas mehr Platz lassen
        self.next_spawn += count * step / self.speed

    def check_collision(self):
        # Hitbox vom Dino
        dino_sprite = self.get_dino_sprite()
        dino_w, dino_h = sprite_size(dino_sprite)
        dino_left = DINO_X + HITBOX_MARGIN
        dino_right = DINO_X + dino_w - HITBOX_MARGIN
        dino_bottom = self.dino_y + DINO_H - HITBOX_MARGIN
        dino_top = (
            self.dino_y + DINO_H - dino_h + HITBOX_MARGIN
        )  # beim Ducken ist er kleiner

        for obs in self.obstacles:
            w, h = sprite_size(self.get_obstacle_sprite(obs))
            obs_left = obs["x"]
            obs_right = obs["x"] + w
            obs_top = obs["y"]
            obs_bottom = obs["y"] + h

            # Rechtecke überlappen sich
            if (
                dino_left < obs_right
                and dino_right > obs_left
                and dino_bottom > obs_top
                and dino_top < obs_bottom
            ):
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

        # Bäume und Drachen
        for obs in self.obstacles:
            draw_sprite(img, self.get_obstacle_sprite(obs), obs["x"], obs["y"])

        # Dino (beim Ducken unten bündig, weil er kleiner ist)
        dino_sprite = self.get_dino_sprite()
        dino_w, dino_h = sprite_size(dino_sprite)
        draw_sprite(img, dino_sprite, DINO_X, self.dino_y + DINO_H - dino_h)

        # Text geht mit PIL schöner (eigene Schrift)
        pil_img = Image.fromarray(img)
        draw = ImageDraw.Draw(pil_img)

        draw.text((15, 10), f"Score: {int(self.score)}", font=font, fill=TEXT_COLOR)
        draw.text(
            (WIDTH - 15, 10),
            f"Best: {self.highscore}",
            font=font,
            fill=TEXT_COLOR,
            anchor="ra",
        )

        center = (WIDTH // 2, 100)
        if not self.started:
            center = (WIDTH // 2, 45)
            draw.text(
                center, "Pinch zum Starten", font=font, fill=DINO_COLOR, anchor="mm"
            )
            draw.text(
                (WIDTH // 2, 85),
                "Daumen+Mittelfinger = Ducken",
                font=font,
                fill=TEXT_COLOR,
                anchor="mm",
            )
            draw.text(
                (WIDTH // 2, 120),
                "Zeige+Mittelfinger halten = Gleiten",
                font=font,
                fill=TEXT_COLOR,
                anchor="mm",
            )
            draw.text(
                (WIDTH // 2, 155),
                "Faust = Megasprung",
                font=font,
                fill=TEXT_COLOR,
                anchor="mm",
            )
        elif self.game_over:
            draw.text(center, "GAME OVER", font=font, fill=GAME_OVER_COLOR, anchor="mm")
            # Hinweis erst zeigen, wenn Neustart wirklich möglich ist
            if time.time() - self.game_over_time >= RESTART_DELAY:
                draw.text(
                    (WIDTH // 2, 140),
                    "Pinch = Neustart",
                    font=font,
                    fill=TEXT_COLOR,
                    anchor="mm",
                )

        return np.array(pil_img)
