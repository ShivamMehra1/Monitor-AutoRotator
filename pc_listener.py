"""
Auto Rotate - Windows display orientation listener.
Connect ESP8266 D1 Mini (with MPU-6050) via USB. When you physically rotate the monitor,
this script receives orientation over serial and sets Windows display rotation.

Usage:
  python pc_listener.py [COM_PORT] [--display N]
  Auto-installed exe reads config from config.ini (same folder or %APPDATA%\\AutoRotate).

Requires: pyserial, pywin32 (pip install pyserial pywin32)
"""

import sys
import re
import os
import argparse

try:
    import serial
except ImportError:
    print("Install pyserial: pip install pyserial")
    sys.exit(1)

try:
    import win32api
    import win32con
except ImportError:
    print("Install pywin32: pip install pywin32")
    sys.exit(1)

try:
    from display_api import get_working_displays as _get_working_displays, get_all_display_names, set_display_orientation
except ImportError:
    # Fallback if run without display_api (e.g. from another folder)
    _working_displays = None
    def _get_working_displays():
        global _working_displays
        if _working_displays is not None:
            return _working_displays
        out = []
        for i in range(16):
            try:
                dev = win32api.EnumDisplayDevices(None, i)
            except Exception:
                break
            if not dev:
                break
            name = dev.DeviceName
            for choice in (win32con.ENUM_CURRENT_SETTINGS, win32con.ENUM_REGISTRY_SETTINGS, 0, 1, 2):
                try:
                    dm = win32api.EnumDisplaySettings(name, choice)
                    out.append((name, dm))
                    break
                except Exception:
                    continue
        _working_displays = out
        return out
    def get_all_display_names():
        out = []
        for i in range(16):
            try:
                dev = win32api.EnumDisplayDevices(None, i)
            except Exception:
                break
            if not dev:
                break
            if not (getattr(dev, "StateFlags", 0) & 1):  # ATTACHED_TO_DESKTOP
                continue
            out.append((dev.DeviceName, getattr(dev, "DeviceString", "")))
        return out
    def set_display_orientation(display_index: int, orientation: int):
        displays = _get_working_displays()
        if display_index >= len(displays) or orientation not in (0, 1, 2, 3):
            return False
        name, dm = displays[display_index]
        try:
            try:
                dm = win32api.EnumDisplaySettings(name, win32con.ENUM_CURRENT_SETTINGS)
            except Exception:
                dm = win32api.EnumDisplaySettings(name, 0)
            if hasattr(dm, "dmFields"):
                dm.dmFields = win32con.DM_DISPLAYORIENTATION | win32con.DM_PELSWIDTH | win32con.DM_PELSHEIGHT
            elif hasattr(dm, "Fields"):
                dm.Fields = win32con.DM_DISPLAYORIENTATION | win32con.DM_PELSWIDTH | win32con.DM_PELSHEIGHT
            if (dm.DisplayOrientation + orientation) % 2 == 1:
                dm.PelsWidth, dm.PelsHeight = dm.PelsHeight, dm.PelsWidth
            dm.DisplayOrientation = (0, 1, 2, 3)[orientation]
            win32api.ChangeDisplaySettingsEx(name, dm, win32con.CDS_UPDATEREGISTRY)
            return True
        except Exception as e:
            print(f"ChangeDisplaySettings failed: {e}")
            return False


def find_arduino_port():
    """Auto-detect Arduino / D1 Mini / ESP COM port (USB serial)."""
    try:
        import serial.tools.list_ports
        keywords = ("arduino", "usb", "serial", "ch340", "ch341", "cp210", "ftdi", "usb serial", "uart")
        for p in serial.tools.list_ports.comports():
            desc = (p.description or "").lower()
            hwid = (p.hwid or "").lower()
            if any(kw in desc or kw in hwid for kw in keywords):
                return p.device
        # Fallback: if only one COM port, use it
        all_ports = list(serial.tools.list_ports.comports())
        if len(all_ports) == 1:
            return all_ports[0].device
    except Exception:
        pass
    return None


def get_config_path():
    """Config path: same dir as exe, or %APPDATA%\\AutoRotate."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, "config.ini")
    if os.path.isfile(path):
        return path
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        path = os.path.join(appdata, "AutoRotate", "config.ini")
        if os.path.isfile(path):
            return path
    return os.path.join(base, "config.ini")


def load_defaults_from_config():
    """Load port, display, baud from config.ini if present."""
    path = get_config_path()
    if not os.path.isfile(path):
        return {}
    try:
        config = {}
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            section = None
            for line in f:
                line = line.strip()
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1].strip().lower()
                    continue
                if "=" in line and (section == "default" or section is None):
                    k, v = line.split("=", 1)
                    k, v = k.strip().lower(), v.strip()
                    if k == "com_port" and v:
                        config["port"] = v
                    elif k == "display":
                        try:
                            config["display"] = int(v)
                        except ValueError:
                            pass
                    elif k == "baud":
                        try:
                            config["baud"] = int(v)
                        except ValueError:
                            pass
        return config
    except Exception:
        return {}


def main():
    parser = argparse.ArgumentParser(description="Auto Rotate PC listener")
    parser.add_argument("port", nargs="?", default=None, help="COM port (e.g. COM3, or auto-detect)")
    parser.add_argument("--display", "-d", type=int, default=None, help="Display index (0=first, 1=second, ...)")
    parser.add_argument("--baud", "-b", type=int, default=None, help="Serial baud rate")
    parser.add_argument("--list-displays", action="store_true", help="List detected displays and exit")
    args = parser.parse_args()

    displays = _get_working_displays()
    if args.list_displays:
        print(f"Displays that support rotation: {len(displays)}")
        for i, (name, _) in enumerate(displays):
            print(f"  {i}: {name}")
        sys.exit(0)

    defaults = load_defaults_from_config()
    port = args.port or defaults.get("port") or find_arduino_port()
    display = args.display if args.display is not None else defaults.get("display", 0)
    baud = args.baud if args.baud is not None else defaults.get("baud", 115200)
    if not port:
        print("No COM port specified and none auto-detected.")
        print("Usage: python pc_listener.py COM3   (or set com_port=COM3 in config.ini)")
        sys.exit(1)

    if display >= len(displays):
        print(f"Warning: --display {display} not available (only {len(displays)} display(s) support rotation). Use 0 to {max(0, len(displays) - 1)}.")
        if len(displays) == 1 and display > 0:
            print("  Tip: On some PCs only the primary display can be rotated. Try making that monitor primary in")
            print("  Settings > System > Display, or run this script as Administrator.")

    print(f"Opening {port} at {baud} baud. Display index: {display} ({len(displays)} display(s) available)")
    print("Rotate your monitor to change orientation. Ctrl+C to quit.")

    try:
        ser = serial.Serial(port, baud, timeout=0.5)
    except serial.SerialException as e:
        err = str(e).lower()
        print(f"Cannot open {port}: {e}")
        if "access is denied" in err or "permission" in err:
            print("\n  Usually this means another program is using the port.")
            print("  -> Close Arduino IDE Serial Monitor (if open).")
            print("  -> Close any other app using this COM port.")
            print("  -> If you just unplugged the board, try plugging it back in and run again.")
        sys.exit(1)

    pattern = re.compile(rb"ORIENT:(\d)")

    try:
        buffer = b""
        while True:
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                buffer += chunk
            if b"\n" in buffer or b"\r" in buffer:
                line = buffer.split(b"\n")[0].split(b"\r")[0].strip()
                buffer = buffer[buffer.find(b"\n") + 1:] if b"\n" in buffer else buffer[buffer.find(b"\r") + 1:]
                if not line:
                    continue
                m = pattern.match(line)
                if m:
                    orient = int(m.group(1))
                    if set_display_orientation(display, orient):
                        names = ("Landscape", "Portrait 90°", "Landscape 180°", "Portrait 270°")
                        print(f"Orientation set to: {names[orient]}")
    except KeyboardInterrupt:
        print("\nExiting.")
    finally:
        ser.close()


if __name__ == "__main__":
    main()
