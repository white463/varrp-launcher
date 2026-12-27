# -*- mode: python -*-
import os
from kivy_deps import sdl2, glew

datas = [(f, ".") for f in ("config.json", "bg.jpg") if os.path.exists(f)]
a = Analysis(["main.py"], datas=datas, hiddenimports=["updater"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas,
          *[Tree(p) for p in (sdl2.dep_bins + glew.dep_bins)],
          name="VarRPLauncher", console=False)
