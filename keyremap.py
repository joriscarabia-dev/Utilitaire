import argparse
import ctypes
import json
import os
import queue
import re
import subprocess
import sys
import threading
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
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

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


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_uint16),
        ("wScan", ctypes.c_uint16),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_uint32),
        ("wParamL", ctypes.c_uint16),
        ("wParamH", ctypes.c_uint16),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("data", INPUT_UNION)]


def normalize_key(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("La touche initiale est vide.")
    key = value.strip().upper()
    key = KEY_ALIASES.get(key, key)
    if key.startswith("VK_"):
        key = key[3:]
    if key not in KEY_CODES:
        raise ValueError(
            f"« {value} » n’est pas une touche initiale reconnue. Choisis une touche de la liste."
        )
    return key


def key_choices():
    return [key for key in KEY_CODES if key not in {"RETURN", "ESCAPE"}]


def parse_target_item(value):
    item = value.strip()
    if not item:
        raise ValueError("La séquence de touches finales contient un élément vide.")
    upper = item.upper()
    upper = KEY_ALIASES.get(upper, upper)
    if upper.startswith("VK_"):
        upper = upper[3:]
    if upper in KEY_CODES:
        return upper, "vk", KEY_CODES[upper]
    if upper.startswith("U+"):
        hexadecimal = upper[2:]
        valid = len(hexadecimal) in (4, 5, 6) and all(
            character in "0123456789ABCDEF" for character in hexadecimal
        )
        if valid:
            codepoint = int(hexadecimal, 16)
            if codepoint <= 0xFFFF:
                character = chr(codepoint)
                return f"U+{codepoint:04X}", "unicode", character
        raise ValueError(
            f"Code Unicode invalide : {item}. Utilise par exemple U+00E9 pour é."
        )
    if len(item) == 1:
        if ord(item) > 0xFFFF:
            raise ValueError("Les caractères au-delà de U+FFFF ne sont pas pris en charge.")
        return item, "unicode", item
    raise ValueError(
        f"« {item} » n’est pas reconnu. Choisis une touche de la liste, un caractère comme é, ou U+00E9."
    )


def parse_target_sequence(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("La séquence de touches finales est vide.")
    items = [item.strip() for item in re.split(r"[,;]", value)]
    return [parse_target_item(item) for item in items]


def normalize_target_sequence(value):
    return ", ".join(item[0] for item in parse_target_sequence(value))


def target_to_keystrokes(value):
    return [(item[1], item[2]) for item in parse_target_sequence(value)]


def text_to_keystrokes(value):
    if not isinstance(value, str):
        raise ValueError("Le texte à envoyer doit être une chaîne de caractères.")
    if not value:
        raise ValueError("Le texte à envoyer est vide.")
    keystrokes = []
    for character in value:
        if character in ("\n", "\r"):
            keystrokes.append(("vk", 0x0D))
        elif character == "\t":
            keystrokes.append(("vk", 0x09))
        elif ord(character) <= 0xFFFF:
            keystrokes.append(("unicode", character))
        else:
            encoded = character.encode("utf-16-le")
            for index in range(0, len(encoded), 2):
                code_unit = int.from_bytes(encoded[index : index + 2], "little")
                keystrokes.append(("unicode", code_unit))
    return keystrokes


def normalize_latency(value):
    try:
        latency = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("La latence doit être un nombre de millisecondes.") from exc
    if latency < 0 or latency > 60000:
        raise ValueError("La latence doit être comprise entre 0 et 60000 ms.")
    return latency


def normalize_hold_duration(value):
    try:
        duration = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("La durée de maintien doit être un nombre de millisecondes.") from exc
    if duration < 0 or duration > 3600000:
        raise ValueError("La durée de maintien doit être comprise entre 0 et 3600000 ms.")
    return duration


def parse_mapping(spec, input_mode="keys"):
    if "=" not in spec:
        raise ValueError(f"Correspondance invalide : {spec}. Utilise SOURCE=CIBLE.")
    source, target = spec.split("=", 1)
    source = normalize_key(source)
    if input_mode == "text":
        if not target:
            raise ValueError("Le texte à envoyer est vide.")
    elif input_mode == "keys":
        target = normalize_target_sequence(target)
        if source == target:
            raise ValueError(f"La touche source et la touche cible sont identiques : {source}")
    else:
        raise ValueError(f"Mode d’envoi inconnu : {input_mode}")
    return source, target


def load_mappings(config_path=None, specs=None, input_mode="keys"):
    mappings = {}
    if config_path:
        data = json.loads(Path(config_path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Le fichier de configuration doit contenir un objet JSON.")
        for source, target in data.items():
            source = normalize_key(source)
            if input_mode == "text":
                if not isinstance(target, str) or not target:
                    raise ValueError("Le texte à envoyer doit être une chaîne non vide.")
            elif input_mode == "keys":
                target = normalize_target_sequence(target)
                if source == target:
                    raise ValueError(f"La touche source et la touche cible sont identiques : {source}")
            else:
                raise ValueError(f"Mode d’envoi inconnu : {input_mode}")
            mappings[source] = target
    for spec in specs or []:
        source, target = parse_mapping(spec, input_mode)
        mappings[source] = target
    if not mappings and not config_path and not specs:
        mappings["F10"] = "é"
    if not mappings:
        raise ValueError("Aucune correspondance configurée.")
    return mappings


def mapping_arguments(
    mappings, latency_ms=None, hold=False, hold_duration=None, input_mode=None
):
    arguments = []
    for source, target in mappings.items():
        arguments.extend(["--map", f"{source}={target}"])
    if input_mode is not None:
        arguments.extend(["--mode", input_mode])
    if latency_ms is not None:
        arguments.extend(["--latency", str(latency_ms)])
    if hold:
        arguments.append("--hold")
    if hold_duration is not None:
        arguments.extend(["--hold-duration", str(hold_duration)])
    return arguments


def is_admin():
    if os.name != "nt":
        return False
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    shell32.IsUserAnAdmin.restype = ctypes.c_int
    return bool(shell32.IsUserAnAdmin())


def relaunch_as_admin(arguments):
    if os.name != "nt":
        raise RuntimeError("La relance administrateur nécessite Windows.")
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    shell32.ShellExecuteW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_int,
    ]
    shell32.ShellExecuteW.restype = ctypes.c_size_t
    script = str(Path(__file__).resolve())
    parameters = subprocess.list2cmdline([script, *arguments])
    result = shell32.ShellExecuteW(None, "runas", sys.executable, parameters, None, 1)
    if result <= 32:
        raise RuntimeError(f"Windows a refusé la relance administrateur (code {result}).")


class KeyRemapper:
    def __init__(
        self,
        mappings,
        latency_ms=0,
        hold=False,
        hold_duration=0,
        on_error=None,
        input_mode="keys",
    ):
        if os.name != "nt":
            raise RuntimeError("Le remappage clavier nécessite Windows.")
        self.mappings = dict(mappings)
        self.latency_ms = normalize_latency(latency_ms)
        self.input_mode = input_mode
        self.hold = bool(hold) and input_mode == "keys"
        self.hold_duration = normalize_hold_duration(hold_duration)
        if input_mode == "text":
            converter = text_to_keystrokes
        elif input_mode == "keys":
            converter = target_to_keystrokes
        else:
            raise ValueError(f"Mode d’envoi inconnu : {input_mode}")
        self._vk_mappings = {
            KEY_CODES[source]: converter(target)
            for source, target in self.mappings.items()
        }
        self._on_error = on_error
        self._hook = None
        self._running = False
        self._pressed = set()
        self._queue = queue.Queue()
        self._stop_event = threading.Event()
        self._worker = None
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
        self._user32.SendInput.argtypes = [
            ctypes.c_uint,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        ]
        self._user32.SendInput.restype = ctypes.c_uint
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

    def _report_error(self, message):
        if self._on_error:
            self._on_error(message)
        else:
            print(message, file=sys.stderr)

    def _hook_callback(self, n_code, w_param, l_param):
        try:
            if n_code == HC_ACTION:
                info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                is_injected = bool(info.flags & LLKHF_INJECTED)
                is_key_event = w_param in (WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP)
                if not is_injected and is_key_event and info.vkCode in self._vk_mappings:
                    if w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        if info.vkCode not in self._pressed:
                            self._pressed.add(info.vkCode)
                            self._queue.put(self._vk_mappings[info.vkCode])
                    else:
                        self._pressed.discard(info.vkCode)
                    return 1
            return self._user32.CallNextHookEx(self._hook, n_code, w_param, l_param)
        except Exception as exc:
            self._report_error(f"Erreur de remappage : {exc}")
            return self._user32.CallNextHookEx(self._hook, n_code, w_param, l_param)

    def _send_key(self, kind, value, key_up):
        input_event = INPUT()
        input_event.type = INPUT_KEYBOARD
        flags = KEYEVENTF_KEYUP if key_up else 0
        if kind == "vk":
            key_data = KEYBDINPUT(
                wVk=value,
                wScan=0,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            )
        else:
            scan = value if isinstance(value, int) else ord(value)
            key_data = KEYBDINPUT(
                wVk=0,
                wScan=scan,
                dwFlags=flags | KEYEVENTF_UNICODE,
                time=0,
                dwExtraInfo=0,
            )
        input_event.data.ki = key_data
        sent = self._user32.SendInput(1, ctypes.byref(input_event), ctypes.sizeof(INPUT))
        if sent != 1:
            raise ctypes.WinError(ctypes.get_last_error())

    def _process_queue(self):
        held = []
        try:
            while True:
                try:
                    item = self._queue.get(timeout=0.1)
                except queue.Empty:
                    if self._stop_event.is_set():
                        return
                    continue
                try:
                    if item is None or self._stop_event.is_set():
                        return
                    for index, (kind, value) in enumerate(item):
                        if self._stop_event.is_set():
                            return
                        if index and self.latency_ms:
                            if self._stop_event.wait(self.latency_ms / 1000):
                                return
                        self._send_key(kind, value, False)
                        key = (kind, value)
                        if key not in held:
                            held.append(key)
                        if not self.hold:
                            self._send_key(kind, value, True)
                            held.remove(key)
                        elif self.hold_duration:
                            if self._stop_event.wait(self.hold_duration / 1000):
                                return
                            self._send_key(kind, value, True)
                            held.remove(key)
                except Exception as exc:
                    self._report_error(f"Erreur pendant l’envoi : {exc}")
                finally:
                    self._queue.task_done()
        finally:
            for kind, value in reversed(held):
                try:
                    self._send_key(kind, value, True)
                except Exception as exc:
                    self._report_error(f"Erreur pendant le relâchement : {exc}")

    def install(self):
        if self._hook:
            return
        module = self._kernel32.GetModuleHandleW(None)
        self._hook = self._user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._callback, module, 0
        )
        if not self._hook:
            raise ctypes.WinError(ctypes.get_last_error())
        self._queue = queue.Queue()
        self._stop_event.clear()
        self._worker = threading.Thread(target=self._process_queue, daemon=True)
        self._worker.start()

    def _message_loop(self):
        message = MSG()
        while self._running:
            while self._user32.PeekMessageW(
                ctypes.byref(message), None, 0, 0, PM_REMOVE
            ):
                if message.message == WM_QUIT:
                    return
                self._user32.TranslateMessage(ctypes.byref(message))
                self._user32.DispatchMessageW(ctypes.byref(message))
            time.sleep(0.01)

    def run(self):
        self.install()
        self._running = True
        try:
            self._message_loop()
        finally:
            self._running = False
            self.close()

    def stop(self):
        self._running = False

    def close(self):
        if self._hook:
            self._user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
        self._stop_event.set()
        self._queue.put(None)
        worker = self._worker
        if worker and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=2)
        self._worker = None
        self._pressed.clear()


class KeyRemapGUI:
    def __init__(
        self,
        tk,
        ttk,
        messagebox,
        mappings,
        latency_ms=0,
        hold=False,
        hold_duration=0,
        input_mode="keys",
    ):
        self.tk = tk
        self.ttk = ttk
        self.messagebox = messagebox
        self.mappings = dict(mappings)
        self.remapper = None
        self.events = queue.Queue()
        self.root = tk.Tk()
        self.root.title("KeyRemap")
        self.root.geometry("600x640")
        self.root.minsize(560, 580)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.status_text = tk.StringVar()
        self.source_var = tk.StringVar(value="F10")
        self.target_var = tk.StringVar(value="é")
        self.latency_var = tk.StringVar(value=str(latency_ms))
        self.mode_var = tk.StringVar(
            value="Texte libre" if input_mode == "text" else "Touches"
        )
        self.hold_var = tk.BooleanVar(value=hold)
        self.hold_duration_var = tk.StringVar(value=str(hold_duration))
        self._build()
        self._refresh_mappings()
        self.root.after(100, self._poll_events)
        if is_admin():
            self.status_text.set("Prêt — administrateur actif.")
        else:
            self.status_text.set(
                "Prêt — utilise « Relancer en administrateur » si nécessaire."
            )

    def _build(self):
        container = self.ttk.Frame(self.root, padding=12)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        mode_frame = self.ttk.Frame(container)
        mode_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.ttk.Label(mode_frame, text="Mode d’envoi :").pack(side="left")
        self.mode_box = self.ttk.Combobox(
            mode_frame,
            textvariable=self.mode_var,
            values=["Texte libre", "Touches"],
            state="readonly",
            width=16,
        )
        self.mode_box.pack(side="left", padx=(6, 0))
        self.mode_box.bind("<<ComboboxSelected>>", self._on_mode_change)
        self.ttk.Label(container, text="Touche initiale").grid(
            row=1, column=0, sticky="w"
        )
        self.source_box = self.ttk.Combobox(
            container, textvariable=self.source_var, values=key_choices()
        )
        self.source_box.grid(row=2, column=0, sticky="ew", pady=(2, 8))
        self.target_label = self.ttk.Label(container)
        self.target_label.grid(row=3, column=0, sticky="w")
        self.target_box = self.ttk.Combobox(
            container, textvariable=self.target_var, values=["é"] + key_choices()
        )
        self.target_box.grid(row=4, column=0, sticky="ew", pady=(2, 8))
        self.ttk.Label(container, text="Latence entre chaque envoi (ms)").grid(
            row=5, column=0, sticky="w"
        )
        self.latency_box = self.ttk.Spinbox(
            container,
            from_=0,
            to=60000,
            increment=10,
            textvariable=self.latency_var,
        )
        self.latency_box.grid(row=6, column=0, sticky="ew", pady=(2, 8))
        self.hold_check = self.ttk.Checkbutton(
            container,
            text="Maintenir les touches finales appuyées",
            variable=self.hold_var,
        )
        self.hold_check.grid(row=7, column=0, sticky="w", pady=(0, 4))
        hold_duration_frame = self.ttk.Frame(container)
        hold_duration_frame.grid(row=8, column=0, sticky="ew", pady=(0, 8))
        self.ttk.Label(
            hold_duration_frame, text="Durée de maintien (ms) :"
        ).pack(side="left")
        self.hold_duration_box = self.ttk.Spinbox(
            hold_duration_frame,
            from_=0,
            to=3600000,
            increment=100,
            textvariable=self.hold_duration_var,
            width=10,
        )
        self.hold_duration_box.pack(side="left", padx=(6, 0))
        self.ttk.Label(hold_duration_frame, text="(0 = infini)").pack(
            side="left", padx=(6, 0)
        )
        self.ttk.Button(
            container, text="Ajouter la correspondance", command=self.add_mapping
        ).grid(row=9, column=0, sticky="ew", pady=(0, 10))
        self.mapping_tree = self.ttk.Treeview(
            container, columns=("source", "target"), show="headings", height=5
        )
        self.mapping_tree.heading("source", text="Touche initiale")
        self.mapping_tree.heading("target", text="Texte / touches finales")
        self.mapping_tree.column("source", width=180, anchor="center")
        self.mapping_tree.column("target", width=330, anchor="center")
        self.mapping_tree.grid(row=10, column=0, sticky="nsew")
        container.rowconfigure(10, weight=1)
        buttons = self.ttk.Frame(container)
        buttons.grid(row=11, column=0, sticky="ew", pady=(10, 4))
        self.ttk.Button(
            buttons, text="Supprimer", command=self.remove_mapping
        ).pack(side="left")
        self.ttk.Button(buttons, text="Démarrer", command=self.start).pack(
            side="left", padx=(8, 0)
        )
        self.ttk.Button(buttons, text="Arrêter", command=self.stop).pack(
            side="left", padx=(8, 0)
        )
        self.ttk.Button(
            buttons, text="Relancer en administrateur", command=self.relaunch_admin
        ).pack(side="left", padx=(8, 0))
        self.ttk.Label(
            container, textvariable=self.status_text, wraplength=560
        ).grid(row=12, column=0, sticky="w", pady=(6, 0))
        self._on_mode_change()

    def selected_mode(self):
        return "text" if self.mode_var.get() == "Texte libre" else "keys"

    def _on_mode_change(self, event=None):
        is_text = self.selected_mode() == "text"
        if is_text:
            self.target_label.config(text="Texte à envoyer — recopié exactement")
            self.target_box.config(values=[])
            self.mapping_tree.heading("target", text="Texte à envoyer")
            state = "disabled"
        else:
            self.target_label.config(
                text="Touches finales — sépare les touches par des virgules"
            )
            self.target_box.config(values=["é"] + key_choices())
            self.mapping_tree.heading("target", text="Touches finales")
            state = "!disabled"
        self.hold_check.state([state])
        self.hold_duration_box.state([state])

    def _refresh_mappings(self):
        children = self.mapping_tree.get_children()
        if children:
            self.mapping_tree.delete(*children)
        for source, target in self.mappings.items():
            self.mapping_tree.insert("", "end", iid=source, values=(source, target))

    def _poll_events(self):
        try:
            while True:
                _, message = self.events.get_nowait()
                self.status_text.set(message)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def add_mapping(self):
        try:
            source = normalize_key(self.source_var.get())
            input_mode = self.selected_mode()
            target = self.target_var.get()
            if input_mode == "text":
                if not target:
                    raise ValueError("Le texte à envoyer est vide.")
            else:
                target = normalize_target_sequence(target)
                if source == target:
                    raise ValueError(
                        "Choisis une touche initiale différente de la séquence finale."
                    )
        except ValueError as exc:
            if self.selected_mode() == "text":
                detail = "Tout texte est accepté, y compris les espaces et la ponctuation."
            else:
                detail = "Exemples de touches finales : é, 2, U+00E9, é, ENTER."
            self.messagebox.showerror(
                "Correspondance invalide", f"{exc}\n\n{detail}"
            )
            return
        self.mappings[source] = target
        self._refresh_mappings()

    def remove_mapping(self):
        selection = self.mapping_tree.selection()
        if not selection:
            return
        for source in selection:
            self.mappings.pop(source, None)
        self._refresh_mappings()

    def start(self):
        if self.remapper:
            return
        if not self.mappings:
            self.messagebox.showerror(
                "Aucune correspondance", "Ajoute au moins une correspondance."
            )
            return
        try:
            latency_ms = normalize_latency(self.latency_var.get())
            hold_duration = normalize_hold_duration(self.hold_duration_var.get())
        except ValueError as exc:
            self.messagebox.showerror("Paramètres invalides", str(exc))
            return
        try:
            remapper = KeyRemapper(
                self.mappings,
                latency_ms=latency_ms,
                hold=self.hold_var.get(),
                hold_duration=hold_duration,
                on_error=self._on_remap_error,
                input_mode=self.selected_mode(),
            )
            remapper.install()
        except (OSError, RuntimeError) as exc:
            self.messagebox.showerror(
                "Impossible de démarrer",
                f"{exc}\n\nEssaie « Relancer en administrateur ».",
            )
            return
        self.remapper = remapper
        self.status_text.set("Remappage actif.")

    def stop(self):
        if self.remapper:
            self.remapper.close()
            self.remapper = None
        self.status_text.set("Remappage arrêté.")

    def _on_remap_error(self, message):
        self.events.put(("error", message))

    def relaunch_admin(self):
        if is_admin():
            self.messagebox.showinfo(
                "Administrateur", "Le programme est déjà administrateur."
            )
            return
        try:
            latency_ms = normalize_latency(self.latency_var.get())
            hold_duration = normalize_hold_duration(self.hold_duration_var.get())
        except ValueError as exc:
            self.messagebox.showerror("Paramètres invalides", str(exc))
            return
        arguments = mapping_arguments(
            self.mappings,
            latency_ms,
            hold=self.hold_var.get(),
            hold_duration=hold_duration,
            input_mode=self.selected_mode(),
        )
        self.stop()
        try:
            relaunch_as_admin(arguments)
        except (OSError, RuntimeError) as exc:
            self.messagebox.showerror("Administrateur", str(exc))
            return
        self.root.destroy()

    def close(self):
        self.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def run_gui(mappings, latency_ms=0, hold=False, hold_duration=0, input_mode="keys"):
    if os.name != "nt":
        raise RuntimeError("L’interface graphique nécessite Windows.")
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
    except ImportError as exc:
        raise RuntimeError(
            "Tkinter est requis. Réinstalle Python en cochant l’option tkinter."
        ) from exc
    app = KeyRemapGUI(
        tk,
        ttk,
        messagebox,
        mappings,
        latency_ms,
        hold,
        hold_duration,
        input_mode,
    )
    app.run()


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        description="Remappe des touches sous Windows avec une interface graphique."
    )
    parser.add_argument("--config", help="Fichier JSON contenant les correspondances.")
    parser.add_argument(
        "--map",
        dest="specs",
        action="append",
        default=[],
        metavar="SOURCE=CIBLE",
        help="Ajoute une correspondance, par exemple F10=é ou F10=é,ENTER.",
    )
    parser.add_argument(
        "--mode",
        choices=["text", "keys"],
        default="text",
        help="Envoie du texte libre (défaut) ou des touches.",
    )
    parser.add_argument(
        "--latency",
        default="0",
        metavar="MS",
        help="Latence entre chaque touche d’une séquence, de 0 à 60000 ms.",
    )
    parser.add_argument(
        "--hold",
        action="store_true",
        help="Maintenir les touches finales appuyées après leur envoi.",
    )
    parser.add_argument(
        "--hold-duration",
        default="0",
        metavar="MS",
        help="Durée de maintien en millisecondes ; 0 signifie infini.",
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Lance le mode terminal au lieu de l’interface graphique.",
    )
    parser.add_argument(
        "--elevate",
        action="store_true",
        help="Relance le programme avec les droits administrateur.",
    )
    args = parser.parse_args(arguments)
    try:
        mappings = load_mappings(args.config, args.specs, args.mode)
        latency_ms = normalize_latency(args.latency)
        hold_duration = normalize_hold_duration(args.hold_duration)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if os.name != "nt":
        parser.error("Ce logiciel doit être lancé sous Windows.")
    if args.elevate and not is_admin():
        try:
            relaunch_as_admin(arguments)
        except (OSError, RuntimeError) as exc:
            parser.exit(1, f"Erreur : {exc}\n")
        return 0
    try:
        if args.cli:
            remapper = KeyRemapper(
                mappings,
                latency_ms=latency_ms,
                hold=args.hold,
                hold_duration=hold_duration,
                input_mode=args.mode,
            )
            print(
                "Remappage actif : "
                + ", ".join(
                    f"{source} → {target}" for source, target in mappings.items()
                )
                + f" | Latence : {latency_ms} ms | Ctrl+C pour arrêter."
            )
            remapper.run()
        else:
            run_gui(mappings, latency_ms, args.hold, hold_duration, args.mode)
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"Erreur : {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
