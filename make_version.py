# -*- coding: utf-8 -*-
# Запуск на сервере: python3 make_version.py [папка с файлами]
import json, os, sys
from updater import file_md5

folder = sys.argv[1] if len(sys.argv) > 1 else "."
skip = {"version.json", "make_version.py", "updater.py"}
files = {}
for root, dirs, names in os.walk(folder):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
    for name in names:
        if name in skip or name.endswith((".part", ".pyc")):
            continue
        full = os.path.join(root, name)
        rel = os.path.relpath(full, folder).replace("\\", "/")
        files[rel] = {"size": os.path.getsize(full), "md5": file_md5(full)}

out = os.path.join(folder, "version.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump({"files": files}, f, ensure_ascii=False, indent=2)
print("Записан", out, "| файлов:", len(files))
