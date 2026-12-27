import json, ssl, urllib.request
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button

MANIFEST_URL = "https://raw.githubusercontent.com/white463/varrp-launcher/main/manifest.json"
GAME_PACKAGE = "ru.criminalrussia.mobile"  # замени на пакет твоей игры, когда узнаешь

class LauncherApp(App):
    def build(self):
        box = BoxLayout(orientation="vertical", padding=30, spacing=30)
        self.status = Label(text="VarRP Launcher", font_size=22)
        btn = Button(text="Играть", size_hint=(1, 0.3), font_size=24)
        btn.bind(on_press=self.play)
        box.add_widget(self.status)
        box.add_widget(btn)
        return box

    def play(self, *args):
        try:
            ctx = ssl.create_default_context()
            with urllib.request.urlopen(MANIFEST_URL, context=ctx, timeout=10) as r:
                data = json.loads(r.read().decode())
            self.status.text = "Сервер доступен!\nФайлов в сборке: %s" % len(data.get("files", []))
            self.launch_game()
        except Exception as e:
            self.status.text = "Нет связи с сервером:\n%s" % e

    def launch_game(self):
        from jnius import autoclass
        Intent = autoclass("android.content.Intent")
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mCurrentActivity
        intent = activity.getPackageManager().getLaunchIntentForPackage(GAME_PACKAGE)
        if intent:
            activity.startActivity(intent)
        else:
            self.status.text = "Игра не найдена на устройстве"

LauncherApp().run()
