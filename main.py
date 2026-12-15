import os
import threading
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

# Палитра из акварельного портрета Ёсиоки
C = {
    'sky':      (0.84, 0.91, 0.95, 1),
    'paper':    (0.96, 0.94, 0.90, 1),
    'accent':   (0.88, 0.54, 0.24, 1),
    'green':    (0.50, 0.68, 0.56, 1),
    'ink':      (0.29, 0.25, 0.22, 1),
    'ink_soft': (0.54, 0.49, 0.44, 1),
    'bot':      (1.00, 0.99, 0.97, 1),
    'user':     (0.98, 0.90, 0.71, 1),
}

def asset_path(stem):
    """Ищет картинку рядом с main.py среди нескольких расширений.
    Так неважно, как именно назван файл: yoshioka.png, yoshioka.jpg
    или даже yoshioka.png.jpg — найдётся любой."""
    base = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        stem + '.png', stem + '.jpg', stem + '.jpeg',
        stem + '.PNG', stem + '.JPG', stem + '.png.jpg',
    ]
    for c in candidates:
        p = os.path.join(base, c)
        if os.path.exists(p):
            return p
    return stem + '.png'  # fallback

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
    label = Label(text="⚠ Ошибка:\n\n" + text, size_hint_y=None,
                  halign="left", valign="top", font_size="12sp",
                  color=C['ink'], padding=[dp(12), dp(12)])
    label.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
    label.bind(texture_size=lambda i, s: setattr(i, "height", s[1]))
    scroll.add_widget(label)
    return scroll

class Bubble(Label):
    def __init__(self, text, is_user=False, **kw):
        super().__init__(**kw)
        self.text = text
        self.size_hint_y = None
        self.size_hint_x = None
        self.halign = "right" if is_user else "left"
        self.valign = "middle"
        self.font_size = "14sp"
        self.color = C['ink']
        self.padding = [dp(12), dp(10)]
        with self.canvas.before:
            Color(*(C['user'] if is_user else C['bot']))
            self.bg = RoundedRectangle(pos=self.pos, size=self.size,
                                       radius=[dp(14)])
        self.bind(pos=lambda i, p: setattr(i.bg, 'pos', p))
        self.bind(size=lambda i, s: setattr(i.bg, 'size', s))
        self.bind(width=lambda i, w: setattr(i, "text_size", (w - dp(24), None)))
        self.bind(texture_size=lambda i, s: setattr(i, "height", s[1] + dp(20)))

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
        Window.clearcolor = C['sky']
        self.platform = AndroidPlatform(self.user_data_dir)
        self.bot = Yoshioka(self.platform)

        root = BoxLayout(orientation="vertical", padding=0, spacing=0)

        # Шапка
        header = BoxLayout(size_hint_y=None, height=dp(64),
                           padding=[dp(12), dp(8)], spacing=dp(10))
        with header.canvas.before:
            Color(*C['paper'])
            header.bg = RoundedRectangle(pos=header.pos, size=header.size,
                                          radius=[0, 0, dp(16), dp(16)])
        header.bind(pos=lambda i, p: setattr(i.bg, 'pos', p))
        header.bind(size=lambda i, s: setattr(i.bg, 'size', s))

        avatar = Image(source=asset_path('yoshioka'),
                       size_hint=(None, None), size=(dp(46), dp(46)),
                       allow_stretch=True, keep_ratio=True)
        with avatar.canvas.before:
            Color(1, 1, 1, 1)
            avatar.circle = RoundedRectangle(pos=avatar.pos, size=avatar.size,
                                             radius=[dp(23)])
        avatar.bind(pos=lambda i, p: setattr(i.circle, 'pos', p))
        avatar.bind(size=lambda i, s: setattr(i.circle, 'size', s))

        tbox = BoxLayout(orientation="vertical")
        tbox.add_widget(Label(text="Ёсиока", font_size="18sp", bold=True,
                              color=C['ink'], halign="left", valign="middle"))
        tbox.add_widget(Label(text=f"онлайн · v{VERSION}", font_size="11sp",
                              color=C['ink_soft'], halign="left", valign="middle"))
        header.add_widget(avatar)
        header.add_widget(tbox)

        # Чат
        self.scroll = ScrollView()
        self.chat_box = BoxLayout(orientation="vertical",
                                  padding=[dp(8), dp(10)], spacing=dp(6),
                                  size_hint_y=None)
        self.chat_box.bind(minimum_height=self.chat_box.setter('height'))
        self.scroll.add_widget(self.chat_box)

        # Ввод
        row = BoxLayout(size_hint_y=None, height=dp(56),
                        padding=[dp(8), dp(6)], spacing=dp(6))
        with row.canvas.before:
            Color(*C['paper'])
            row.bg = RoundedRectangle(pos=row.pos, size=row.size,
                                      radius=[dp(16), dp(16), 0, 0])
        row.bind(pos=lambda i, p: setattr(i.bg, 'pos', p))
        row.bind(size=lambda i, s: setattr(i.bg, 'size', s))

        self.input = TextInput(multiline=False, hint_text="Напиши Ёсиоке...",
                               font_size="14sp", background_color=C['paper'],
                               foreground_color=C['ink'], cursor_color=C['accent'],
                               hint_text_color=C['ink_soft'], padding=[dp(14), dp(10)])
        self.input.bind(on_text_validate=lambda *_: self.on_send())
        btn = Button(text="➤", font_size="22sp", bold=True,
                     size_hint=(None, None), size=(dp(44), dp(44)),
                     background_color=C['accent'], color=(1, 1, 1, 1))
        btn.bind(on_release=lambda *_: self.on_send())
        row.add_widget(self.input)
        row.add_widget(btn)

        root.add_widget(header)
        root.add_widget(self.scroll)
        root.add_widget(row)

        hello = f"Привет! Я Ёсиока v{VERSION} 🌼"
        if not self.platform.get_api_key():
            hello += "\n\n⚠ Нет ключа Gemini. Напиши: GEMINI твой_ключ"
        self.add(APP_NAME, hello, is_user=False)
        return root

    def add(self, who, text, is_user=False):
        bubble = Bubble(text, is_user=is_user)
        bubble.width = min(Window.width - dp(40), dp(420))
        line = BoxLayout(size_hint_y=None, padding=[dp(8), dp(4)])
        line.bind(minimum_height=line.setter('height'))
        spacer = Widget(size_hint_x=1)
        if is_user:
            line.add_widget(spacer); line.add_widget(bubble)
        else:
            line.add_widget(bubble); line.add_widget(spacer)
        self.chat_box.add_widget(line)
        Clock.schedule_once(lambda dt: self.scroll.scroll_to(line), 0.15)

    def on_send(self):
        text = self.input.text.strip()
        self.input.text = ""
        Clock.schedule_once(lambda dt: setattr(self.input, "focus", True), 0.1)
        if not text:
            return
        if text.upper().startswith("GEMINI"):
            key = text[6:].strip()
            if key:
                self.platform.save_api_key(key)
                self.add("Ёсиока", "Ключ сохранён ✓", is_user=False)
            return
        self.add("Ты", text, is_user=True)
        threading.Thread(target=self.work, args=(text,), daemon=True).start()

    def work(self, text):
        try:
            answer, exit_ = self.bot.handle(text)
        except Exception:
            answer, exit_ = "Ошибка: " + traceback.format_exc()[-400:], False
        Clock.schedule_once(lambda dt: self.show(answer, exit_))

    def show(self, answer, exit_):
        self.add(APP_NAME, answer, is_user=False)
        if self.bot.voice_enabled:
            try:
                self.platform.speak(answer)
            except Exception:
                pass
        if exit_:
            Clock.schedule_once(lambda dt: self.stop(), 1)

if __name__ == "__main__":
    YoshiokaApp().run()
