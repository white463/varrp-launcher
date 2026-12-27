# -*- coding: utf-8 -*-
# Лаунчер Var RP. Сборка: push в GitHub -> Actions -> скачать APK/EXE.
import json, os, re, subprocess, sys, threading

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.textinput import TextInput
from kivy.utils import platform

import updater

# RES_DIR: файлы внутри сборки. APP_DIR: папка, где лежит EXE или main.py.
RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else RES_DIR
NICK_RE = re.compile(r"^[A-Za-z0-9_\[\]().$@=]{3,20}$")


def load_config():
    # config.json рядом с EXE важнее встроенного
    for folder in (APP_DIR, RES_DIR):
        path = os.path.join(folder, "config.json")
        if os.path.isfile(path):
            with open(path, encoding="utf-8-sig") as f:
                return json.load(f)
    raise FileNotFoundError("config.json")


CFG = load_config()
BASE_URL = "http://%s:%s" % (CFG["server_ip"], CFG["server_port"])
GAME_IP = CFG.get("game_ip", CFG["server_ip"])
GAME_PORT = CFG.get("game_port", 7777)


class LauncherApp(App):
    title = "Var RP Launcher"

    def build(self):
        Window.clearcolor = (0.05, 0.05, 0.07, 1)
        Window.softinput_mode = "below_target"
        root = FloatLayout()
        bg = os.path.join(RES_DIR, CFG.get("background", "bg.jpg"))
        if os.path.isfile(bg):
            root.add_widget(Image(source=bg, fit_mode="cover", opacity=0.35))

        base = APP_DIR if platform != "android" else self.user_data_dir
        self.game_dir = os.path.join(base, CFG.get("game_dir", "game"))
        self.nick_file = os.path.join(self.user_data_dir, "nick.txt")

        box = BoxLayout(orientation="vertical", spacing=dp(12), size_hint=(0.82, None),
                        height=dp(340), pos_hint={"center_x": 0.5, "center_y": 0.55})
        box.add_widget(Label(text="VAR [color=ff4d4d]RP[/color]", markup=True,
                             font_size="44sp", bold=True))
        self.nick = TextInput(multiline=False, hint_text="Ник, например Ivan_Petrov",
                              text=self.load_nick(), size_hint_y=None, height=dp(48),
                              font_size="18sp", padding=(dp(12), dp(12)),
                              background_color=(0.13, 0.13, 0.16, 1),
                              foreground_color=(1, 1, 1, 1), cursor_color=(1, 1, 1, 1))
        self.status = Label(text="Нажмите «Играть»", font_size="15sp",
                            halign="center", valign="middle",
                            size_hint_y=None, height=dp(70))
        self.status.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.bar = ProgressBar(max=1.0, size_hint_y=None, height=dp(16))
        self.play = Button(text="ИГРАТЬ", font_size="20sp", bold=True,
                           size_hint_y=None, height=dp(56), background_normal="",
                           background_color=(0.75, 0.16, 0.18, 1))
        self.play.bind(on_release=self.on_play)
        for widget in (self.nick, self.status, self.bar, self.play):
            box.add_widget(widget)
        root.add_widget(box)
        return root

    def load_nick(self):
        try:
            with open(self.nick_file, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return ""

    def ui(self, status=None, progress=None, locked=None):
        def apply(dt):
            if status is not None:
                self.status.text = status
            if progress is not None:
                self.bar.value = progress
            if locked is not None:
                self.play.disabled = locked
        Clock.schedule_once(apply, 0)

    def on_play(self, *args):
        nick = self.nick.text.strip()
        if not NICK_RE.match(nick):
            self.status.text = "Ник: 3-20 символов, латиница, цифры и _"
            return
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self.nick_file, "w", encoding="utf-8") as f:
                f.write(nick)
        except OSError:
            pass
        self.play.disabled = True
        self.status.text = "Проверка обновлений..."
        threading.Thread(target=self.worker, args=(nick,), daemon=True).start()

    def worker(self, nick):
        try:
            updater.update(BASE_URL, self.game_dir, lambda p, name: self.ui(
                "Проверка файлов... %d%%\n%s" % (p * 100, name), p))
            Clock.schedule_once(lambda dt: self.launch(nick), 0)
        except updater.UpdateError as e:
            self.ui(str(e))
        except Exception as e:
            self.ui("Непредвиденная ошибка: %s" % e)
        finally:
            self.ui(locked=False)

    def launch(self, nick):
        try:
            if platform == "win":
                self.launch_windows(nick)
            elif platform == "android":
                self.launch_android()
            else:
                self.status.text = "Файлы обновлены. Запуск игры есть только на Windows и Android."
        except Exception as e:
            self.status.text = "Не удалось запустить игру: %s" % e

    def launch_windows(self, nick):
        import winreg
        exe = os.path.join(self.game_dir, "samp.exe")
        if not os.path.isfile(exe):
            self.status.text = "Не найден samp.exe в папке:\n%s" % self.game_dir
            return
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\SAMP") as key:
            winreg.SetValueEx(key, "PlayerName", 0, winreg.REG_SZ, nick)
        subprocess.Popen([exe, "%s:%s" % (GAME_IP, GAME_PORT)], cwd=self.game_dir)
        self.status.text = "Игра запущена"

    def launch_android(self):
        package = CFG.get("android_package", "")
        if not package:
            self.status.text = "Не указан android_package в config.json (пакет мобильного клиента)."
            return
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        intent = activity.getPackageManager().getLaunchIntentForPackage(package)
        if intent is None:
            self.status.text = "Клиент игры не установлен:\n%s" % package
            return
        activity.startActivity(intent)
        self.status.text = "Открываю игру. Сервер: %s:%s" % (GAME_IP, GAME_PORT)


if __name__ == "__main__":
    LauncherApp().run()
