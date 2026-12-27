[app]
title = Var RP Launcher
package.name = varrplauncher
package.domain = org.varrp
source.dir = .
source.include_exts = py,json,png,jpg,kv
version = 1.1
requirements = python3,kivy,pyjnius
android.permissions = INTERNET,QUERY_ALL_PACKAGES
android.accept_sdk_license = True
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
# не убирать: свежая версия p4a сейчас ломает сборку
p4a.branch = v2024.01.21
orientation = portrait

[buildozer]
log_level = 2
warn_on_root = 0
