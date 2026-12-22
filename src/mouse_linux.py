import sys
import time

import evdev
from evdev import ecodes as e

MOUSE_CAPABILITIES = {
    e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL],
    e.EV_KEY: evdev.ecodes.keys.keys(),
}


class LinuxMouse:
    def __init__(self):
        self.ui = self._create_virtual_device()

    def _create_virtual_device(self):
        # Virtuelles Mausgerät erstellen
        try:
            ui = evdev.UInput(
                MOUSE_CAPABILITIES,
                name="Kamera_Maus",
                vendor=0x0000,
                product=0x0000,
                version=1,
            )
            print("Die virtuelle Maus konnte erstellt werden.")
            return ui
        except PermissionError:
            print("Error: keine Berechtigungen für 'uinput'.")
            print(
                "Stelle sicher, dass du in der 'input'-Gruppe bist. z.B. Arch Linux 'sudo usermod -aG input $USER'"
            )
            sys.exit(1)
        except Exception as e:
            print(f"Error when creating the virtual device: {e}")
            sys.exit(1)

    def __del__(self):
        self.ui.close()

    def _send_keystroke(self, key):
        self.ui.write(e.EV_KEY, key, 1)  # key down
        self.ui.syn()
        time.sleep(0.1)
        self.ui.write(e.EV_KEY, key, 0)  # key up
        self.ui.syn()
        time.sleep(0.1)

    def move_mouse(self, delta_x, delta_y):
        dx = int(delta_x)
        dy = int(delta_y)

        x = max(-100, min(dx, 100))
        y = max(-100, min(dy, 100))

        self.ui.write(e.EV_REL, e.REL_X, x)
        self.ui.write(e.EV_REL, e.REL_Y, y)
        self.ui.syn()

    def click_left(self):
        self._send_keystroke(e.BTN_LEFT)

    def click_right(self):
        self._send_keystroke(e.BTN_RIGHT)


if __name__ == "__main__":
    maus = LinuxMouse()
    time.sleep(5)
    # maus._send_keystroke(e.KEY_A)
    # maus.move_mouse(10, 10)
    maus.click_left()
