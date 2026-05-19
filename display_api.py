"""
Display rotation API - shared by pc_listener and GUI app.
Supports primary and external monitors (tries multiple modes and ctypes fallback).
"""
import struct
import ctypes

import win32api
import win32con

DMDO_DEFAULT = 0
DMDO_90 = 1
DMDO_180 = 2
DMDO_270 = 3
ORIENT_MAP = (DMDO_DEFAULT, DMDO_90, DMDO_180, DMDO_270)

# Display device state
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x1

# For ctypes fallback
DM_DISPLAYORIENTATION = 0x00000080
DM_PELSWIDTH = 0x00008000
DM_PELSHEIGHT = 0x00010000
EDS_RAWMODE = 0x00000001
CDS_UPDATEREGISTRY = 0x01
CDS_NORESET = 0x10000000  # Write to registry only; apply with ChangeDisplaySettings(NULL, 0)

# DEVMODEW layout: dmDeviceName(64), dmSpecVersion(2), dmDriverVersion(2), dmSize(2), dmDriverExtra(2), dmFields(4), union(8)...
OFF_DM_SIZE = 68          # WORD
OFF_DM_DRIVER_EXTRA = 70  # WORD
OFF_DM_FIELDS = 72
OFF_DM_DISPLAY_ORIENTATION = 76  # union first DWORD
OFF_DM_PELS_WIDTH = 104
OFF_DM_PELS_HEIGHT = 108
DEVMODE_PUBLIC_SIZE = 220

_working_displays = None
_all_display_names = None


def get_all_display_names():
    """List of (device_name, description) for displays that are attached to the desktop (connected)."""
    global _all_display_names
    if _all_display_names is not None:
        return _all_display_names
    out = []
    for i in range(16):
        try:
            dev = win32api.EnumDisplayDevices(None, i)
        except Exception:
            break
        if not dev:
            break
        # Only include displays attached to the desktop (actually connected)
        state = getattr(dev, "StateFlags", 0)
        if not (state & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP):
            continue
        name = dev.DeviceName
        desc = getattr(dev, "DeviceString", None) or name
        out.append((name, desc))
    _all_display_names = out
    return out


def get_working_displays():
    """List of (device_name, dm) for displays we could get settings from (for dropdown)."""
    global _working_displays
    if _working_displays is not None:
        return _working_displays
    out = []
    for adapter_i in range(16):
        try:
            dev = win32api.EnumDisplayDevices(None, adapter_i)
        except Exception:
            break
        if not dev:
            break
        if not (getattr(dev, "StateFlags", 0) & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP):
            continue
        name = dev.DeviceName
        dm = None
        # Try many mode indices; secondary monitors often need a specific index
        for choice in (win32con.ENUM_CURRENT_SETTINGS, win32con.ENUM_REGISTRY_SETTINGS,):
            try:
                dm = win32api.EnumDisplaySettings(name, choice)
                break
            except Exception:
                continue
        if dm is None:
            for mode_i in range(80):
                try:
                    dm = win32api.EnumDisplaySettings(name, mode_i)
                    break
                except Exception:
                    continue
        if dm is not None:
            out.append((name, dm))
    _working_displays = out
    return out


def _set_orientation_win32(name: str, orientation: int) -> bool:
    """Set orientation using pywin32. Returns True on success."""
    dm = None
    for choice in (win32con.ENUM_CURRENT_SETTINGS, win32con.ENUM_REGISTRY_SETTINGS):
        try:
            dm = win32api.EnumDisplaySettings(name, choice)
            break
        except Exception:
            continue
    if dm is None:
        for mode_i in range(80):
            try:
                dm = win32api.EnumDisplaySettings(name, mode_i)
                break
            except Exception:
                continue
    if dm is None:
        return False
    if hasattr(dm, "dmFields"):
        dm.dmFields = win32con.DM_DISPLAYORIENTATION | win32con.DM_PELSWIDTH | win32con.DM_PELSHEIGHT
    elif hasattr(dm, "Fields"):
        dm.Fields = win32con.DM_DISPLAYORIENTATION | win32con.DM_PELSWIDTH | win32con.DM_PELSHEIGHT
    if (dm.DisplayOrientation + orientation) % 2 == 1:
        dm.PelsWidth, dm.PelsHeight = dm.PelsHeight, dm.PelsWidth
    dm.DisplayOrientation = ORIENT_MAP[orientation]
    try:
        # Two-step apply: required for external/secondary monitors on laptops (Microsoft KB308216).
        # 1) Write to registry without applying
        win32api.ChangeDisplaySettingsEx(name, dm, win32con.CDS_UPDATEREGISTRY | CDS_NORESET)
        # 2) Apply all display changes from registry (makes external monitor rotation take effect)
        try:
            win32api.ChangeDisplaySettingsEx(None, None, 0)
        except Exception:
            win32api.ChangeDisplaySettings(None, 0)  # fallback: older API to apply
        return True
    except Exception:
        return False


def _set_orientation_ctypes(name: str, orientation: int) -> bool:
    """Fallback: set orientation using ctypes EnumDisplaySettingsExW / ChangeDisplaySettingsExW."""
    try:
        user32 = ctypes.windll.user32
    except Exception:
        return False
    try:
        # Allocate buffer for DEVMODEW (public part)
        buf = (ctypes.c_byte * (DEVMODE_PUBLIC_SIZE + 64))()
        struct.pack_into("H", buf, OFF_DM_SIZE, DEVMODE_PUBLIC_SIZE)  # dmSize is WORD
        struct.pack_into("H", buf, OFF_DM_DRIVER_EXTRA, 0)

        name_w = ctypes.c_wchar_p(name)
        if not user32.EnumDisplaySettingsExW(name_w, win32con.ENUM_CURRENT_SETTINGS, ctypes.byref(buf), EDS_RAWMODE):
            if not user32.EnumDisplaySettingsExW(name_w, win32con.ENUM_REGISTRY_SETTINGS, ctypes.byref(buf), EDS_RAWMODE):
                for mode_i in range(60):
                    if user32.EnumDisplaySettingsExW(name_w, mode_i, ctypes.byref(buf), EDS_RAWMODE):
                        break
                else:
                    return False

        fields = struct.unpack_from("I", buf, OFF_DM_FIELDS)[0]
        fields |= DM_DISPLAYORIENTATION | DM_PELSWIDTH | DM_PELSHEIGHT
        struct.pack_into("I", buf, OFF_DM_FIELDS, fields)

        orient = struct.unpack_from("I", buf, OFF_DM_DISPLAY_ORIENTATION)[0]
        width = struct.unpack_from("I", buf, OFF_DM_PELS_WIDTH)[0]
        height = struct.unpack_from("I", buf, OFF_DM_PELS_HEIGHT)[0]
        if (orient + orientation) % 2 == 1:
            struct.pack_into("I", buf, OFF_DM_PELS_WIDTH, height)
            struct.pack_into("I", buf, OFF_DM_PELS_HEIGHT, width)
        struct.pack_into("I", buf, OFF_DM_DISPLAY_ORIENTATION, ORIENT_MAP[orientation])

        # Two-step apply for external monitors (same as win32 path)
        result = user32.ChangeDisplaySettingsExW(
            name_w, ctypes.byref(buf), None, CDS_UPDATEREGISTRY | CDS_NORESET, None
        )
        if result != 0:
            return False
        result = user32.ChangeDisplaySettingsExW(None, None, None, 0, None)
        return result == 0  # DISP_CHANGE_SUCCESSFUL
    except Exception:
        return False


# DisplayConfig API (works with NVIDIA external monitors)
QDC_ONLY_ACTIVE_PATHS = 0x00000002
QDC_VIRTUAL_MODE_AWARE = 0x00000010
SDC_APPLY = 0x80
SDC_USE_SUPPLIED_DISPLAY_CONFIG = 0x20
SDC_ALLOW_CHANGES = 0x400
SDC_SAVE_TO_DATABASE = 0x200
# DISPLAYCONFIG_ROTATION: 1=0°, 2=90°, 3=180°, 4=270°
DCFG_ROTATION_IDENTITY = 1
DCFG_ROTATION_90 = 2
DCFG_ROTATION_180 = 3
DCFG_ROTATION_270 = 4
DCFG_ROTATIONS = (DCFG_ROTATION_IDENTITY, DCFG_ROTATION_90, DCFG_ROTATION_180, DCFG_ROTATION_270)

# DISPLAYCONFIG_PATH_INFO: sourceInfo(20) + targetInfo(48) + flags(4) = 72. rotation at byte 40.
_PATH_INFO_SIZE = 72
_ROTATION_OFFSET_IN_PATH = 40
# sourceInfo: adapterId (8) + id (4) at start of each path
_SOURCE_ADAPTER_ID_OFFSET = 0
_SOURCE_ID_OFFSET = 8
# DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME = 1; viewGdiDeviceName matches EnumDisplayDevices DeviceName (\\.\DISPLAY1)
_DCFG_DEVICE_INFO_GET_SOURCE_NAME = 1
# DISPLAYCONFIG_SOURCE_DEVICE_NAME: header(20) + viewGdiDeviceName[32] = 84. CCHDEVICENAME=32
_SOURCE_DEVICE_NAME_PACKET_SIZE = 20 + 32 * 2  # 84


def _displayconfig_path_index_for_display(path_buf, path_count_val, display_device_name: str, user32) -> int:
    """Resolve which DisplayConfig path index corresponds to the given EnumDisplayDevices device name.
    Uses DisplayConfigGetDeviceInfo(GET_SOURCE_NAME) so we only rotate that path, not the laptop."""
    for p in range(path_count_val):
        base = p * _PATH_INFO_SIZE
        # Read source adapterId (LUID: 8 bytes) and id (4 bytes) from path's sourceInfo
        adapter_lo = struct.unpack_from("I", path_buf, base + _SOURCE_ADAPTER_ID_OFFSET)[0]
        adapter_hi = struct.unpack_from("I", path_buf, base + _SOURCE_ADAPTER_ID_OFFSET + 4)[0]
        source_id = struct.unpack_from("I", path_buf, base + _SOURCE_ID_OFFSET)[0]
        # Build DISPLAYCONFIG_DEVICE_INFO_HEADER + request for GET_SOURCE_NAME
        packet = (ctypes.c_byte * _SOURCE_DEVICE_NAME_PACKET_SIZE)()
        struct.pack_into("I", packet, 0, _DCFG_DEVICE_INFO_GET_SOURCE_NAME)  # type
        struct.pack_into("I", packet, 4, _SOURCE_DEVICE_NAME_PACKET_SIZE)   # size
        struct.pack_into("I", packet, 8, adapter_lo)
        struct.pack_into("I", packet, 12, adapter_hi)
        struct.pack_into("I", packet, 16, source_id)
        if user32.DisplayConfigGetDeviceInfo(ctypes.byref(packet)) != 0:
            continue
        # viewGdiDeviceName starts at offset 20, 32 WCHARs
        name_bytes = bytes(packet[20:84])
        try:
            view_name = name_bytes.decode("utf-16-le").split("\x00")[0]
        except Exception:
            view_name = ""
        if view_name.strip() and view_name.strip() == display_device_name.strip():
            return p
    return -1


def _set_orientation_displayconfig(display_index: int, orientation: int) -> bool:
    """Set rotation using DisplayConfig API. Only the path for the given display is changed (laptop stays fixed)."""
    try:
        user32 = ctypes.windll.user32
    except Exception:
        return False
    try:
        flags = QDC_ONLY_ACTIVE_PATHS | QDC_VIRTUAL_MODE_AWARE
        num_path = ctypes.c_uint32(0)
        num_mode = ctypes.c_uint32(0)
        err = user32.GetDisplayConfigBufferSizes(flags, ctypes.byref(num_path), ctypes.byref(num_mode))
        if err != 0:
            return False
        path_buf = (ctypes.c_byte * (_PATH_INFO_SIZE * num_path.value))()
        mode_buf = (ctypes.c_byte * (256 * num_mode.value))()
        path_count = ctypes.c_uint32(num_path.value)
        mode_count = ctypes.c_uint32(num_mode.value)
        err = user32.QueryDisplayConfig(
            flags, ctypes.byref(path_count), ctypes.byref(path_buf),
            ctypes.byref(mode_count), ctypes.byref(mode_buf), None
        )
        if err != 0:
            return False
        all_displays = get_all_display_names()
        if display_index >= len(all_displays):
            return False
        display_device_name = all_displays[display_index][0]
        # Map our display index (EnumDisplayDevices order) to DisplayConfig path index (path order can differ)
        path_index = _displayconfig_path_index_for_display(
            path_buf, path_count.value, display_device_name, user32
        )
        if path_index < 0:
            # Fallback: assume same order (may cause laptop to rotate with external on some setups)
            path_index = display_index
        if path_index >= num_path.value:
            return False
        # Set rotation only for this path; other paths (e.g. laptop) are left unchanged in the buffer
        base = path_index * _PATH_INFO_SIZE + _ROTATION_OFFSET_IN_PATH
        struct.pack_into("I", path_buf, base, DCFG_ROTATIONS[orientation])
        err = user32.SetDisplayConfig(
            path_count.value, ctypes.byref(path_buf),
            mode_count.value, ctypes.byref(mode_buf),
            SDC_APPLY | SDC_USE_SUPPLIED_DISPLAY_CONFIG | SDC_ALLOW_CHANGES | SDC_SAVE_TO_DATABASE
        )
        return err == 0
    except Exception:
        return False


def set_display_orientation(display_index: int, orientation: int) -> bool:
    """Set orientation (0-3) for display at display_index. Works with primary and external monitors."""
    if orientation not in (0, 1, 2, 3):
        return False
    all_displays = get_all_display_names()
    if display_index >= len(all_displays):
        return False
    name = all_displays[display_index][0]
    # 1) Try DisplayConfig API first (best for NVIDIA / external monitors)
    if _set_orientation_displayconfig(display_index, orientation):
        return True
    # 2) pywin32 DEVMODE + two-step apply
    if _set_orientation_win32(name, orientation):
        return True
    # 3) ctypes DEVMODE fallback
    return _set_orientation_ctypes(name, orientation)
