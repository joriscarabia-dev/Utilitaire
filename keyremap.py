import argparse
import ctypes
import json
import os
import sys
import time
from pathlib import Path

WH_KEYBOARD_LL = 13
HC_ACTION = 0
PM_REMOVE = 1
WM_QUIT = 0x0012
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
LLKHF_INJECTED = 0x10
KEYEVENTF_KEYUP = 0x0002

KEY_CODES = {chr(code): code for code in range(ord("A"), ord("Z") + 1)}
KEY_CODES.update({str(digit): 0x30 + digit for digit in range(10)})
KEY_CODES.update({f"F{number}": 0x70 + number - 1 for number in range(1, 25)})
KEY_CODES.update(
    {
        "BACKSPACE": 0x08,
        "TAB": 0x09,
        "ENTER": 0x0D,
        "RETURN": 0x0D,
        "SHIFT": 0x10,
        "CTRL": 0x11,
        "ALT": 0x12,
        "PAUSE": 0x13,
        "CAPSLOCK": 0x14,
        "ESC": 0x1B,
        "ESCAPE": 0x1B,
        "SPACE": 0x20,
        "PAGEUP": 0x21,
        "PAGEDOWN": 0x22,
        "END": 0x23,
        "HOME": 0x24,
        "LEFT": 0x25,
        "UP": 0x26,
        "RIGHT": 0x27,
        "DOWN": 0x28,
        "PRINTSCREEN": 0x2C,
        "INSERT": 0x2D,
        "DELETE": 0x2E,
        "LWIN": 0x5B,
        "RWIN": 0x5C,
        "LSHIFT": 0xA0,
        "RSHIFT": 0xA1,
        "LCTRL": 0xA2,
        "RCTRL": 0xA3,
        "LALT": 0xA4,
        "RALT": 0xA5,
    }
)
KEY_ALIASES = {"É(2)": "2"}


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("message", ctypes.c_uint),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", ctypes.c_uint32),
        ("pt", POINT),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", ctypes.c_uint32),
        ("scanCode", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


def normalize_key(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Une touche doit être une chaîne non vide.")
    key = value.strip().upper()
    key = KEY_ALIASES.get(key, key)
    if key.startswith("VK_"):
        key = key[3:]
    if key not in KEY_CODES:
        raise ValueError(f"Touche inconnue : {value}")
    return key


def parse_mapping(spec):
    if "=" not in spec:
        raise ValueError(f"Correspondance invalide : {spec}. Utilise SOURCE=CIBLE.")
    source, target = spec.split("=", 1)
    source = normalize_key(source)
    target = normalize_key(target)
    if source == target:
        raise ValueError(f"La touche source et la touche cible sont identiques : {source}")
    return source, target


def load_mappings(config_path=None, specs=None):
    mappings = {}
    if config_path:
        data = json.loads(Path(config_path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Le fichier de configuration doit contenir un objet JSON.")
        for source, target in data.items():
            source = normalize_key(source)
            target = normalize_key(target)
            if source == target:
                raise ValueError(f"La touche source et la touche cible sont identiques : {source}")
            mappings[source] = target
    for spec in specs or []:
        source, target = parse_mapping(spec)
        mappings[source] = target
    if not mappings and not config_path and not specs:
        mappings["F10"] = "2"
    if not mappings:
        raise ValueError("Aucune correspondance configurée.")
    return mappings


class KeyRemapper:
    def __init__(self, mappings):
        if os.name != "nt":
            raise RuntimeError("Le remappage clavier nécessite Windows.")
        self.mappings = dict(mappings)
        self._vk_mappings = {
            KEY_CODES[source]: KEY_CODES[target] for source, target in self.mappings.items()
        }
        self._hook = None
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)
        self._callback_type = callback_type(
            ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_size_t
        )
        self._callback = self._callback_type(self._hook_callback)
        self._user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int,
            self._callback_type,
            ctypes.c_void_p,
            ctypes.c_uint32,
        ]
        self._user32.SetWindowsHookExW.restype = ctypes.c_void_p
        self._user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        self._user32.UnhookWindowsHookEx.restype = ctypes.c_int
        self._user32.CallNextHookEx.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_size_t,
            ctypes.c_size_t,
        ]
        self._user32.CallNextHookEx.restype = ctypes.c_ssize_t
        self._user32.keybd_event.argtypes = [
            ctypes.c_uint8,
            ctypes.c_uint8,
            ctypes.c_uint32,
            ctypes.c_size_t,
        ]
        self._user32.keybd_event.restype = None
        self._user32.PeekMessageW.argtypes = [
            ctypes.POINTER(MSG),
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_uint,
        ]
        self._user32.PeekMessageW.restype = ctypes.c_int
        self._user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
        self._user32.TranslateMessage.restype = ctypes.c_int
        self._user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
        self._user32.DispatchMessageW.restype = ctypes.c_ssize_t
        self._kernel32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
        self._kernel32.GetModuleHandleW.restype = ctypes.c_void_p

    def _hook_callback(self, n_code, w_param, l_param):
        try:
            if n_code == HC_ACTION:
                info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                is_injected = bool(info.flags & LLKHF_INJECTED)
                is_key_event = w_param in (WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP)
                if not is_injected and is_key_event and info.vkCode in self._vk_mappings:
                    key_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
                    self._send_key(self._vk_mappings[info.vkCode], key_up)
                    return 1
            return self._user32.CallNextHookEx(self._hook, n_code, w_param, l_param)
        except Exception as exc:
            print(f"Erreur de remappage : {exc}", file=sys.stderr)
            return self._user32.CallNextHookEx(self._hook, n_code, w_param, l_param)

    def _send_key(self, virtual_key, key_up):
        flags = KEYEVENTF_KEYUP if key_up else 0
        self._user32.keybd_event(virtual_key, 0, flags, 0)

    def _install(self):
        module = self._kernel32.GetModuleHandleW(None)
        self._hook = self._user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._callback, module, 0
        )
        if not self._hook:
            raise ctypes.WinError(ctypes.get_last_error())

    def _message_loop(self):
        message = MSG()
        while True:
            while self._user32.PeekMessageW(
                ctypes.byref(message), None, 0, 0, PM_REMOVE
            ):
                if message.message == WM_QUIT:
                    return
                self._user32.TranslateMessage(ctypes.byref(message))
                self._user32.DispatchMessageW(ctypes.byref(message))
            time.sleep(0.01)

    def run(self):
        self._install()
        try:
            self._message_loop()
        finally:
            self.close()

    def close(self):
        if self._hook:
            self._user32.UnhookWindowsHookEx(self._hook)
            self._hook = None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Remappe des touches sous Windows. Exemple : F10=é(2)."
    )
    parser.add_argument("--config", help="Fichier JSON contenant les correspondances.")
    parser.add_argument(
        "--map",
        dest="specs",
        action="append",
        default=[],
        metavar="SOURCE=CIBLE",
        help="Ajoute une correspondance, par exemple F10=2.",
    )
    args = parser.parse_args(argv)
    try:
        mappings = load_mappings(args.config, args.specs)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if os.name != "nt":
        parser.error("Ce logiciel doit être lancé sous Windows.")
    try:
        remapper = KeyRemapper(mappings)
        print(
            "Remappage actif : "
            + ", ".join(f"{source} → {target}" for source, target in mappings.items())
            + " | Ctrl+C pour arrêter."
        )
        remapper.run()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"Erreur : {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
