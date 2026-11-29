import os
import threading
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

IMPORT_ERROR = None
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    from yoshioka_core import Yoshioka, APP_NAME, VERSION
    from yoshioka_android import AndroidPlatform
except Exception:
    IMPORT_ERROR = traceback.format_exc()
    APP_NAME = "Ёсиока"
    VERSION = "?"


def error_screen(text):
    scroll = ScrollView()
    label = Label(
        text="ОШИБКА ЗАПУСКА:\n\n" + text,
        size_hint_y=None, halign="left", valign="top", font_size="12sp",
    )
    label.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
    label.bind(texture_size=lambda i, s: setattr(i, "height", s[1]))
    scroll.add_widget(label)
    return scroll


class YoshiokaApp(App):
    title = "Yoshioka"

    def build(self):
        if IMPORT_ERROR:
            return error_screen(IMPORT_ERROR)
        try:
            return self.build_ui()
        except Exception:
            return error_screen(traceback.format_exc())

    def build_ui(self):
        Window.softinput_mode = "below_target"
        self.platform = AndroidPlatform(self.user_data_dir)
        self.bot = Yoshioka(self.platform)

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))

        self.scroll = ScrollView()
        self.chat = Label(
            text="", size_hint_y=None, halign="left", valign="top",
            font_size="16sp",
        )
        self.chat.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        self.chat.bind(texture_size=lambda i, s: setattr(i, "height", s[1]))
        self.scroll.add_widget(self.chat)

        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.input = TextInput(multiline=False, hint_text="Напиши Ёсиоке...")
        self.input.bind(on_text_validate=self.on_send)
        button = Button(text="OK", size_hint_x=None, width=dp(80))
        button.bind(on_release=self.on_send)
        row.add_widget(self.input)
        row.add_widget(button)

        root.add_widget(self.scroll)
        root.add_widget(row)

        hello = f"Привет! Я {APP_NAME} v{VERSION}."
        if not self.platform.get_api_key():
            hello += " Чтобы работал Gemini, напиши: ключ ТВОЙ_КЛЮЧ"
        self.add(APP_NAME, hello)
        return root

    def add(self, who, text):
        self.chat.text += f"{who}: {text}\n\n"
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", 0), 0.1)

    def on_send(self, *args):
        text = self.input.text.strip()
        self.input.text = ""
        Clock.schedule_once(lambda dt: setattr(self.input, "focus", True), 0.1)
        if not text:
            return

        # ключ Gemini вводится прямо в приложении и в чате не показывается
        if text.lower().startswith("ключ "):
            self.platform.save_api_key(text[5:].strip())
            self.add("Ты", "ключ ***")
            self.add(APP_NAME, "Ключ сохранён.")
            return

        self.add("Ты", text)
        threading.Thread(target=self.work, args=(text,), daemon=True).start()

    def work(self, text):
        try:
            answer, should_exit = self.bot.handle(text)
        except Exception:
            answer, should_exit = "Ошибка: " + traceback.format_exc()[-400:], False
        Clock.schedule_once(lambda dt: self.show(answer, should_exit))

    def show(self, answer, should_exit):
        self.add(APP_NAME, answer)
        if self.bot.voice_enabled:
            self.platform.speak(answer)
        if should_exit:
            Clock.schedule_once(lambda dt: self.stop(), 1)


if __name__ == "__main__":
    YoshiokaApp().run()
