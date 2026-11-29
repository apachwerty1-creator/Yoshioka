
"""Android-версия платформы: замена yoshioka_termux.py."""
import os
import re

from jnius import autoclass
from android.runnable import run_on_ui_thread


class AndroidPlatform:
    key_hint = "Напиши в чате: ключ ТВОЙ_КЛЮЧ"

    def __init__(self, data_dir):
        self.memory_path = os.path.join(data_dir, "yoshioka_memory.json")
        self.key_path = os.path.join(data_dir, "gemini_key.txt")

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        self.activity = PythonActivity.mActivity

        self._tts = None
        self._tts_ready = False
        self._init_tts()

    @run_on_ui_thread
    def _init_tts(self):
        # озвучка необязательна: при любой ошибке приложение работает без неё
        try:
            from jnius import PythonJavaClass, java_method
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            outer = self

            class InitListener(PythonJavaClass):
                __javainterfaces__ = [
                    "android/speech/tts/TextToSpeech$OnInitListener"
                ]
                __javacontext__ = "app"

                @java_method("(I)V")
                def onInit(self, status):
                    if status == 0 and outer._tts is not None:
                        outer._tts.setLanguage(Locale("ru", "RU"))
                        outer._tts_ready = True

            self._listener = InitListener()
            self._tts = TextToSpeech(self.activity, self._listener)
        except Exception as error:
            print(f"Голос недоступен: {error}")

    def log(self, text):
        print(text)

    def get_api_key(self):
        try:
            with open(self.key_path, "r", encoding="utf-8") as f:
                return f.read().strip() or None
        except OSError:
            return None

    def save_api_key(self, key):
        with open(self.key_path, "w", encoding="utf-8") as f:
            f.write(key)

    def speak(self, text):
        if not self._tts_ready or self._tts is None:
            return
        clean = re.sub(r"[^\w\s.,!?:;()«»\"'-]", "", text)
        if not clean.strip():
            return
        try:
            self._tts.speak(clean, 0, None, "yoshioka")
        except Exception as error:
            print(f"Голос недоступен: {error}")

    def launch_app(self, package, activity=None):
        try:
            pm = self.activity.getPackageManager()
            intent = pm.getLaunchIntentForPackage(package)
            if intent is None:
                return False, f"Пакет {package} не найден"
            self.activity.startActivity(intent)
            return True, ""
        except Exception as error:
            return False, str(error)
