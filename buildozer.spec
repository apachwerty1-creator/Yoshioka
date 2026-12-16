[app]
title = Yoshioka
package.name = yoshioka
package.domain = org.yoshioka
source.dir = .
source.include_exts = py,png,jpg,jpeg
source.exclude_dirs = .github
version = 0.7
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0,pyjnius,android,openssl,certifi
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,QUERY_ALL_PACKAGES
android.api = 33
android.minapi = 24
android.build_tools = 34.0.0
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
