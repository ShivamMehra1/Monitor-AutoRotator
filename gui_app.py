"""
Auto Rotate - GUI app: multiple sensors, assign sensor to monitor, system tray, run at startup.
Production-ready: single exe, works on any Windows PC, runs in background.
"""
import sys
import os
import json
import threading
import re
import time

# Ensure we can import from same folder when frozen
if getattr(sys, "frozen", False):
    app_dir = os.path.dirname(sys.executable)
else:
    app_dir = os.path.dirname(os.path.abspath(__file__))
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    print("Install pyserial: pip install pyserial")
    sys.exit(1)

try:
    import win32api
    import win32con
except ImportError:
    print("Install pywin32: pip install pywin32")
    sys.exit(1)

from display_api import get_working_displays, get_all_display_names, set_display_orientation

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
except ImportError:
    print("tkinter not available")
    sys.exit(1)

try:
    import pystray
    from PIL import Image
except ImportError:
    pystray = None

# Config path
def _config_dir():
    d = os.environ.get("APPDATA", os.path.expanduser("~"))
    return os.path.join(d, "AutoRotate")

def _config_path():
    return os.path.join(_config_dir(), "gui_config.json")

DEFAULT_CONFIG = {
    "sensors": [],
    "run_at_startup": False,
    "start_minimized": False,
}

def load_config():
    path = _config_path()
    if not os.path.isfile(path):
        return DEFAULT_CONFIG.copy()
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return DEFAULT_CONFIG.copy()

def save_config(config):
    d = _config_dir()
    os.makedirs(d, exist_ok=True)
    path = _config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


# Startup registry
def set_run_at_startup(enable: bool):
    if not getattr(sys, "frozen", False):
        return  # Only set when running as exe
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    app_name = "AutoRotate"
    exe_path = sys.executable
    try:
        key = win32api.RegOpenKeyEx(
            win32api.HKEY_CURRENT_USER, key_path, 0,
            win32con.KEY_SET_VALUE | win32con.KEY_QUERY_VALUE
        )
        try:
            if enable:
                win32api.RegSetValueEx(key, app_name, 0, win32api.REG_SZ, exe_path)
            else:
                try:
                    win32api.RegDeleteValue(key, app_name)
                except Exception:
                    pass
        finally:
            win32api.RegCloseKey(key)
    except Exception:
        pass


def get_run_at_startup() -> bool:
    try:
        key = win32api.RegOpenKeyEx(
            win32api.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, win32con.KEY_READ
        )
        try:
            win32api.RegQueryValueEx(key, "AutoRotate")
            return True
        except Exception:
            return False
        finally:
            win32api.RegCloseKey(key)
    except Exception:
        return False


# Serial listener thread (one per sensor)
def sensor_loop(port: str, display_index: int, stop_event: threading.Event, log_cb):
    pattern = re.compile(rb"ORIENT:(\d)")
    baud = 115200
    while not stop_event.is_set():
        try:
            ser = serial.Serial(port, baud, timeout=0.5)
        except Exception as e:
            if log_cb:
                log_cb(f"{port}: {e}")
            time.sleep(5)
            continue
        buffer = b""
        try:
            while not stop_event.is_set():
                try:
                    n = ser.in_waiting or 1
                    chunk = ser.read(n)
                except Exception:
                    break
                if chunk:
                    buffer += chunk
                if b"\n" in buffer or b"\r" in buffer:
                    line = buffer.split(b"\n")[0].split(b"\r")[0].strip()
                    buffer = buffer[buffer.find(b"\n") + 1:] if b"\n" in buffer else buffer[buffer.find(b"\r") + 1:]
                    m = pattern.match(line)
                    if m:
                        orient = int(m.group(1))
                        if set_display_orientation(display_index, orient):
                            if log_cb:
                                log_cb(f"{port} → display {display_index}: orientation {orient}")
        except Exception as e:
            if log_cb:
                log_cb(f"{port}: {e}")
        finally:
            try:
                ser.close()
            except Exception:
                pass
        time.sleep(2)


def list_com_ports():
    """Return list of (device, description) for all COM ports."""
    out = []
    for p in serial.tools.list_ports.comports():
        out.append((p.device, p.description or p.device))
    return sorted(out, key=lambda x: x[0])


class AutoRotateGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Auto Rotate - Sensor to Monitor")
        self.root.minsize(400, 320)
        self.root.geometry("520x380")

        self.config = load_config()
        self.threads = []
        self.stop_events = []
        self.tray_icon = None
        self._tray_thread = None

        # UI
        self._build_ui()
        self._apply_config_to_ui()
        self._start_listeners()

        if pystray:
            self.root.protocol("WM_DELETE_WINDOW", self._hide_to_tray)
        else:
            self.root.protocol("WM_DELETE_WINDOW", self._quit)

        if self.config.get("start_minimized") and pystray:
            self.root.after(100, self._hide_to_tray)
        else:
            self.root.after(100, self.root.lift)

    def _build_ui(self):
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main, text="Sensors (COM port) → Monitor", font=("Segoe UI", 10, "bold")).pack(anchor=tk.W)

        # Listbox + scroll
        list_frame = ttk.Frame(main)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
        self.listbox = tk.Listbox(list_frame, height=8, font=("Consolas", 9), selectmode=tk.SINGLE)
        scroll = ttk.Scrollbar(list_frame)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=scroll.set)
        scroll.config(command=self.listbox.yview)

        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(btn_frame, text="Add sensor", command=self._add_sensor).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_frame, text="Remove selected", command=self._remove_sensor).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_frame, text="Refresh COM ports", command=self._refresh_list_display).pack(side=tk.LEFT)

        # Options
        opt_frame = ttk.LabelFrame(main, text="Options", padding=6)
        opt_frame.pack(fill=tk.X, pady=(0, 8))
        self.var_startup = tk.BooleanVar(value=self.config.get("run_at_startup", False))
        self.var_minimized = tk.BooleanVar(value=self.config.get("start_minimized", False))
        ttk.Checkbutton(opt_frame, text="Run at Windows startup (background)", variable=self.var_startup, command=self._on_startup_toggle).pack(anchor=tk.W)
        ttk.Checkbutton(opt_frame, text="Start minimized to tray", variable=self.var_minimized).pack(anchor=tk.W)

        # Status
        self.status = ttk.Label(main, text="Ready. Add sensors and assign to any monitor (primary or external).", foreground="gray")
        self.status.pack(anchor=tk.W)
        ttk.Label(main, text="NVIDIA laptop: if external monitors don't rotate, right-click Auto Rotate → Run as administrator.", font=("Segoe UI", 8), foreground="gray").pack(anchor=tk.W)

        # Bottom buttons
        bottom = ttk.Frame(main)
        bottom.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(bottom, text="Save & apply", command=self._save).pack(side=tk.LEFT, padx=(0, 6))
        if pystray:
            ttk.Button(bottom, text="Minimize to tray", command=self._hide_to_tray).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bottom, text="Exit", command=self._quit).pack(side=tk.LEFT)

    def _apply_config_to_ui(self):
        self.listbox.delete(0, tk.END)
        for s in self.config.get("sensors", []):
            port = s.get("port", "?")
            disp = s.get("display", 0)
            self.listbox.insert(tk.END, f"  {port}  →  Monitor {disp}")

    def _refresh_list_display(self):
        self._apply_config_to_ui()
        self.status.config(text="List refreshed.")

    def _add_sensor(self):
        ports = list_com_ports()
        displays = get_all_display_names()  # All monitors (primary + external)
        if not ports:
            messagebox.showwarning("No COM ports", "No COM ports found. Plug in an Arduino/sensor and click Refresh.")
            return
        if not displays:
            messagebox.showwarning("No displays", "No display devices were found.")
            return

        win = tk.Toplevel(self.root)
        win.title("Add sensor")
        win.transient(self.root)
        win.grab_set()
        f = ttk.Frame(win, padding=12)
        f.pack(fill=tk.BOTH, expand=True)

        ttk.Label(f, text="COM port:").grid(row=0, column=0, sticky=tk.W, pady=4)
        port_var = tk.StringVar(value=ports[0][0] if ports else "")
        port_combo = ttk.Combobox(f, textvariable=port_var, width=20, state="readonly")
        port_combo["values"] = [p[0] for p in ports]
        port_combo.grid(row=0, column=1, sticky=tk.W, pady=4, padx=(8, 0))

        ttk.Label(f, text="Assign to monitor:").grid(row=1, column=0, sticky=tk.W, pady=4)
        display_var = tk.StringVar()
        display_combo = ttk.Combobox(f, textvariable=display_var, width=28, state="readonly")
        disp_vals = [f"Monitor {i}: {name}" for i, (name, desc) in enumerate(displays)]
        display_combo["values"] = disp_vals
        if disp_vals:
            display_combo.current(0)
        display_combo.grid(row=1, column=1, sticky=tk.W, pady=4, padx=(8, 0))

        def add():
            port = port_var.get().strip()
            cur = display_combo.current()
            idx = cur if cur >= 0 else 0
            if not port:
                return
            existing = [s["port"] for s in self.config.get("sensors", [])]
            if port in existing:
                messagebox.showwarning("Duplicate", f"{port} is already added.")
                return
            self.config.setdefault("sensors", []).append({"port": port, "display": idx})
            self._apply_config_to_ui()
            self._restart_listeners()
            save_config(self.config)
            win.destroy()
            self.status.config(text=f"Added {port} → Monitor {idx}")

        ttk.Button(f, text="Add", command=add).grid(row=2, column=1, sticky=tk.W, pady=12)

    def _remove_sensor(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Select", "Select a row to remove.")
            return
        idx = int(sel[0])
        sensors = self.config.get("sensors", [])
        if 0 <= idx < len(sensors):
            sensors.pop(idx)
            self.config["sensors"] = sensors
            self._apply_config_to_ui()
            self._restart_listeners()
            save_config(self.config)
            self.status.config(text="Sensor removed.")

    def _on_startup_toggle(self):
        set_run_at_startup(self.var_startup.get())
        self.config["run_at_startup"] = self.var_startup.get()
        save_config(self.config)

    def _save(self):
        self.config["start_minimized"] = self.var_minimized.get()
        save_config(self.config)
        self._restart_listeners()
        self.status.config(text="Saved and applied.")

    def _start_listeners(self):
        self._stop_listeners()
        sensors = self.config.get("sensors", [])
        displays_count = len(get_all_display_names())
        for s in sensors:
            port = s.get("port")
            display_index = min(s.get("display", 0), max(0, displays_count - 1))
            if not port:
                continue
            stop = threading.Event()
            self.stop_events.append(stop)
            t = threading.Thread(
                target=sensor_loop,
                args=(port, display_index, stop, None),
                daemon=True
            )
            t.start()
            self.threads.append(t)

    def _stop_listeners(self):
        for e in self.stop_events:
            e.set()
        self.stop_events.clear()
        self.threads.clear()
        time.sleep(0.5)

    def _restart_listeners(self):
        self._start_listeners()

    def _hide_to_tray(self):
        if not pystray:
            self._quit()
            return
        self.root.withdraw()
        if self.tray_icon is None:
            self._tray_thread = threading.Thread(target=self._run_tray, daemon=True)
            self._tray_thread.start()

    def _run_tray(self):
        if not pystray:
            return
        img = Image.new("RGB", (64, 64), color=(70, 130, 180))
        for y in range(64):
            for x in range(64):
                if (x - 32) ** 2 + (y - 32) ** 2 < 400:
                    img.putpixel((x, y), (100, 180, 255))
        menu = pystray.Menu(
            pystray.MenuItem("Show", self._show_window, default=True),
            pystray.MenuItem("Exit", self._quit)
        )
        self.tray_icon = pystray.Icon("AutoRotate", img, "Auto Rotate", menu)
        self.tray_icon.run()

    def _show_window(self, icon=None, item=None):
        self.root.after(0, self._do_show)

    def _do_show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _quit(self, icon=None, item=None):
        def do_quit():
            self._stop_listeners()
            if self.tray_icon and getattr(self.tray_icon, "stop", None):
                try:
                    self.tray_icon.stop()
                except Exception:
                    pass
            try:
                self.root.quit()
                self.root.destroy()
            except Exception:
                pass
            os._exit(0)
        self.root.after(0, do_quit)

    def run(self):
        if self.config.get("start_minimized") and pystray:
            self.root.withdraw()
            self._tray_thread = threading.Thread(target=self._run_tray, daemon=True)
            self._tray_thread.start()
        self.root.mainloop()


def main():
    app = AutoRotateGUI()
    app.run()


if __name__ == "__main__":
    main()
