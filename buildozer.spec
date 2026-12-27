[app]
title = VarRP Launcher
package.name = varrplauncher
package.domain = fun.worldhosts.varrp
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3,kivy
orientation = portrait
android.api = 31
android.archs = arm64-v8a
fullscreen = False

[buildozer]
log_level = 2
warn_on_root = 1
android.accept_sdk_license = True
android.permissions = INTERNET
