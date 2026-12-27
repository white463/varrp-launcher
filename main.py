# -*- coding: utf-8 -*-
# Лаунчер Var RP. Сборка: push в GitHub -> Actions -> скачать APK/EXE.
import os, sys, json, socket, urllib.request, urllib.error, urllib.parse
import threading, subprocess

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.progressbar import ProgressBar
from kivy.uix.label import Label
from kivy.core.window import Window
from kivy.utils import platform

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE_DIR, "config.json"), encoding="utf-8") as f:
    CFG = json.load(f)

SERVER_IP = CFG["server_ip"]            # IP файлового сервера (там лежат файлы и version.json)
SERVER_PORT = CFG["server_port"]        # порт файлового сервера
GAME_IP = CFG.get("game_ip", SERVER_IP)
GAME_PORT = CFG.get("game_port", 7777)
GAME_DIR = os.path.join(BASE_DIR, CFG.get("game_dir", "game"))
BG = CFG.get("background", "bg.jpg")


class LauncherApp(App):
    title = "Var RP Launcher"

    def build(self):
        Window.clearcolor = (0.06, 0.06, 0.06, 1)
        root = FloatLayout()

        if os.path.exists(BG):
            try:
                from kivy.uix.image import Image
                root.add_widget(Image(source=BG, allow_stretch=True, keep_ratio=False,
                                      opacity=0.35))
            except Exception:
                pass

        box = BoxLayout(orientation="vertical", spacing=14,
                        size_hint=(0.82, None), pos_hint={"center_x": 0.5, "center_y": 0.62})
        box.height = 340

        self.title_lbl = Label(text="VAR RP", font_size="40sp", bold=True,
                               color=(1, 1, 1, 0.9), size_hint=(1, 0.18))
        self.nick = TextInput(multiline=False, hint_text="Ваш никнейм",
                              size_hint=(1, 0.22), font_size="18sp",
                              background_color=(0.12, 0.12, 0.12, 1),
                              foreground_color=(1, 1, 1, 1), cursor_color=(1, 1, 1, 1))
        self.status = Label(text="Нажмите «Играть»", font_size="15sp",
                            color=(0.85, 0.85, 0.85, 1), size_hint=(1, 0.16),
                            halign="center", valign="middle")
        self.status.bind(size=lambda w, s: setattr(w, "text_size", (w.width, None)))
        self.bar = ProgressBar(max=1.0, value=0, size_hint=(1, 0.1))

        self.play = Button(text="Играть", font_size="20sp", bold=True,
                           size_hint=(1, 0.28), background_normal="",
                           background_color=(0.2, 0.5, 0.25, 1))
        self.play.bind(on_release=self.on_play)

        box.add_widget(self.title_lbl)
        box.add_widget(self.nick)
        box.add_widget(self.status)
        box.add_widget(self.bar)
        box.add_widget(self.play)
        root.add_widget(box)
        return root

    # ---------- утилиты для потоков ----------
    def _set_status(self, text):
        Clock.schedule_once(lambda dt: setattr(self.status, "text", text), 0)

    def _set_progress(self, value):
        Clock.schedule_once(lambda dt: setattr(self.bar, "value", value), 0)

    def _lock_ui(self, locked):
        Clock.schedule_once(lambda dt: setattr(self.play, "disabled", locked), 0)

    # ---------- основной сценарий ----------
    def on_play(self, *args):
        self.play.disabled = True
        threading.Thread(target=self.worker, daemon=True).start()

    def worker(self):
        try:
            self.run_flow()
        except Exception as e:
            self._set_status("Непредвиденная ошибка: %s" % e)
        finally:
            self._lock_ui(False)

    def run_flow(self):
        self._set_status("Проверка связи с сервером...")
        files, err = self.fetch_version()
        if files is None:
            self._set_status(err)
            return

        self._set_status("Обновление файлов... (0%)")
        if not self.download_all(files):
            return

        self._set_status("Запускаю игру...")
        self.launch()

    def fetch_version(self):
        url = "http://%s:%s/version.json" % (SERVER_IP, SERVER_PORT)
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8"))
            files = data.get("files", {})
            return files, None
        except socket.gaierror:
            return None, ("Нет связи: адрес сервера не найден (ошибка DNS).\n"
                          "Проверьте server_ip в config.json.")
        except urllib.error.HTTPError as e:
            return None, "Сервер ответил ошибкой %s. Проверьте, что version.json лежит на сервере." % e.code
        except urllib.error.URLError as e:
            reason = getattr(e, "reason", None) or e
            return None, ("Нет связи с сервером %s:%s (%s).\n"
                          "Проверьте, что файловый сервер запущен и порт открыт."
                          % (SERVER_IP, SERVER_PORT, reason))
        except Exception as e:
            return None, "Ошибка соединения: %s" % e

    def download_all(self, files):
        total = sum(int(s) for s in files.values())
        done = 0
        os.makedirs(GAME_DIR, exist_ok=True)
        for rel, size in files.items():
            rel = rel.replace("\\", "/").lstrip("/")
            target = os.path.normpath(os.path.join(GAME_DIR, rel))
            if not target.startswith(os.path.abspath(GAME_DIR)):
                continue  # защита от выхода за папку игры
            os.makedirs(os.path.dirname(target) or GAME_DIR, exist_ok=True)
            if os.path.exists(target) and os.path.getsize(target) == int(size):
                done += int(size)
                self._set_progress(done / max(total, 1))
                continue
            url = "http://%s:%s/%s" % (SERVER_IP, SERVER_PORT, urllib.parse.quote(rel))
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    with open(target, "wb") as f:
                        while True:
                            chunk = r.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            done += len(chunk)
                            self._set_progress(done / max(total, 1))
                            self._set_status("Обновление файлов... (%d%%)"
                                             % int(done / max(total, 1) * 100))
            except Exception as e:
                self._set_status("Ошибка загрузки файла %s: %s" % (rel, e))
                return False
        self._set_progress(1.0)
        return True

    def launch(self):
        nick = self.nick.text.strip() or "Player"
        if platform == "win":
            cmd = CFG.get("launch_win", 'gta_sa.exe -c -h {game_ip} -p {game_port} -n {nick}')
            try:
                subprocess.Popen(cmd.format(nick=nick, game_ip=GAME_IP, game_port=GAME_PORT),
                                 shell=True, cwd=GAME_DIR)
                self._set_status("Игра запущена")
            except Exception as e:
                self._set_status("Не удалось запустить игру: %s" % e)
        else:
            # Android: пробуем открыть игровую активность, затем am start как запасной путь
            scheme = CFG.get("android_scheme", "samp")
            launched = False
            try:
                from jnius import autoclass
                Intent = autoclass("android.content.Intent")
                Uri = autoclass("android.net.Uri")
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                intent = Intent(Intent.ACTION_VIEW)
                intent.setData(Uri.parse("%s://%s:%s" % (scheme, GAME_IP, GAME_PORT)))
                intent.setPackage(CFG.get("android_package", ""))
                activity = PythonActivity.mActivity
                activity.startActivity(intent)
                launched = True
            except Exception:
                pass
            if not launched:
                cmd = CFG.get("launch_android", "am start -a android.intent.action.VIEW -d {scheme}://{game_ip}:{game_port}")
                try:
                    subprocess.Popen(cmd.format(nick=nick, game_ip=GAME_IP,
                                                game_port=GAME_PORT, scheme=scheme),
                                     shell=True)
                    launched = True
                except Exception as e:
                    self._set_status("Не удалось запустить игру: %s" % e)
            if launched:
                self._set_status("Открываю игру. Выберите сервер: %s:%s" % (GAME_IP, GAME_PORT))


if __name__ == "__main__":
    LauncherApp().run()
