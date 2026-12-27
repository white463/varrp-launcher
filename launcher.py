# -*- coding: utf-8 -*-
"""
Var RP Launcher — лаунчер для SA-MP / CRMP сервера.
Что делает:
  1. Скачивает manifest.json (список файлов сборки с контрольными суммами).
  2. Сверяет файлы в папке игры и докачивает только изменённые.
  3. Показывает онлайн сервера и запускает игру с подключением к серверу.
"""

import hashlib
import json
import os
import socket
import struct
import subprocess
import threading
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# ==================== НАСТРОЙКИ (правь здесь) ====================
SERVER_IP = "185.97.255.42"       # IP твоего сервера
SERVER_PORT = 7785                # порт из server.cfg
MANIFEST_URL = "https://auth.worldhosts.fun/server/12a123e5/files/manifest.json"
GAME_EXE = "samp.exe"             # имя exe клиента у игрока
# ================================================================

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "launcher_config.json")

BG = "#12131c"
PANEL = "#1b1d2b"
ACCENT = "#7b5cff"
FG = "#e8e8f0"
MUTED = "#9a9ab0"


def file_hash(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def query_server(ip, port, timeout=2.0):
    """Возвращает (игроков, макс. игроков) или None, если сервер недоступен."""
    try:
        packet = b"SAMP"
        packet += bytes(int(o) for o in ip.split("."))
        packet += struct.pack("<H", port)
        packet += b"i"
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.sendto(packet, (ip, port))
        data = sock.recv(4096)
        sock.close()
        if len(data) < 16 or not data.startswith(b"SAMP"):
            return None
        players = struct.unpack("<H", data[12:14])[0]
        max_players = struct.unpack("<H", data[14:16])[0]
        return players, max_players
    except Exception:
        return None


def sync_files(gta_path, manifest, progress_cb, log_cb, stop_flag):
    """Сверяет локальные файлы с манифестом и докачивает изменённые."""
    files = manifest.get("files", [])
    base_url = (manifest.get("base_url") or "").rstrip("/") + "/"
    done = 0
    for entry in files:
        if stop_flag["stop"]:
            return False
        rel = entry["path"].replace("\\", "/")
        dest = os.path.join(gta_path, *rel.split("/"))
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
        except OSError:
            log_cb("Не удалось создать папку: " + rel)
            continue
        if os.path.exists(dest) and file_hash(dest) == entry.get("hash"):
            done += 1
            progress_cb(done, len(files), rel, 0, 0)
            continue
        url = base_url + urllib.parse.quote(rel)
        log_cb("Скачиваю: " + rel)
        tmp = dest + ".part"
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "VarRPLauncher/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                total = entry.get("size") or int(r.headers.get("Content-Length") or 0)
                got = 0
                with open(tmp, "wb") as out:
                    while True:
                        chunk = r.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        got += len(chunk)
                        progress_cb(done, len(files), rel, got, total)
            os.replace(tmp, dest)
        except Exception as e:
            log_cb("Ошибка при скачивании " + rel + ": " + str(e))
            if os.path.exists(tmp):
                os.remove(tmp)
            continue
        done += 1
        progress_cb(done, len(files), rel, 0, 0)
    return True


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Var RP")
        self.geometry("440x560")
        self.resizable(False, False)
        self.configure(bg=BG)
        self.gta_path = load_config().get("gta_path", "")
        self.syncing = False
        self.stop_flag = {"stop": False}
        self._build_ui()
        self.after(500, self.refresh_status)
        if not self.gta_path:
            self.after(300, self.ask_folder)

    def _build_ui(self):
        tk.Label(self, text="Var RP", font=("Segoe UI", 26, "bold"),
                 bg=BG, fg=ACCENT).pack(pady=(24, 2))
        tk.Label(self, text="Лаунчер проекта", font=("Segoe UI", 10),
                 bg=BG, fg=MUTED).pack()
        self.status_label = tk.Label(self, text="Проверка сервера...",
                                     font=("Segoe UI", 10),
                                     bg=BG, fg=MUTED)
        self.status_label.pack(pady=6)
        panel = tk.Frame(self, bg=PANEL)
        panel.pack(fill="both", expand=True, padx=20, pady=10)
        tk.Label(panel, text="Ник:", font=("Segoe UI", 10),
                 bg=PANEL, fg=FG).pack(anchor="w", padx=14, pady=(14, 2))
        self.nick_entry = tk.Entry(panel, font=("Segoe UI", 12),
                                   bg="#232539", fg=FG, insertbackground=FG,
                                   relief="flat")
        self.nick_entry.pack(fill="x", padx=14, pady=(0, 10), ipady=5)
        self.folder_label = tk.Label(panel, text="Папка игры: не выбрана",
                                     font=("Segoe UI", 9), bg=PANEL,
                                     fg=MUTED, wraplength=380, justify="left")
        self.folder_label.pack(anchor="w", padx=14)
        tk.Button(panel, text="Выбрать папку игры", font=("Segoe UI", 9),
                  bg="#232539", fg=FG, relief="flat", activebackground=ACCENT,
                  command=self.ask_folder).pack(anchor="w", padx=14, pady=(2, 8))
        self.progress = ttk.Progressbar(panel, mode="determinate")
        self.progress.pack(fill="x", padx=14, pady=6)
        self.file_label = tk.Label(panel, text="Готово к запуску",
                                   font=("Segoe UI", 9), bg=PANEL,
                                   fg=MUTED, wraplength=380, justify="left")
        self.file_label.pack(anchor="w", padx=14)
        self.log = tk.Text(panel, height=7, bg="#14151f", fg=MUTED,
                           font=("Consolas", 8), relief="flat", state="disabled")
        self.log.pack(fill="both", expand=True, padx=14, pady=(6, 14))
        self.play_button = tk.Button(self, text="ИГРАТЬ", font=("Segoe UI", 14, "bold"),
                                     bg=ACCENT, fg="white", relief="flat",
                                     activebackground="#9a7dff", activeforeground="white",
                                     command=self.play)
        self.play_button.pack(fill="x", padx=20, pady=(0, 4), ipady=6)
        tk.Button(self, text="Проверить обновления", font=("Segoe UI", 9),
                  bg=PANEL, fg=MUTED, relief="flat", activebackground=ACCENT,
                  command=self.check_updates).pack(pady=(0, 14))

    def log_line(self, text):
        def upd():
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.after(0, upd)

    def refresh_status(self):
        def work():
            result = query_server(SERVER_IP, SERVER_PORT)

            def upd():
                if result:
                    self.status_label.configure(
                        text="Сервер онлайн: {} игроков из {}".format(result[0], result[1]),
                        fg="#7dd87d")
                else:
                    self.status_label.configure(text="Сервер недоступен", fg="#e05c5c")
            self.after(0, upd)
        threading.Thread(target=work, daemon=True).start()
        self.after(15000, self.refresh_status)

    def ask_folder(self):
        path = filedialog.askdirectory(title="Выбери папку с GTA San Andreas")
        if not path:
            return
        self.gta_path = path
        cfg = load_config()
        cfg["gta_path"] = path
        save_config(cfg)
        self.folder_label.configure(text="Папка игры: " + path)
        self.check_updates()

    def check_updates(self):
        if self.syncing:
            return
        if not self.gta_path:
            self.ask_folder()
            return
        self.syncing = True
        self.stop_flag["stop"] = False
        self.play_button.configure(state="disabled", text="ОБНОВЛЕНИЕ...")
        threading.Thread(target=self._sync_worker, daemon=True).start()

    def _sync_worker(self):
        try:
            self.log_line("Загружаю манифест...")
            with urllib.request.urlopen(urllib.request.Request(
                    MANIFEST_URL, headers={"User-Agent": "VarRPLauncher/1.0"}),
                    timeout=30) as r:
                manifest = json.loads(r.read().decode("utf-8"))
            count = len(manifest.get("files", []))
            self.log_line("Файлов в сборке: {}".format(count))
            ok = sync_files(self.gta_path, manifest,
                            self._on_progress, self.log_line, self.stop_flag)
            if ok:
                self.log_line("Готово. Обновления установлены.")
        except Exception as e:
            self.log_line("Ошибка обновления: " + str(e))
        self.syncing = False

        def done():
            self.play_button.configure(state="normal", text="ИГРАТЬ")
            self.file_label.configure(text="Готово к запуску")
        self.after(0, done)

    def _on_progress(self, done, total, rel, got, total_bytes):
        def upd():
            if total:
                self.progress.configure(maximum=total, value=done)
            if got and total_bytes:
                percent = got * 100 // total_bytes
                self.file_label.configure(text="{} — {}%".format(rel, percent))
            elif rel:
                self.file_label.configure(text=rel)
        self.after(0, upd)

    def play(self):
        if self.syncing:
            return
        nick = self.nick_entry.get().strip()
        if not nick:
            messagebox.showwarning("Var RP", "Введи ник для входа на сервер.")
            return
        exe = os.path.join(self.gta_path, GAME_EXE)
        if not os.path.exists(exe):
            messagebox.showerror(
                "Var RP",
                "Не найден файл {} в папке игры.\n"
                "Проверь, что выбрана папка с GTA San Andreas.".format(GAME_EXE))
            return
        try:
            subprocess.Popen([exe, "-h", SERVER_IP, "-p", str(SERVER_PORT), "-n", nick],
                             cwd=self.gta_path)
        except Exception as e:
            messagebox.showerror("Var RP", "Не удалось запустить игру: " + str(e))


if __name__ == "__main__":
    Launcher().mainloop()
