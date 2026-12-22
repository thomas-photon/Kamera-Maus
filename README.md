# Bildverarbeitung 2
## Kamera-Maus

Ziel dieses Projekts ist es, die Maus des PCs mittels Gestensteuerung über eine Kamera zu steuern. Hardware: eine normale Webcam. Als Anwendung gibt es zusätzlich ein eigenes Dino-Spiel, das mit denselben Gesten gespielt wird.

---

![Kamera-Maus](img/demo_bild.png)

[Kamera-Maus-Demo (Video)](img/kamera_maus.mp4)

---

## Dependencies / Installation
```sh
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Ctypes und Evdev sind plattformabhängig und auf der anderen Plattform nicht notwendig.
### Windows
- ctypes

### Linux
- evdev

---

## Bedienung

Startskript (legt die virtuelle Umgebung bei Bedarf an, installiert die Abhängigkeiten und startet das Programm):
```sh
./start.sh        # Linux
start.bat         # Windows (auch per Doppelklick)
```

Manuell: Virtuelle Umgebung betreten und Programm starten:
```sh
source .venv/bin/activate
python src/main.py
```

---

## Gesten

| Geste | Wirkung |
|---|---|
| Faust | Mauszeiger bewegen: Der Zeiger folgt der Hand. Bei offener Hand bleibt er stehen. |
| Zeigefinger zu Daumen | Linksklick |
| Mittelfinger zu Daumen | Rechtsklick |

Im Dino-Spiel gilt: Daumen + Zeigefinger = Springen (nur im Moment des Schliessens), Daumen + Mittelfinger = Ducken (solange die Finger zusammen bleiben).

---

## Funktionsweise

Pro Frame laufen fünf Schritte:

1. **Kamera:** OpenCV liest das Bild ein (1920×1080, 30 FPS, MJPG).
2. **Vorverarbeitung:** Spiegeln, BGR → RGB.
3. **Handerkennung:** MediaPipe Hand Landmarker liefert 21 Handpunkte.
4. **Gestenlogik:** Fingerabstände berechnen, Klicks erkennen.
5. **Ausgabe:** GUI, Kamerabild und Spiel in ein Fenster zeichnen.

### Weniger als 30 FPS?

Das Programm läuft bei guter Beleuchtung flüssig mit 30 FPS. Wird es weniger, kann eine zu hohe Belichtungszeit der Kamera die Ursache sein – resp. ein zu dunkler Raum: Bei wenig Licht verlängert die Kamera die Belichtungszeit automatisch, was die Bildrate deckelt. Abhilfe: mehr Licht im Raum.

### Klick-Erkennung
Die Abstände werden relativ zur Handgrösse normiert, damit die Geste nah an der Kamera und weit weg gleich funktioniert. Referenz ist `H = ‖P9 − P0‖` (Handgelenk bis Mittelfinger-Ansatz).

- Linksklick: `‖P8 − P4‖ / H`
- Rechtsklick: `‖P12 − P4‖ / H`

Eine Hysterese verhindert Flackern und Mehrfachklicks: Drücken, wenn der Abstand unter 0.35 fällt, Loslassen erst über 0.55.

### Maussteuerung: relativ statt absolut
Absolute Positionen sind schwierig, weil Windows, X11 und Wayland unterschiedliche Backends nutzen. Dazu kommen Setups mit 21:9, zwei Monitoren (dupliziert oder erweitert) und verschiedenen Auflösungen. Deshalb arbeitet das Programm relativ: Das Monitor-Setup spielt keine Rolle.

Die virtuelle Maus wird vom Betriebssystem als Hardware erkannt, damit gelten die OS-Mausoptionen (z. B. Zeigergeschwindigkeit, Beschleunigung). In der Mitte gibt es eine Deadzone, in der sich der Zeiger nicht bewegt.

---

## Dateistruktur

| Datei | Aufgabe |
|---|---|
| `main.py` | Init, GUI zeichnen, alles managen |
| `computer_vision.py` | Bild lesen, Bild verarbeiten, Hand erkennen (MediaPipe) |
| `gesture_control.py` | Hand verarbeiten, Gesten erkennen, Mausbewegung berechnen |
| `game.py` | Dino-Spiel |
| `mouse_linux.py` | Maus über evdev |
| `mouse_windows.py` | Maus über ctypes |

---

## Bedienung (Tastatur)

| Taste | Wirkung |
|---|---|
| `h` / `l` | ON-Schwelle − / + 0.1 |
| `k` / `j` | OFF-Schwelle − / + 0.1 |
| `r` | Schwellen zurück auf 0.35 / 0.55 |
| Leertaste / `s` | Springen / Ducken (Test ohne Hand) |
| `q` | Programm beenden |

---

## Stand

- Funktioniert: Faust-Steuerung, Links- und Rechtsklick, Windows- und Linux-Support, Dino-Spiel mit Springen und Ducken.
- Offen: Absolut-Modus. Er wird als nicht praktikabel betrachtet (siehe oben).

---

## Verwendete Bibliotheken
Python, OpenCV, MediaPipe, NumPy, Pillow, ctypes / evdev

---
## Projektteilnehmer
- Giulia Benz
- Thomas Zwicker
