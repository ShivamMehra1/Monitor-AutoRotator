# Auto Rotate – Monitor orientation from Arduino + MPU-6050

When you physically rotate your monitor, the Arduino + MPU-6050 detects the orientation and sends it over USB. A Windows app (or Python script) on your PC applies the matching display rotation.

## Hardware

- **Arduino Uno** (or **ESP8266 D1 Mini** – see wiring below)
- **MPU-6050** (triple-axis accelerometer/gyroscope module)

### Wiring (I2C)

**Arduino Uno:**

| MPU-6050 | Arduino Uno |
|----------|-------------|
| VCC      | 5 V or 3.3 V |
| GND      | GND         |
| SDA      | A4          |
| SCL      | A5          |

**ESP8266 D1 Mini:**

| MPU-6050 | D1 Mini     |
|----------|-------------|
| VCC      | 3.3 V       |
| GND      | GND         |
| SDA      | D2 (GPIO 4) |
| SCL      | D1 (GPIO 5) |

Mount the MPU-6050 on the **back of the monitor** so that when the monitor is in normal landscape view: sensor **X** = to the right, **Y** = up, **Z** = toward you.

## Arduino setup

1. Install [Arduino IDE](https://www.arduino.cc/en/software) or [Arduino CLI](https://arduino.github.io/arduino-cli/).
2. **Board**:  
   - **Arduino Uno**: **Tools → Board → Arduino AVR Boards → Arduino Uno** (no extra board URL).  
   - **D1 Mini**: Add ESP8266 board URL: `https://arduino.esp8266.com/stable/package_esp8266com_index.json`, then **Tools → Board → ESP8266 Boards → LOLIN(Wemos) D1 R2 & Mini**.
3. Install libraries (**Sketch → Include Library → Manage Libraries**):
   - **Adafruit MPU6050**
   - **Adafruit Unified Sensor** (dependency)
4. Open the folder containing `AutoRotate.ino` (this folder) in Arduino IDE: **File → Open** and select the `Auto Rotate` folder.
5. Select the correct **Port** (COM port when the board is plugged in).
6. Upload the sketch.

## Windows PC setup (choose one)

### Option A: GUI app (recommended) – multiple sensors, assign to monitors, runs in background

1. **Build the GUI exe** (one-time, needs Python): run `build_gui_exe.bat`. This creates `dist\AutoRotate.exe`.
2. **Install on any PC**: run `install_autorate.bat` to copy the exe to Program Files (or LocalAppData) and create a Desktop shortcut. The installer can open the CH340 driver page if needed.
3. **Run AutoRotate.exe**: add one or more sensors (COM ports), assign each sensor to a monitor (Monitor 0, 1, 2…), then click **Save & apply**.
4. **Background**: enable **Run at Windows startup** and **Start minimized to tray**. The app will run in the system tray; you don’t need to open it every time.
5. **Portable**: you can copy `dist\AutoRotate.exe` to another Windows PC and run it there (no Python needed). Install the CH340 driver on that PC if the board isn’t recognized.

### Option B: Console .exe (single sensor)

1. **Build the exe** (one-time, requires Python): double-click `build_exe.bat`. This creates `dist\AutoRotateListener.exe`.
2. **Full install (driver + app)**: run `install_all.bat` **as Administrator**. It builds the exe if needed, copies it to `C:\Program Files\Auto Rotate`, creates a Desktop shortcut, and runs the USB driver installer (CH340) so the D1 Mini is recognized.
3. Or use the **Inno Setup installer**: build the exe with `build_exe.bat`, then open `installer.iss` in [Inno Setup](https://jrsoftware.org/isinfo.php) and compile. Optionally place `CH341SER.EXE` (from [WCH](https://www.wch.cn/downloads/CH341SER_EXE.html)) in this folder to bundle the driver in the installer.
4. Run **Auto Rotate** from the shortcut or from `C:\Program Files\Auto Rotate\AutoRotateListener.exe`. It will auto-detect the COM port; you can edit `config.ini` in that folder to set a fixed COM port or display index.

### Option C: Run with Python

1. Install Python 3.8+ from [python.org](https://www.python.org/downloads/).
2. In a terminal in this folder:
   ```bash
   pip install -r requirements.txt
   ```
3. Connect the D1 Mini to the PC via USB. Note the COM port (e.g. **COM3** in Device Manager or Arduino IDE).

## Running

1. Open Serial Monitor in Arduino IDE (115200 baud) to confirm the D1 Mini prints `READY` and then `ORIENT:0`, `ORIENT:1`, etc. when you rotate. Close Serial Monitor before running the listener (only one program can use the port).
2. On the PC:
   - **Exe**: double-click **Auto Rotate** (or `AutoRotateListener.exe`). It auto-detects the COM port by default; or set `com_port=COM3` in `config.ini` next to the exe.
   - **Python**: run `python pc_listener.py COM3` (replace COM3 with your port).
3. Rotate the monitor; the display orientation should update after a short debounce.

### Selecting which display to rotate (multiple monitors)

Windows numbers displays by **display index**:

| Index | Meaning        |
|-------|----------------|
| **0** | Primary monitor |
| **1** | Second monitor  |
| **2** | Third monitor   |
| …     | etc.            |

Use the monitor that has the Arduino + MPU-6050 attached.

- **Exe**: edit `config.ini` (next to `AutoRotateListener.exe` or in `%APPDATA%\AutoRotate`). Set:
  ```ini
  display=1
  ```
  for the second monitor, `display=2` for the third, and so on.
- **Python**: pass `--display N`:
  ```bash
  python pc_listener.py COM3 --display 1
  ```
  So: `--display 0` = primary, `--display 1` = second, `--display 2` = third.

If you’re not sure which index is which, run the app with different values and rotate the monitor to see which one changes.

### Other options

- **Different baud rate:**  
  `python pc_listener.py COM3 --baud 115200` or set `baud=115200` in `config.ini`.

## Orientation mapping

| Physical rotation | Sent value | Windows result   |
|------------------|------------|------------------|
| Landscape (normal) | 0        | Landscape        |
| Rotate 90° CW     | 1        | Portrait         |
| Rotate 180°       | 2        | Landscape flipped|
| Rotate 270° CW    | 3        | Portrait flipped |

If the direction is wrong for your setup, you can remap in `pc_listener.py` (e.g. swap 1 and 3) or adjust sensor mounting / logic in the .ino.

## Troubleshooting

- **“ERR:MPU6050 not found”**  
  - **Wiring:** Arduino Uno: SDA → **A4**, SCL → **A5**, VCC → 5 V or 3.3 V, GND → GND. Check for loose wires.  
  - **Address:** The sketch tries both 0x68 and 0x69 automatically. If it still fails, your module may need pull-up resistors on SDA/SCL (some boards have them, some don’t).  
  - **Power:** Use 3.3 V if your module is 3.3 V only; 5 V is OK if the board has a regulator.
- **“Cannot open COMx” / “Access is denied”** – Close Arduino Serial Monitor and any other app using the port. Only one program can use the COM port at a time.
- **Display doesn’t change** – Run the script from an elevated (Run as administrator) command prompt if your system restricts display changes.
- **Wrong orientation** – Mount the sensor as described; if needed, tweak `getOrientationFromAccel()` or the ORIENT mapping in the .ino and in `pc_listener.py`.
