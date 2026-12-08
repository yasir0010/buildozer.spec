import csv
from datetime import datetime
import hashlib
import os
import socket
import subprocess
import tempfile

from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput


WHATSAPP_NUMBER = "03125549649"
SHOP_ADDRESS = "Near Boys Degree College, Sehnsa"
THANK_YOU_MSG = "Thanks for choosing Habibi Bite"
WHATSAPP_FOOTER_SCREEN = f"WhatsApp: {WHATSAPP_NUMBER}"
WHATSAPP_FOOTER_RECEIPT = f"[WA] WhatsApp: {WHATSAPP_NUMBER}"
CHECKOUT_PRINT_CODE = "00"
SETTINGS_PASSCODE = "4008"

# Professional POS Color Palette (RGBA)
BG_DARK = (0.043, 0.067, 0.125, 1)
SURFACE_CARD = (0.067, 0.094, 0.153, 1)
SURFACE_ELEVATED = (0.118, 0.161, 0.231, 1)
BORDER_SUBTLE = (0.20, 0.255, 0.33, 1)
TEXT_PRIMARY = (0.97, 0.98, 0.99, 1)
TEXT_MUTED = (0.58, 0.64, 0.72, 1)
ACCENT_BLUE = (0.145, 0.388, 0.922, 1)
ACCENT_GREEN = (0.086, 0.639, 0.290, 1)
ACCENT_AMBER = (0.851, 0.467, 0.024, 1)
ACCENT_RED = (0.863, 0.149, 0.149, 1)
ACCENT_TEAL = (0.051, 0.584, 0.533, 1)
ACCENT_SLATE = (0.278, 0.333, 0.412, 1)


def _apply_box_style(widget, bg_color, border_color=None, radius_dp=10):
    def _redraw(*_):
        widget.canvas.before.clear()
        with widget.canvas.before:
            Color(*bg_color)
            RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius_dp)])
            if border_color is not None:
                Color(*border_color)
                Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, dp(radius_dp)), width=1.1)

    widget.bind(pos=_redraw, size=_redraw)
    _redraw()


def make_pro_button(text, bg_color=ACCENT_BLUE, height_dp=46, font_size_dp=14, bold=True):
    btn = Button(
        text=text,
        size_hint_y=None,
        height=dp(height_dp),
        font_size=dp(font_size_dp),
        bold=bold,
        color=TEXT_PRIMARY,
        background_normal="",
        background_down="",
        background_color=(0, 0, 0, 0),
    )

    def _draw_btn(*_):
        btn.canvas.before.clear()
        shade = tuple(max(0.0, c * 0.78) if i < 3 else c for i, c in enumerate(bg_color))
        active_col = shade if btn.state == "down" else bg_color
        with btn.canvas.before:
            Color(*active_col)
            RoundedRectangle(pos=btn.pos, size=btn.size, radius=[dp(8)])

    btn.bind(pos=_draw_btn, size=_draw_btn, state=_draw_btn)
    _draw_btn()
    return btn


def make_pro_input(hint_text="", text="", password=False, input_filter=None, height_dp=44):
    return TextInput(
        hint_text=hint_text,
        text=text,
        password=password,
        input_filter=input_filter,
        multiline=False,
        size_hint_y=None,
        height=dp(height_dp),
        font_size=dp(14),
        foreground_color=TEXT_PRIMARY,
        hint_text_color=TEXT_MUTED,
        cursor_color=(0.22, 0.74, 0.97, 1),
        background_normal="",
        background_active="",
        background_color=SURFACE_ELEVATED,
        padding=[dp(10), dp(10)],
    )


def get_data_dir():
    android_downloads = "/storage/emulated/0/Download"
    if os.path.exists(android_downloads) and os.access(android_downloads, os.W_OK):
        target_dir = os.path.join(android_downloads, "HabibiBite_POS")
        try:
            os.makedirs(target_dir, exist_ok=True)
            return target_dir
        except Exception:
            pass
    return "."


DATA_DIR = get_data_dir()

USERS_CSV = os.path.join(DATA_DIR, "habibi_users.csv")
SALES_CSV = os.path.join(DATA_DIR, "habibi_sales.csv")
STOCK_CSV = os.path.join(DATA_DIR, "habibi_stock_log.csv")
INVENTORY_CSV = os.path.join(DATA_DIR, "habibi_inventory.csv")
PRINTER_CSV = os.path.join(DATA_DIR, "habibi_printer_config.csv")
MENU_CSV = os.path.join(DATA_DIR, "habibi_menu.csv")


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def ensure_csv_headers():
    if not os.path.exists(USERS_CSV):
        with open(USERS_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["username", "password_hash"])
            writer.writerow(["admin", hash_password("habibi123")])

    if not os.path.exists(SALES_CSV):
        with open(SALES_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["datetime", "user", "items", "total_pkr", "cost_pkr", "profit_pkr", "cheese_used_g"])

    if not os.path.exists(STOCK_CSV):
        with open(STOCK_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["datetime", "event_type", "user", "details", "cheese_balance_g"])

    if not os.path.exists(MENU_CSV):
        save_menu_items([
            {"name": "Small Pizza", "price": 800.0, "cost": 420.0, "cheese_g": 60.0},
            {"name": "Medium Pizza", "price": 1200.0, "cost": 650.0, "cheese_g": 100.0},
            {"name": "Large Pizza", "price": 1600.0, "cost": 880.0, "cheese_g": 135.0},
            {"name": "Burger", "price": 350.0, "cost": 180.0, "cheese_g": 20.0},
            {"name": "Fries", "price": 250.0, "cost": 110.0, "cheese_g": 0.0},
        ])

    if not os.path.exists(PRINTER_CSV):
        save_printer_config({
            "mode": "BLUETOOTH",
            "wifi_ip": "192.168.1.100",
            "wifi_port": "9100",
            "bt_mac": "",
            "usb_path": "/dev/usb/lp0",
            "auto_print": "1",
        })


def load_menu_items():
    ensure_csv_headers()
    items = []
    try:
        with open(MENU_CSV, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = (row.get("name") or "").strip()
                if not name:
                    continue
                items.append({
                    "name": name,
                    "price": float(row.get("price", 0) or 0),
                    "cost": float(row.get("cost", 0) or 0),
                    "cheese_g": float(row.get("cheese_g", 0) or 0),
                })
    except Exception as e:
        print("Error loading menu CSV:", e)

    if not items:
        items = [
            {"name": "Small Pizza", "price": 800.0, "cost": 420.0, "cheese_g": 60.0},
            {"name": "Medium Pizza", "price": 1200.0, "cost": 650.0, "cheese_g": 100.0},
            {"name": "Large Pizza", "price": 1600.0, "cost": 880.0, "cheese_g": 135.0},
            {"name": "Burger", "price": 350.0, "cost": 180.0, "cheese_g": 20.0},
            {"name": "Fries", "price": 250.0, "cost": 110.0, "cheese_g": 0.0},
        ]
        save_menu_items(items)
    return items


def save_menu_items(menu_list):
    try:
        with open(MENU_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["name", "price", "cost", "cheese_g"])
            for item in menu_list:
                writer.writerow([
                    item["name"],
                    f"{float(item['price']):.0f}",
                    f"{float(item.get('cost', 0)):.0f}",
                    f"{float(item['cheese_g']):.0f}",
                ])
    except Exception as e:
        print("Error saving menu CSV:", e)


def load_printer_config():
    default_cfg = {
        "mode": "BLUETOOTH",
        "wifi_ip": "192.168.1.100",
        "wifi_port": "9100",
        "bt_mac": "",
        "usb_path": "/dev/usb/lp0",
        "auto_print": "1",
    }
    if not os.path.exists(PRINTER_CSV):
        return default_cfg
    try:
        with open(PRINTER_CSV, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                return {
                    "mode": row.get("mode", "BLUETOOTH"),
                    "wifi_ip": row.get("wifi_ip", "192.168.1.100"),
                    "wifi_port": row.get("wifi_port", "9100"),
                    "bt_mac": row.get("bt_mac", ""),
                    "usb_path": row.get("usb_path", "/dev/usb/lp0"),
                    "auto_print": row.get("auto_print", "1"),
                }
    except Exception as e:
        print("Error loading printer CSV:", e)
    return default_cfg


def save_printer_config(cfg):
    try:
        with open(PRINTER_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["mode", "wifi_ip", "wifi_port", "bt_mac", "usb_path", "auto_print"])
            writer.writerow([
                cfg.get("mode", "BLUETOOTH"),
                cfg.get("wifi_ip", "192.168.1.100"),
                cfg.get("wifi_port", "9100"),
                cfg.get("bt_mac", ""),
                cfg.get("usb_path", "/dev/usb/lp0"),
                cfg.get("auto_print", "1"),
            ])
    except Exception as e:
        print("Error saving printer CSV:", e)


def load_users():
    ensure_csv_headers()
    users = {}
    try:
        with open(USERS_CSV, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                u = (row.get("username") or "").strip()
                p = (row.get("password_hash") or "").strip()
                if u and p:
                    users[u] = p
    except Exception as e:
        print("Error loading users CSV:", e)
    if "admin" not in users:
        users["admin"] = hash_password("habibi123")
    return users


def save_user(username, password):
    ensure_csv_headers()
    with open(USERS_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([username, hash_password(password)])


def load_inventory_state():
    default_state = {
        "cheese_stock": 5000.0,
        "added_today": 0.0,
        "used_today": 0.0,
        "daily_total_orders": 0,
        "daily_total_sales": 0.0,
        "small_count": 0,
        "medium_count": 0,
        "large_count": 0,
    }
    if not os.path.exists(INVENTORY_CSV):
        save_inventory_state(default_state)
        return default_state
    try:
        with open(INVENTORY_CSV, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                return {
                    "cheese_stock": float(row.get("cheese_stock", 5000.0)),
                    "added_today": float(row.get("added_today", 0.0)),
                    "used_today": float(row.get("used_today", 0.0)),
                    "daily_total_orders": int(float(row.get("daily_total_orders", 0))),
                    "daily_total_sales": float(row.get("daily_total_sales", 0.0)),
                    "small_count": int(float(row.get("small_count", 0))),
                    "medium_count": int(float(row.get("medium_count", 0))),
                    "large_count": int(float(row.get("large_count", 0))),
                }
    except Exception as e:
        print("Error loading inventory CSV:", e)
    return default_state


def save_inventory_state(state):
    try:
        with open(INVENTORY_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "cheese_stock",
                "added_today",
                "used_today",
                "daily_total_orders",
                "daily_total_sales",
                "small_count",
                "medium_count",
                "large_count",
            ])
            writer.writerow([
                f"{state['cheese_stock']:.2f}",
                f"{state['added_today']:.2f}",
                f"{state['used_today']:.2f}",
                state["daily_total_orders"],
                f"{state['daily_total_sales']:.2f}",
                state["small_count"],
                state["medium_count"],
                state["large_count"],
            ])
    except Exception as e:
        print("Error saving inventory CSV:", e)


def log_sale_to_csv(dt_str, user, items_summary, total_amount, total_cost, total_profit, cheese_used):
    ensure_csv_headers()
    with open(SALES_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            dt_str,
            user,
            items_summary,
            f"{total_amount:.0f}",
            f"{total_cost:.0f}",
            f"{total_profit:.0f}",
            f"{cheese_used:.0f}",
        ])


def log_stock_to_csv(dt_str, event_type, user, details, cheese_balance):
    ensure_csv_headers()
    with open(STOCK_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([dt_str, event_type, user, details, f"{cheese_balance:.0f}"])


def sanitize_for_thermal_print(text):
    return text.replace(WHATSAPP_FOOTER_SCREEN, WHATSAPP_FOOTER_RECEIPT)


def build_escpos_bytes(receipt_text):
    clean_text = sanitize_for_thermal_print(receipt_text)
    esc_init = b"\x1b\x40"
    align_left = b"\x1b\x61\x00"
    body = clean_text.encode("cp437", errors="replace") + b"\n\n\n"
    cut = b"\x1d\x56\x41\x03"
    return esc_init + align_left + body + cut


def _try_android_jnius_bt_print(mac_address, raw_bytes):
    try:
        from jnius import autoclass

        BluetoothAdapter = autoclass("android.bluetooth.BluetoothAdapter")
        UUID = autoclass("java.util.UUID")

        adapter = BluetoothAdapter.getDefaultAdapter()
        if adapter is None or not adapter.isEnabled():
            return False, "Android Bluetooth off hai ya available nahi."

        clean_mac = mac_address.strip().upper()
        device = adapter.getRemoteDevice(clean_mac)
        spp_uuid = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")

        try:
            adapter.cancelDiscovery()
        except Exception:
            pass

        sock = device.createRfcommSocketToServiceRecord(spp_uuid)
        sock.connect()
        out = sock.getOutputStream()
        out.write(raw_bytes)
        out.flush()
        out.close()
        sock.close()
        return True, f"Bluetooth Printer ({clean_mac}) par print ho gaya!"
    except Exception as e:
        return False, f"pyjnius.BT: {e}"


def trigger_android_print_intent(receipt_text, label):
    printable_text = sanitize_for_thermal_print(receipt_text)
    tmp_file = os.path.join(tempfile.gettempdir(), "habibi_print_receipt.txt")
    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            f.write(printable_text)
    except Exception:
        pass

    commands = [
        (
            "RawBT",
            [
                "am", "start",
                "-n", "ru.a402d.rawbtprinter/.activity.MainActivity",
                "-a", "android.intent.action.SEND",
                "-t", "text/plain",
                "--es", "android.intent.extra.TEXT", printable_text,
            ],
        ),
        (
            "Android Share/Print",
            [
                "am", "start",
                "-a", "android.intent.action.SEND",
                "-t", "text/plain",
                "--es", "android.intent.extra.TEXT", printable_text,
            ],
        ),
    ]

    last_err = ""
    for app_label, cmd in commands:
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
            err_txt = (res.stderr or "").strip()
            if res.returncode == 0 and "Error" not in err_txt and "Exception" not in err_txt:
                return True, f"{label} ({app_label}) print intent bhej diya gaya hai!"
            last_err = err_txt or (res.stdout or "").strip() or f"exit code {res.returncode}"
        except Exception as e:
            last_err = str(e)

    return False, f"{label} print intent launch nahi ho saka ({last_err}). Receipt file: {tmp_file}"


def send_to_printer(receipt_text, cfg):
    mode = cfg.get("mode", "BLUETOOTH").upper()
    raw_bytes = build_escpos_bytes(receipt_text)

    if mode == "WIFI":
        ip = cfg.get("wifi_ip", "").strip()
        try:
            port = int(cfg.get("wifi_port", "9100") or 9100)
        except ValueError:
            port = 9100
        if not ip:
            return False, "Wi-Fi Printer IP khali hai! Printer Setup mein IP daalein."
        try:
            with socket.create_connection((ip, port), timeout=5) as s:
                s.settimeout(5)
                s.sendall(raw_bytes)
            return True, f"Wi-Fi Printer ({ip}:{port}) par print bhej diya gaya!"
        except Exception as e:
            return False, f"Wi-Fi Print Error ({ip}:{port}): {e}"

    elif mode == "BLUETOOTH":
        mac = cfg.get("bt_mac", "").strip()
        bt_errors = []
        if mac:
            ok_jnius, msg_jnius = _try_android_jnius_bt_print(mac, raw_bytes)
            if ok_jnius:
                return True, msg_jnius
            bt_errors.append(msg_jnius)

        if mac and hasattr(socket, "AF_BLUETOOTH"):
            try:
                bt_sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
                bt_sock.settimeout(6)
                bt_sock.connect((mac, 1))
                bt_sock.sendall(raw_bytes)
                bt_sock.close()
                return True, f"Bluetooth Printer ({mac}) par print ho gaya!"
            except Exception as e:
                bt_errors.append(f"socket.RFCOMM: {e}")

        ok, intent_msg = trigger_android_print_intent(receipt_text, "Bluetooth")
        if bt_errors:
            return ok, f"{intent_msg}\n[BT detail: {' | '.join(bt_errors)}]"
        return ok, intent_msg

    elif mode == "USB":
        usb_path = cfg.get("usb_path", "/dev/usb/lp0").strip() or "/dev/usb/lp0"
        if os.path.exists(usb_path):
            try:
                with open(usb_path, "wb") as usb_dev:
                    usb_dev.write(raw_bytes)
                    usb_dev.flush()
                return True, f"USB/OTG Printer ({usb_path}) par print ho gaya!"
            except Exception as e:
                ok, intent_msg = trigger_android_print_intent(receipt_text, "USB/OTG")
                return ok, f"USB device open error ({usb_path}): {e}\n{intent_msg}"
        ok, intent_msg = trigger_android_print_intent(receipt_text, "USB/OTG")
        return ok, f"USB path '{usb_path}' Android par nahi mila.\n{intent_msg}"

    else:
        return trigger_android_print_intent(receipt_text, "System")


def show_alert(title, message):
    box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
    _apply_box_style(box, SURFACE_CARD, BORDER_SUBTLE, radius_dp=12)
    lbl = Label(
        text=message,
        color=TEXT_PRIMARY,
        font_size=dp(13),
        text_size=(Window.width * 0.75, None),
        halign="center",
        valign="middle",
    )
    lbl.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1] + dp(12)))
    box.add_widget(lbl)
    btn = make_pro_button("OK", bg_color=ACCENT_GREEN, height_dp=42, font_size_dp=13)
    box.add_widget(btn)
    pop = Popup(
        title=title,
        content=box,
        size_hint=(0.88, None),
        height=dp(245),
        auto_dismiss=False,
        background="",
        background_color=(0, 0, 0, 0),
    )
    btn.bind(on_release=pop.dismiss)
    pop.open()


def ask_code_popup(title, prompt, password_mode=True, on_submit=None):
    box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
    _apply_box_style(box, SURFACE_CARD, BORDER_SUBTLE, radius_dp=12)
    box.add_widget(Label(text=prompt, color=TEXT_PRIMARY, font_size=dp(13), size_hint_y=None, height=dp(32)))
    inp = make_pro_input(hint_text="Enter code...", password=password_mode, height_dp=44)
    box.add_widget(inp)

    row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(42))
    btn_ok = make_pro_button("OK", bg_color=ACCENT_GREEN, height_dp=42, font_size_dp=13)
    btn_cancel = make_pro_button("Cancel", bg_color=ACCENT_RED, height_dp=42, font_size_dp=13)
    row.add_widget(btn_ok)
    row.add_widget(btn_cancel)
    box.add_widget(row)

    pop = Popup(
        title=title,
        content=box,
        size_hint=(0.88, None),
        height=dp(230),
        auto_dismiss=False,
        background="",
        background_color=(0, 0, 0, 0),
    )

    def _ok(*_):
        val = inp.text.strip()
        pop.dismiss()
        if callable(on_submit):
            on_submit(val)

    btn_ok.bind(on_release=_ok)
    inp.bind(on_text_validate=_ok)
    btn_cancel.bind(on_release=pop.dismiss)
    pop.open()


class RootContainer(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        _apply_box_style(self, BG_DARK, radius_dp=0)
        self.active_user = None
        self.show_login_screen()

    def show_login_screen(self):
        self.clear_widgets()
        self.add_widget(LoginScreen(on_authenticated=self.show_pos_screen))

    def show_pos_screen(self, username):
        self.active_user = username
        self.clear_widgets()
        self.add_widget(PosScreen(active_user=username, on_logout=self.show_login_screen))


class LoginScreen(AnchorLayout):
    def __init__(self, on_authenticated, **kwargs):
        super().__init__(anchor_x="center", anchor_y="center", padding=dp(18), **kwargs)
        self.on_authenticated = on_authenticated
        self.users_db = load_users()
        self.card = BoxLayout(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(12),
            size_hint=(None, None),
            width=min(Window.width - dp(36), dp(360)),
        )
        self.card.bind(minimum_height=self.card.setter("height"))
        Window.bind(width=self._sync_card_width)
        _apply_box_style(self.card, SURFACE_CARD, BORDER_SUBTLE, radius_dp=14)
        self.add_widget(self.card)
        self.build_login()

    def _sync_card_width(self, _win, w):
        self.card.width = min(max(dp(260), w - dp(36)), dp(360))

    def build_login(self):
        self.card.clear_widgets()
        self.card.add_widget(Label(
            text="HABIBI BITE POS",
            font_size=dp(22),
            bold=True,
            color=TEXT_PRIMARY,
            size_hint_y=None,
            height=dp(36),
        ))
        self.card.add_widget(Label(
            text="Staff Authentication",
            font_size=dp(13),
            color=(0.22, 0.74, 0.97, 1),
            size_hint_y=None,
            height=dp(24),
        ))

        self.ent_user = make_pro_input(hint_text="Username", height_dp=44)
        self.ent_pass = make_pro_input(hint_text="Password", password=True, height_dp=44)
        self.card.add_widget(self.ent_user)
        self.card.add_widget(self.ent_pass)

        btn_login = make_pro_button("Secure Login", bg_color=ACCENT_GREEN, height_dp=46, font_size_dp=14)
        btn_login.bind(on_release=self.check_login)
        self.card.add_widget(btn_login)

        btn_reg = make_pro_button("Create Staff Account", bg_color=ACCENT_BLUE, height_dp=42, font_size_dp=13)
        btn_reg.bind(on_release=self.build_signup)
        self.card.add_widget(btn_reg)

    def build_signup(self, *_):
        self.card.clear_widgets()
        self.card.add_widget(Label(
            text="HABIBI BITE POS",
            font_size=dp(22),
            bold=True,
            color=TEXT_PRIMARY,
            size_hint_y=None,
            height=dp(36),
        ))
        self.card.add_widget(Label(
            text="Staff Registration",
            font_size=dp(13),
            color=(0.22, 0.74, 0.97, 1),
            size_hint_y=None,
            height=dp(24),
        ))

        self.ent_new_u = make_pro_input(hint_text="New Username", height_dp=42)
        self.ent_new_p = make_pro_input(hint_text="New Password", password=True, height_dp=42)
        self.ent_conf_p = make_pro_input(hint_text="Confirm Password", password=True, height_dp=42)
        self.card.add_widget(self.ent_new_u)
        self.card.add_widget(self.ent_new_p)
        self.card.add_widget(self.ent_conf_p)

        btn_save = make_pro_button("Register Account", bg_color=ACCENT_BLUE, height_dp=44, font_size_dp=13)
        btn_save.bind(on_release=self.register_user)
        self.card.add_widget(btn_save)

        btn_back = make_pro_button("Back to Login", bg_color=ACCENT_SLATE, height_dp=40, font_size_dp=12)
        btn_back.bind(on_release=lambda *_: self.build_login())
        self.card.add_widget(btn_back)

    def register_user(self, *_):
        u = self.ent_new_u.text.strip()
        p = self.ent_new_p.text.strip()
        cp = self.ent_conf_p.text.strip()
        if not u or not p:
            show_alert("Error", "Username aur password khali nahi ho sakta.")
            return
        self.users_db = load_users()
        if u in self.users_db:
            show_alert("Error", "Yeh username pehle se maujood hai.")
            return
        if p != cp:
            show_alert("Error", "Passwords match nahi kar rahe.")
            return
        save_user(u, p)
        self.users_db = load_users()
        show_alert("Success", f"Account '{u}' ban gaya hai.")
        self.build_login()

    def check_login(self, *_):
        self.users_db = load_users()
        u = self.ent_user.text.strip()
        pwd = hash_password(self.ent_pass.text.strip())
        if u in self.users_db and self.users_db[u] == pwd:
            self.on_authenticated(u)
        else:
            show_alert("Login Failed", "Galat username ya password.")


class PosScreen(BoxLayout):
    def __init__(self, active_user, on_logout, **kwargs):
        super().__init__(orientation="vertical", padding=dp(8), spacing=dp(6), **kwargs)
        _apply_box_style(self, BG_DARK, radius_dp=0)
        self.active_user = active_user
        self.on_logout = on_logout

        self.printer_cfg = load_printer_config()
        self.menu_items = load_menu_items()
        state = load_inventory_state()

        self.cheese_stock = state["cheese_stock"]
        self.added_today = state["added_today"]
        self.used_today = state["used_today"]
        self.daily_total_orders = state["daily_total_orders"]
        self.daily_total_sales = state["daily_total_sales"]
        self.pizza_counts = {
            "Small": state["small_count"],
            "Medium": state["medium_count"],
            "Large": state["large_count"],
        }
        self.cart = []
        self.build_main_pos()

    def _make_full_window_header(self, title_text, back_callback, show_back=True):
        top = BoxLayout(size_hint_y=None, height=dp(48), padding=[dp(6), dp(4)], spacing=dp(6))
        _apply_box_style(top, SURFACE_CARD, BORDER_SUBTLE, radius_dp=10)

        if show_back and callable(back_callback):
            btn_back = make_pro_button("<- Back", bg_color=ACCENT_SLATE, height_dp=38, font_size_dp=12)
            btn_back.size_hint_x = None
            btn_back.width = dp(82)
            btn_back.bind(on_release=lambda *_: back_callback())
            top.add_widget(btn_back)

        top.add_widget(Label(
            text=title_text,
            bold=True,
            color=TEXT_PRIMARY,
            font_size=dp(13),
        ))

        btn_out = make_pro_button("Log Out", bg_color=ACCENT_RED, height_dp=38, font_size_dp=12)
        btn_out.size_hint_x = None
        btn_out.width = dp(86)
        btn_out.bind(on_release=lambda *_: self._do_logout())
        top.add_widget(btn_out)
        return top

    def _do_logout(self):
        self.persist_state()
        self.on_logout()

    def persist_state(self):
        save_inventory_state({
            "cheese_stock": self.cheese_stock,
            "added_today": self.added_today,
            "used_today": self.used_today,
            "daily_total_orders": self.daily_total_orders,
            "daily_total_sales": self.daily_total_sales,
            "small_count": self.pizza_counts.get("Small", 0),
            "medium_count": self.pizza_counts.get("Medium", 0),
            "large_count": self.pizza_counts.get("Large", 0),
        })

    def get_item_map(self):
        return {m["name"]: m for m in self.menu_items}

    def build_main_pos(self):
        self.clear_widgets()
        self.printer_cfg = load_printer_config()
        self.menu_items = load_menu_items()

        top = BoxLayout(size_hint_y=None, height=dp(48), padding=[dp(8), dp(4)], spacing=dp(6))
        _apply_box_style(top, SURFACE_CARD, BORDER_SUBTLE, radius_dp=10)
        top.add_widget(Label(text=f"Habibi Bite | {self.active_user}", bold=True, color=TEXT_PRIMARY, font_size=dp(13)))

        btn_set = make_pro_button("Settings", bg_color=ACCENT_BLUE, height_dp=38, font_size_dp=12)
        btn_set.size_hint_x = None
        btn_set.width = dp(86)
        btn_set.bind(on_release=self.open_settings_gate)

        btn_out = make_pro_button("Log Out", bg_color=ACCENT_RED, height_dp=38, font_size_dp=12)
        btn_out.size_hint_x = None
        btn_out.width = dp(86)
        btn_out.bind(on_release=lambda *_: self._do_logout())

        top.add_widget(btn_set)
        top.add_widget(btn_out)
        self.add_widget(top)

        mode = self.printer_cfg.get("mode", "BLUETOOTH")
        mac_or_ip = self.printer_cfg.get("bt_mac") if mode == "BLUETOOTH" else self.printer_cfg.get("wifi_ip")
        status_bar = BoxLayout(size_hint_y=None, height=dp(30), padding=[dp(8), dp(2)])
        _apply_box_style(status_bar, SURFACE_ELEVATED, radius_dp=8)
        status_bar.add_widget(Label(
            text=f"Printer: {mode} ({mac_or_ip or 'Not Set'})  |  Cheese: {self.cheese_stock:.0f}g",
            color=(0.22, 0.74, 0.97, 1),
            font_size=dp(11),
            bold=True,
        ))
        self.add_widget(status_bar)

        menu_card = BoxLayout(orientation="vertical", padding=dp(6), size_hint=(1, 0.46))
        _apply_box_style(menu_card, SURFACE_CARD, BORDER_SUBTLE, radius_dp=10)
        menu_scroll = ScrollView()
        menu_grid = GridLayout(cols=2, spacing=dp(8), size_hint_y=None)
        menu_grid.bind(minimum_height=menu_grid.setter("height"))

        for item in self.menu_items:
            b = make_pro_button(
                f"{item['name']}\n{item['price']:.0f} PKR",
                bg_color=SURFACE_ELEVATED,
                height_dp=60,
                font_size_dp=13,
            )
            b.bind(on_release=lambda _btn, name=item["name"]: self.add_to_cart(name))
            menu_grid.add_widget(b)

        menu_scroll.add_widget(menu_grid)
        menu_card.add_widget(menu_scroll)
        self.add_widget(menu_card)

        cart_card = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(4), size_hint=(1, 0.30))
        _apply_box_style(cart_card, SURFACE_CARD, BORDER_SUBTLE, radius_dp=10)
        self.cart_box = TextInput(
            readonly=True,
            text="Cart empty hai.",
            font_size=dp(13),
            foreground_color=TEXT_PRIMARY,
            background_normal="",
            background_color=SURFACE_ELEVATED,
            padding=[dp(8), dp(8)],
        )
        cart_card.add_widget(self.cart_box)

        self.lbl_total = Label(
            text="Total: 0 PKR",
            bold=True,
            font_size=dp(15),
            color=(0.29, 0.87, 0.50, 1),
            size_hint_y=None,
            height=dp(28),
        )
        cart_card.add_widget(self.lbl_total)
        self.add_widget(cart_card)

        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        btn_rem = make_pro_button("Remove Last", bg_color=ACCENT_RED, height_dp=48, font_size_dp=13)
        btn_rem.bind(on_release=self.remove_last_item)

        btn_clr = make_pro_button("Clear", bg_color=ACCENT_SLATE, height_dp=48, font_size_dp=13)
        btn_clr.bind(on_release=self.clear_cart)

        btn_chk = make_pro_button("Checkout & Print", bg_color=ACCENT_GREEN, height_dp=48, font_size_dp=13)
        btn_chk.bind(on_release=self.start_checkout)

        actions.add_widget(btn_rem)
        actions.add_widget(btn_clr)
        actions.add_widget(btn_chk)
        self.add_widget(actions)

        self.refresh_cart_ui()

    def add_to_cart(self, item_name):
        item_map = self.get_item_map()
        if item_name not in item_map:
            return
        spec = item_map[item_name]
        req_cheese = spec["cheese_g"]
        cart_cheese = sum(self.get_item_map().get(i["name"], {"cheese_g": 0})["cheese_g"] for i in self.cart)
        if self.cheese_stock - (cart_cheese + req_cheese) < 0:
            show_alert("Low Cheese Stock", "Is item ke liye kaafi cheese stock maujood nahi hai.")
            return
        self.cart.append({
            "name": item_name,
            "price": spec["price"],
            "cost": spec.get("cost", 0.0),
            "cheese_g": req_cheese,
        })
        self.refresh_cart_ui()

    def remove_last_item(self, *_):
        if self.cart:
            self.cart.pop()
            self.refresh_cart_ui()

    def clear_cart(self, *_):
        self.cart = []
        self.refresh_cart_ui()

    def refresh_cart_ui(self):
        if not self.cart:
            self.cart_box.text = "Cart empty hai."
            self.lbl_total.text = "Total: 0 PKR"
            return
        lines = []
        total = 0.0
        for idx, it in enumerate(self.cart, 1):
            lines.append(f"{idx}. {it['name']} - {it['price']:.0f} PKR")
            total += it["price"]
        self.cart_box.text = "\n".join(lines)
        self.lbl_total.text = f"Total: {total:.0f} PKR"

    def start_checkout(self, *_):
        if not self.cart:
            show_alert("Empty Cart", "Checkout se pehle cart mein items add karein.")
            return

        def _after_code(entered):
            if entered != CHECKOUT_PRINT_CODE:
                show_alert("Invalid Code", "Galat code! Print aur checkout ke liye '00' daalein.")
                return
            self.complete_order_and_print()

        ask_code_popup(
            "Checkout Print Code",
            "Print aur checkout ke liye code '00' daalein:",
            password_mode=False,
            on_submit=_after_code,
        )

    def complete_order_and_print(self):
        total_amount = 0.0
        total_cost = 0.0
        total_cheese = 0.0
        item_lines = ""
        summary = []

        for idx, item in enumerate(self.cart, 1):
            name = item["name"]
            price = item["price"]
            cost = item.get("cost", 0.0)
            cheese = item["cheese_g"]
            total_amount += price
            total_cost += cost
            total_cheese += cheese
            if name in self.pizza_counts:
                self.pizza_counts[name] += 1
            item_lines += f"{idx}. {name} - {price:.0f} PKR\n"
            summary.append(f"{name} ({price:.0f})")

        profit = total_amount - total_cost
        self.cheese_stock -= total_cheese
        self.used_today += total_cheese
        self.daily_total_orders += 1
        self.daily_total_sales += total_amount
        self.persist_state()

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_sale_to_csv(now, self.active_user, "; ".join(summary), total_amount, total_cost, profit, total_cheese)

        receipt = (
            "====================================\n"
            "            HABIBI BITE             \n"
            f"  {SHOP_ADDRESS}  \n"
            "====================================\n"
            f"Cashier : {self.active_user}\n"
            f"Date    : {now}\n"
            "------------------------------------\n"
            f"{item_lines}"
            "------------------------------------\n"
            f"TOTAL   : {total_amount:.0f} PKR\n"
            "====================================\n"
            f"     {WHATSAPP_FOOTER_SCREEN}     \n"
            f"   {THANK_YOU_MSG}   \n"
            "===================================="
        )

        self.cart = []
        self.refresh_cart_ui()

        if self.printer_cfg.get("auto_print", "1") == "1":
            ok, msg = send_to_printer(receipt, self.printer_cfg)
            self.open_full_receipt_window(receipt, status_msg=msg, print_ok=ok)
        else:
            self.open_full_receipt_window(receipt, print_ok=True)

    def open_full_receipt_window(self, receipt_text, status_msg="", print_ok=True):
        self.clear_widgets()
        self.add_widget(self._make_full_window_header("RECEIPT WINDOW", back_callback=self.build_main_pos))

        body = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        _apply_box_style(body, SURFACE_CARD, BORDER_SUBTLE, radius_dp=10)

        # Print connect/success hone par oopar status text nahi aayega;
        # sirf tab dikhega jab print fail ho.
        if status_msg and not print_ok:
            display_txt = f"{status_msg}\n\n{receipt_text}"
        else:
            display_txt = receipt_text

        body.add_widget(TextInput(
            text=display_txt,
            readonly=True,
            foreground_color=TEXT_PRIMARY,
            background_normal="",
            background_color=SURFACE_ELEVATED,
            padding=[dp(10), dp(10)],
        ))

        btn_reprint = make_pro_button("Print Again", bg_color=ACCENT_GREEN, height_dp=46, font_size_dp=13)
        btn_reprint.bind(on_release=lambda *_: show_alert("Print Status", send_to_printer(receipt_text, self.printer_cfg)[1]))
        body.add_widget(btn_reprint)
        self.add_widget(body)

    def open_settings_gate(self, *_):
        def _check(entered):
            if entered != SETTINGS_PASSCODE:
                show_alert("Wrong Password", "Settings ke liye password '4008' daalein.")
                return
            self.open_settings_screen()

        ask_code_popup("Settings Password", "Settings open karne ke liye password daalein:", password_mode=True, on_submit=_check)

    def open_settings_screen(self):
        self.clear_widgets()
        self.add_widget(self._make_full_window_header("SETTINGS", back_callback=self.build_main_pos))

        scroll = ScrollView()
        inner = BoxLayout(orientation="vertical", padding=dp(6), spacing=dp(8), size_hint_y=None)
        inner.bind(minimum_height=inner.setter("height"))

        grid = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(116))
        b_menu = make_pro_button("Menu & Price", bg_color=ACCENT_GREEN, height_dp=52, font_size_dp=13)
        b_menu.bind(on_release=self.open_menu_editor)
        b_prn = make_pro_button("Printer Setup", bg_color=ACCENT_BLUE, height_dp=52, font_size_dp=13)
        b_prn.bind(on_release=self.open_printer_editor)
        b_prof = make_pro_button("Sales & Profit", bg_color=ACCENT_TEAL, height_dp=52, font_size_dp=13)
        b_prof.bind(on_release=self.open_profit_report)
        b_eod = make_pro_button("EOD Report", bg_color=ACCENT_AMBER, height_dp=52, font_size_dp=13)
        b_eod.bind(on_release=self.run_eod_report)
        grid.add_widget(b_menu)
        grid.add_widget(b_prn)
        grid.add_widget(b_prof)
        grid.add_widget(b_eod)
        inner.add_widget(grid)

        info_card = BoxLayout(padding=dp(8), size_hint_y=None, height=dp(44))
        _apply_box_style(info_card, SURFACE_CARD, BORDER_SUBTLE, radius_dp=10)
        info_card.add_widget(Label(
            text=f"Cheese: {self.cheese_stock:.0f}g ({self.cheese_stock/1000:.2f}kg)  |  Sales: {self.daily_total_sales:.0f} PKR",
            color=(0.29, 0.87, 0.50, 1),
            bold=True,
            font_size=dp(12),
        ))
        inner.add_widget(info_card)

        add_box = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        self.ent_add_cheese = make_pro_input(hint_text="Add cheese (grams)", input_filter="int", height_dp=44)
        btn_add_c = make_pro_button("Add Cheese", bg_color=ACCENT_BLUE, height_dp=44, font_size_dp=13)
        btn_add_c.size_hint_x = None
        btn_add_c.width = dp(125)
        btn_add_c.bind(on_release=self.add_cheese_stock)
        add_box.add_widget(self.ent_add_cheese)
        add_box.add_widget(btn_add_c)
        inner.add_widget(add_box)

        scroll.add_widget(inner)
        self.add_widget(scroll)

    def add_cheese_stock(self, *_):
        raw = self.ent_add_cheese.text.strip()
        if not raw or float(raw) <= 0:
            show_alert("Error", "Grams mein durust value likhein.")
            return
        added = float(raw)
        self.cheese_stock += added
        self.added_today += added
        self.persist_state()
        log_stock_to_csv(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ADD_STOCK", self.active_user, f"Added {added:.0f}g Cheese", self.cheese_stock)
        self.ent_add_cheese.text = ""
        show_alert("Stock Updated", f"{added:.0f}g cheese stock mein add ho gayi.")
        self.open_settings_screen()

    def open_menu_editor(self, *_):
        self.clear_widgets()
        self.add_widget(self._make_full_window_header("MENU MANAGER", back_callback=self.open_settings_screen))

        body = BoxLayout(orientation="vertical", padding=dp(6), spacing=dp(8))
        ent_name = make_pro_input(hint_text="Item Name (e.g. Fajita Pizza)", height_dp=42)
        row_vals = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        ent_price = make_pro_input(hint_text="Price", input_filter="float", height_dp=42)
        ent_cost = make_pro_input(hint_text="Cost", input_filter="float", height_dp=42)
        ent_cheese = make_pro_input(hint_text="Cheese(g)", input_filter="float", height_dp=42)
        row_vals.add_widget(ent_price)
        row_vals.add_widget(ent_cost)
        row_vals.add_widget(ent_cheese)

        btn_add = make_pro_button("+ Add Item", bg_color=ACCENT_BLUE, height_dp=44, font_size_dp=13)

        def _add_item(*_):
            nm = ent_name.text.strip()
            if not nm or not ent_price.text.strip():
                show_alert("Error", "Item ka naam aur price likhein.")
                return
            p = float(ent_price.text.strip())
            c = float(ent_cost.text.strip() or 0)
            ch = float(ent_cheese.text.strip() or 0)
            self.menu_items.append({"name": nm, "price": p, "cost": c, "cheese_g": ch})
            save_menu_items(self.menu_items)
            show_alert("Saved", f"'{nm}' menu mein add ho gaya.")
            self.open_menu_editor()

        btn_add.bind(on_release=_add_item)
        body.add_widget(ent_name)
        body.add_widget(row_vals)
        body.add_widget(btn_add)

        menu_list_txt = "\n".join(
            f"{i+1}. {m['name']} | Price: {m['price']:.0f} | Cost: {m.get('cost',0):.0f} | Cheese: {m['cheese_g']:.0f}g"
            for i, m in enumerate(self.menu_items)
        )
        body.add_widget(TextInput(
            text=menu_list_txt,
            readonly=True,
            foreground_color=TEXT_PRIMARY,
            background_normal="",
            background_color=SURFACE_CARD,
            padding=[dp(10), dp(10)],
        ))
        self.add_widget(body)

    def open_printer_editor(self, *_):
        self.clear_widgets()
        self.add_widget(self._make_full_window_header("PRINTER SETUP", back_callback=self.open_settings_screen))

        scroll = ScrollView()
        body = BoxLayout(orientation="vertical", padding=dp(6), spacing=dp(8), size_hint_y=None)
        body.bind(minimum_height=body.setter("height"))

        body.add_widget(Label(text="Mode (BLUETOOTH / WIFI / USB / SYSTEM):", color=TEXT_MUTED, font_size=dp(12), size_hint_y=None, height=dp(22)))
        ent_mode = make_pro_input(text=self.printer_cfg.get("mode", "BLUETOOTH"), height_dp=42)
        body.add_widget(ent_mode)

        body.add_widget(Label(text="Bluetooth MAC (e.g. 66:22:11:AA:BB:CC):", color=TEXT_MUTED, font_size=dp(12), size_hint_y=None, height=dp(22)))
        ent_mac = make_pro_input(text=self.printer_cfg.get("bt_mac", ""), height_dp=42)
        body.add_widget(ent_mac)

        body.add_widget(Label(text="Wi-Fi IP & Port:", color=TEXT_MUTED, font_size=dp(12), size_hint_y=None, height=dp(22)))
        wifi_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        ent_ip = make_pro_input(text=self.printer_cfg.get("wifi_ip", "192.168.1.100"), height_dp=42)
        ent_port = make_pro_input(text=self.printer_cfg.get("wifi_port", "9100"), height_dp=42)
        ent_port.size_hint_x = 0.35
        wifi_row.add_widget(ent_ip)
        wifi_row.add_widget(ent_port)
        body.add_widget(wifi_row)

        auto_row = BoxLayout(size_hint_y=None, height=dp(38))
        chk_auto = CheckBox(active=self.printer_cfg.get("auto_print", "1") == "1", size_hint_x=None, width=dp(42))
        auto_row.add_widget(chk_auto)
        auto_row.add_widget(Label(text="Checkout par auto print karein", color=TEXT_PRIMARY, font_size=dp(13)))
        body.add_widget(auto_row)

        def _collect():
            return {
                "mode": ent_mode.text.strip().upper() or "BLUETOOTH",
                "bt_mac": ent_mac.text.strip().upper(),
                "wifi_ip": ent_ip.text.strip(),
                "wifi_port": ent_port.text.strip() or "9100",
                "usb_path": self.printer_cfg.get("usb_path", "/dev/usb/lp0"),
                "auto_print": "1" if chk_auto.active else "0",
            }

        def _save(*_):
            self.printer_cfg = _collect()
            save_printer_config(self.printer_cfg)
            show_alert("Saved", "Printer settings save ho gayi hain.")

        def _test(*_):
            cfg = _collect()
            sample = (
                "====================================\n"
                "        HABIBI BITE TEST PRINT      \n"
                f"  {SHOP_ADDRESS}  \n"
                "====================================\n"
                f"Mode : {cfg['mode']}\n"
                f"Time : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                "------------------------------------\n"
                f"     {WHATSAPP_FOOTER_SCREEN}     \n"
                f"   {THANK_YOU_MSG}   \n"
                "===================================="
            )
            ok, msg = send_to_printer(sample, cfg)
            show_alert("Test Print", msg)

        btns = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        b_test = make_pro_button("Test Print", bg_color=ACCENT_AMBER, height_dp=46, font_size_dp=13)
        b_test.bind(on_release=_test)
        b_save = make_pro_button("Save Settings", bg_color=ACCENT_GREEN, height_dp=46, font_size_dp=13)
        b_save.bind(on_release=_save)
        btns.add_widget(b_test)
        btns.add_widget(b_save)
        body.add_widget(btns)

        scroll.add_widget(body)
        self.add_widget(scroll)

    def open_profit_report(self, *_):
        self.clear_widgets()
        self.add_widget(self._make_full_window_header("SALES & PROFIT", back_callback=self.open_settings_screen))

        total_orders = 0
        total_sales = 0.0
        total_cost = 0.0
        total_profit = 0.0
        total_cheese = 0.0
        if os.path.exists(SALES_CSV):
            with open(SALES_CSV, "r", newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    s = float(r.get("total_pkr", 0) or 0)
                    c = float(r.get("cost_pkr", 0) or 0)
                    p = float(r.get("profit_pkr") or (s - c))
                    ch = float(r.get("cheese_used_g", 0) or 0)
                    total_orders += 1
                    total_sales += s
                    total_cost += c
                    total_profit += p
                    total_cheese += ch

        txt = (
            f"Orders : {total_orders}\n"
            f"Sales  : {total_sales:,.0f} PKR\n"
            f"Cost   : {total_cost:,.0f} PKR\n"
            f"Profit : {total_profit:,.0f} PKR\n"
            f"Cheese : {total_cheese:,.0f} g"
        )
        body = BoxLayout(orientation="vertical", padding=dp(8))
        body.add_widget(TextInput(
            text=txt,
            readonly=True,
            font_size=dp(15),
            foreground_color=TEXT_PRIMARY,
            background_normal="",
            background_color=SURFACE_CARD,
            padding=[dp(12), dp(12)],
        ))
        self.add_widget(body)

    def run_eod_report(self, *_):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        eod_txt = (
            f"Date   : {datetime.now().strftime('%Y-%m-%d')}\n"
            f"Orders : {self.daily_total_orders}\n"
            f"Sales  : {self.daily_total_sales:,.0f} PKR\n"
            f"Added  : {self.added_today:.0f}g | Used: {self.used_today:.0f}g\n"
            f"Stock  : {self.cheese_stock:.0f}g"
        )
        log_stock_to_csv(now_str, "EOD_REPORT", self.active_user, eod_txt.replace("\n", " | "), self.cheese_stock)
        self.daily_total_orders = 0
        self.daily_total_sales = 0.0
        self.added_today = 0.0
        self.used_today = 0.0
        self.pizza_counts = {"Small": 0, "Medium": 0, "Large": 0}
        self.persist_state()

        self.clear_widgets()
        self.add_widget(self._make_full_window_header("EOD REPORT", back_callback=self.open_settings_screen))
        body = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        body.add_widget(TextInput(
            text=eod_txt,
            readonly=True,
            font_size=dp(15),
            foreground_color=TEXT_PRIMARY,
            background_normal="",
            background_color=SURFACE_CARD,
            padding=[dp(12), dp(12)],
        ))
        btn_print = make_pro_button("Print EOD Report", bg_color=ACCENT_AMBER, height_dp=46, font_size_dp=13)
        btn_print.bind(on_release=lambda *_: show_alert("Print Status", send_to_printer(eod_txt, self.printer_cfg)[1]))
        body.add_widget(btn_print)
        self.add_widget(body)


class HabibiBiteApp(App):
    def build(self):
        self.title = "Habibi Bite POS"
        return RootContainer()


if __name__ == "__main__":
    HabibiBiteApp().run()
