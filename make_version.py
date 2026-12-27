# -*- coding: utf-8 -*-
# Скрипт для сервера: собирает version.json по содержимому папки.
# Запуск: python3 make_version.py [папка с файлами]
import os, json, sys

folder = sys.argv[1] if len(sys.argv) > 1 else "."
files = {}
for root, dirs, names in os.walk(folder):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
    for name in names:
        if name in ("version.json", "make_version.py"):
            continue
        full = os.path.join(root, name)
        rel = os.path.relpath(full, folder).replace("\\", "/")
        files[rel] = os.path.getsize(full)

out = os.path.join(folder, "version.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump({"version": "1.0.0", "files": files}, f, ensure_ascii=False, indent=2)
print("Записан", out, "| файлов:", len(files))
