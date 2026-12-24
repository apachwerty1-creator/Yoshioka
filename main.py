# -*- coding: utf-8 -*-
"""
Ёсиока 0.8 — единый main.py
Ядро + Android-платформа + Kivy-интерфейс (акварельный UI с фоном-картинкой) + консоль.
"""

import json
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.request

try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CONTEXT = ssl.create_default_context()

APP_NAME = "Ёсиока"
VERSION = "0.8"
CREATOR_NAME = "Gojo Sonar"

GEMINI_MODEL = "gemini-flash-lite-latest"
API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

BASE_PROMPT = (
    "Ты — Ёсиока, ИИ-помощник. Отвечай по-русски, спокойно и понятно. "
    "Не утверждай, что выполнила действие, если оно не было выполнено. "
    "Если не знаешь ответа, честно скажи об этом."
)

APPS = {
    "майнкрафт": ("Minecraft", "com.mojang.minecraftpe"),
    "телеграм": ("Telegram", "org.telegram.messenger"),
    "телеграмм": ("Telegram", "org.telegram.messenger"),
    "ватсап": ("WhatsApp", "com.whatsapp"),
    "ютуб музыка": ("YouTube Music", "com.google.android.apps.youtube.music"),
    "ютуб": ("YouTube", "com.google.android.youtube"),
    "хром": ("Chrome", "com.android.chrome"),
    "гугл": ("Google", "com.google.android.googlequicksearchbox"),
    "джемини": ("Gemini", "com.google.android.apps.bard"),
    "почту": ("Gmail", "com.google.android.gm"),
    "почта": ("Gmail", "com.google.android.gm"),
    "карты": ("Google Maps", "com.google.android.apps.maps"),
    "фотки": ("Google Фото", "com.google.android.apps.photos"),
    "диск": ("Google Drive", "com.google.android.apps.docs"),
    "плей маркет": ("Play Store", "com.android.vending"),
    "настройки": ("Настройки", "com.android.settings"),
    "инстаграм": ("Instagram", "com.instagram.android"),
    "снапчат": ("Snapchat", "com.snapchat.android"),
    "фейсбук": ("Facebook", "com.facebook.katana"),
    "нетфликс": ("Netflix", "com.netflix.mediaclient"),
    "дискорд": ("Discord", "com.discord"),
    "стим": ("Steam", "com.valvesoftware.android.steam.community"),
    "дуолинго": ("Duolingo", "com.duolingo"),
    "термукс": ("Termux", "com.termux"),
    "пайдроид": ("Pydroid 3", "ru.iiec.pydroid3"),
    "клод": ("Claude", "com.anthropic.claude"),
    "грок": ("Grok", "ai.x.grok"),
    "чат джипити": ("ChatGPT", "com.openai.chatgpt"),
    "реплит": ("Replit", "com.replit.app"),
    "яндекс браузер": ("Яндекс Браузер", "com.yandex.browser"),
    "яндекс": ("Яндекс", "ru.yandex.searchplugin"),
    "капкат": ("CapCut", "com.lemon.lvoverseas"),
    "иншот": ("InShot", "com.camerasideas.instashot"),
    "фл студио": ("FL Studio Mobile", "com.imageline.FLM"),
    "озон": ("OZON", "ru.ozon.app.android"),
    "алибаба": ("Alibaba", "com.alibaba.intl.android.apps.poseidon"),
    "ибей": ("eBay", "com.ebay.mobile"),
    "вайргард": ("WireGuard", "com.wireguard.android"),
    "растдеск": ("RustDesk", "com.carriez.flutter_hbb"),
    "антуту": ("AnTuTu", "com.antutu.ABenchMark"),
    "эф дроид": ("F-Droid", "org.fdroid.fdroid"),
    "годот": ("Godot Engine", "org.godotengine.editor.v4"),
    "имо": ("imo", "com.imo.android.imoim"),
    "иксбокс": ("Xbox", "com.microsoft.xboxone.smartglass"),
}

LAUNCH_WORDS = ("открой", "запусти", "открывай")
CREATOR_QUESTIONS = (
    "кто тебя создал", "кто тебе создал", "кто тебя сделал",
    "кто тебя придумал", "кто твой создатель", "кто тебя написал",
)

CONTACTS = {}
AUTO_CALL = False


def normalize(value):
    value = str(value or "").lower().replace("ё", "е")
    value = re.sub(r"[«»\"'.,!?;:]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


APPS = {normalize(k): v for k, v in APPS.items()}
CONTACTS = {normalize(k): v for k, v in CONTACTS.items()}


# ================================ ЯДРО ================================

class Yoshioka:
    def __init__(self, platform):
        self.platform = platform
        self.history = []
        self.voice_enabled = True
        self.memory = self._load_memory()

    def _load_memory(self):
        try:
            with open(self.platform.memory_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict):
                raise ValueError("Неверный формат памяти")
            data.setdefault("name", None)
            data.setdefault("facts", [])
            if not isinstance(data["facts"], list):
                data["facts"] = []
            return data
        except (OSError, ValueError, TypeError):
            return {"name": None, "facts": []}

    def _save_memory(self):
        try:
            folder = os.path.dirname(self.platform.memory_path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            temp_path = self.platform.memory_path + ".tmp"
            with open(temp_path, "w", encoding="utf-8") as file:
                json.dump(self.memory, file, ensure_ascii=False, indent=2)
            os.replace(temp_path, self.platform.memory_path)
            return True
        except OSError as error:
            self.platform.log(f"Не удалось сохранить память: {error}")
            return False

    def _build_system_prompt(self):
        prompt = BASE_PROMPT + f" Тебя создал {CREATOR_NAME}."
        if self.memory.get("name"):
            prompt += f" Пользователя зовут {self.memory['name']}."
        facts = self.memory.get("facts", [])
        if facts:
            prompt += " Известные факты: " + "; ".join(map(str, facts[-10:])) + "."
        return prompt

    def _handle_memory_command(self, original, text):
        match = re.search(r"меня зовут\s+([\w-]+)", text)
        if match:
            self.memory["name"] = match.group(1).capitalize()
            saved = self._save_memory()
            suffix = "" if saved else " Но сохранить имя в файл не получилось."
            return f"Приятно познакомиться, {self.memory['name']}!{suffix}"

        if text.startswith("как меня зовут"):
            name = self.memory.get("name")
            return f"Тебя зовут {name}." if name else "Ты ещё не говорил, как тебя зовут."

        if text.startswith("запомни"):
            fact = re.sub(r"^запомни[:,]?\s*", "", original, flags=re.IGNORECASE).strip()
            if not fact:
                return "Что именно запомнить? Например: запомни: я изучаю немецкий."
            self.memory.setdefault("facts", []).append(fact)
            if self._save_memory():
                return f"Запомнила: {fact}"
            return "Запомнила на время работы, но файл памяти сохранить не удалось."

        if text in ("что ты помнишь", "что помнишь"):
            parts = []
            if self.memory.get("name"):
                parts.append(f"Имя: {self.memory['name']}")
            parts.extend("- " + str(item) for item in self.memory.get("facts", []))
            return "\n".join(parts) if parts else "Пока ничего не помню."

        if text in ("забудь все", "очисти память"):
            self.memory = {"name": None, "facts": []}
            self._save_memory()
            return "Локальная память Ёсиоки очищена."
        return None

    def _find_app(self, text):
        if not any(word in text for word in LAUNCH_WORDS):
            return None
        for key in sorted(APPS, key=len, reverse=True):
            if key in text:
                return APPS[key]
        return None

    def _launch_app(self, name, package):
        self.platform.log(f"Запускаю {name}...")
        ok, output = self.platform.launch_app(package)
        if ok:
            return f"{name} запущен."
        self.platform.log("Ошибка запуска: " + str(output))
        return f"Не удалось открыть {name}. Возможно, приложение не установлено."

    def _handle_call_command(self, text):
        command = text
        for wake in ("есиока ", "ёсиока ", "йошиока "):
            if command.startswith(wake):
                command = command[len(wake):].strip()

        prefixes = ("позвони ", "набери ", "вызови ")
        prefix = next((p for p in prefixes if command.startswith(p)), None)
        if not prefix:
            return None

        requested = command[len(prefix):].strip()
        if not requested:
            return "Кому позвонить?"

        for key, phone in CONTACTS.items():
            if requested == key or requested in key or key in requested:
                ok, result = self.platform.dial_number(phone)
                return f"Открываю звонок: {key}." if ok else f"Не удалось открыть звонок: {result}"

        matches = self.platform.find_contacts(requested)
        if not matches:
            return (
                f"Не нашла контакт «{requested}». "
                "Проверь написание имени и разрешение на чтение контактов."
            )

        if len(matches) > 1:
            choices = "\n".join(
                f"{index + 1}. {item['name']} — {item['number']}"
                for index, item in enumerate(matches[:5])
            )
            return "Нашла несколько совпадений. Уточни контакт:\n" + choices

        contact = matches[0]
        ok, result = self.platform.dial_number(contact["number"])
        if ok:
            return f"Открываю номер контакта «{contact['name']}»."
        self.platform.log(f"Ошибка открытия звонилки: {result}")
        return "Не удалось открыть приложение телефона."

    def _ask_gemini(self, user_text):
        api_key = self.platform.get_api_key()
        if not api_key:
            return "Не найден ключ Gemini API. " + self.platform.key_hint

        payload = {
            "system_instruction": {
                "parts": [{"text": self._build_system_prompt()}]
            },
            "contents": self.history + [
                {"role": "user", "parts": [{"text": user_text}]}
            ],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 512},
        }
        request_data = json.dumps(payload).encode("utf-8")

        for attempt in range(3):
            request = urllib.request.Request(
                API_URL,
                data=request_data,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(
                    request, timeout=35, context=SSL_CONTEXT
                ) as response:
                    result = json.loads(response.read().decode("utf-8"))

                parts = result["candidates"][0]["content"]["parts"]
                answer = "".join(part.get("text", "") for part in parts).strip()
                if not answer:
                    return "Gemini вернул пустой ответ."

                self.history.extend([
                    {"role": "user", "parts": [{"text": user_text}]},
                    {"role": "model", "parts": [{"text": answer}]},
                ])
                self.history = self.history[-12:]
                return answer

            except urllib.error.HTTPError as error:
                details = error.read().decode("utf-8", errors="replace")
                if error.code in (429, 503) and attempt < 2:
                    time.sleep(2)
                    continue
                return f"Ошибка Gemini ({error.code}): {details[:350]}"
            except (KeyError, IndexError, TypeError):
                return "Gemini не смог сформировать ответ."
            except Exception as error:
                return f"Не удалось связаться с Gemini. Проверь интернет. Ошибка: {error}"

        return "Gemini сейчас перегружен. Попробуй позже."

    def handle(self, user_text):
        text = normalize(user_text)
        if not text:
            return "Напиши или скажи команду.", False

        if text in ("выход", "exit", "quit"):
            return "До встречи.", True

        if text == "очистить историю":
            self.history.clear()
            return "История текущего диалога очищена.", False

        if text in ("голос вкл", "голос выкл"):
            self.voice_enabled = text.endswith("вкл")
            return ("Голос включён." if self.voice_enabled else "Голос выключен."), False

        if any(question in text for question in CREATOR_QUESTIONS):
            return f"Меня создал {CREATOR_NAME}.", False

        memory_answer = self._handle_memory_command(user_text, text)
        if memory_answer is not None:
            return memory_answer, False

        call_answer = self._handle_call_command(text)
        if call_answer is not None:
            return call_answer, False

        app = self._find_app(text)
        if app:
            return self._launch_app(*app), False

        return self._ask_gemini(user_text), False


# ============================ ПК / ЗАГЛУШКИ ============================

class DesktopPlatform:
    def __init__(self):
        self.memory_path = os.path.join(os.getcwd(), "yoshioka_memory.json")
        self.key_hint = (
            "Задай GEMINI_API_KEY в переменных окружения "
            "или положи ключ в key.txt рядом с main.py."
        )

    def log(self, message):
        print("[log]", message)

    def speak(self, text):
        print("[голос]", text)

    def get_api_key(self):
        key = os.environ.get("GEMINI_API_KEY")
        if key:
            return key
        try:
            with open("key.txt", "r", encoding="utf-8") as file:
                return file.read().strip() or None
        except OSError:
            return None

    def save_api_key(self, key):
        try:
            with open("key.txt", "w", encoding="utf-8") as file:
                file.write(key.strip())
            return True
        except OSError:
            return False

    def launch_app(self, package):
        return False, "Запуск Android-приложений недоступен на ПК."

    def find_contacts(self, query):
        return []

    def dial_number(self, phone):
        print(f"[тест] Открытие звонилки для номера: {phone}")
        return True, "Тестовый режим ПК."


# ============================ ANDROID ============================

class AndroidPlatform:
    def __init__(self):
        from jnius import autoclass
        self.autoclass = autoclass
        self.activity = autoclass("org.kivy.android.PythonActivity").mActivity
        self.Intent = autoclass("android.content.Intent")
        self.Uri = autoclass("android.net.Uri")
        self.memory_path = os.path.join(
            self.activity.getFilesDir().getAbsolutePath(),
            "yoshioka_memory.json",
        )
        self.key_hint = (
            "Помести GEMINI_API_KEY.txt во внутреннюю папку files приложения "
            "или настрой переменную окружения при запуске."
        )
        self._tts = None
        self._tts_ready = False
        self._tts_listener = None
        self._init_tts()
        self._request_permissions()

    def log(self, message):
        print("[Ёсиока]", message)

    def _request_permissions(self):
        try:
            from android.permissions import Permission, request_permissions
            request_permissions(
                [Permission.READ_CONTACTS],
                lambda permissions, grants: self.log(
                    "Разрешения обработаны: " + str(grants)
                ),
            )
        except Exception as error:
            self.log("Не удалось запросить разрешение контактов: " + str(error))

    def _init_tts(self):
        try:
            from jnius import PythonJavaClass, java_method
            TTS = self.autoclass("android.speech.tts.TextToSpeech")
            Locale = self.autoclass("java.util.Locale")
            owner = self

            class InitListener(PythonJavaClass):
                __javainterfaces__ = [
                    "android/speech/tts/TextToSpeech$OnInitListener"
                ]
                __javacontext__ = "app"

                def __init__(self):
                    super().__init__()

                @java_method("(I)V")
                def onInit(self, status):
                    if status == 0:
                        owner._tts_ready = True
                        try:
                            owner._tts.setLanguage(Locale("ru", "RU"))
                        except Exception as error:
                            owner.log("Не удалось выбрать русский TTS: " + str(error))
                    else:
                        owner.log("Ошибка инициализации TTS: " + str(status))

            self._tts_listener = InitListener()
            self._tts = TTS(self.activity, self._tts_listener)
        except Exception as error:
            self.log("TTS недоступен: " + str(error))

    def speak(self, text):
        if self._tts is None or not self._tts_ready:
            return
        try:
            self._tts.speak(text, 1, None, "yoshioka_utterance")
        except Exception as error:
            self.log("Ошибка TTS: " + str(error))

    def get_api_key(self):
        key = os.environ.get("GEMINI_API_KEY")
        if key:
            return key
        path = os.path.join(
            self.activity.getFilesDir().getAbsolutePath(),
            "GEMINI_API_KEY.txt",
        )
        try:
            with open(path, "r", encoding="utf-8") as file:
                return file.read().strip() or None
        except OSError:
            return None

    def save_api_key(self, key):
        path = os.path.join(
            self.activity.getFilesDir().getAbsolutePath(),
            "GEMINI_API_KEY.txt",
        )
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(key.strip())
            return True
        except OSError as error:
            self.log("Не удалось сохранить ключ: " + str(error))
            return False

    def launch_app(self, package):
        try:
            package_manager = self.activity.getPackageManager()
            intent = package_manager.getLaunchIntentForPackage(package)
            if intent is None:
                return False, f"Пакет {package} не найден."
            intent.addFlags(0x10000000)
            self.activity.startActivity(intent)
            return True, ""
        except Exception as error:
            return False, str(error)

    def find_contacts(self, query):
        cursor = None
        found = []
        try:
            from android.permissions import check_permission, Permission
            if not check_permission(Permission.READ_CONTACTS):
                return []

            Phone = self.autoclass(
                "android.provider.ContactsContract$CommonDataKinds$Phone"
            )
            uri = Phone.CONTENT_URI
            resolver = self.activity.getContentResolver()
            cursor = resolver.query(uri, None, None, None, None)
            if cursor is None:
                return []

            name_index = cursor.getColumnIndex(Phone.DISPLAY_NAME)
            number_index = cursor.getColumnIndex(Phone.NUMBER)
            if name_index < 0 or number_index < 0:
                return []

            wanted = normalize(query)
            seen = set()

            while cursor.moveToNext():
                contact_name = cursor.getString(name_index)
                number = cursor.getString(number_index)
                if not contact_name or not number:
                    continue

                normalized_name = normalize(contact_name)
                if wanted in normalized_name or normalized_name in wanted:
                    key = (contact_name, number)
                    if key not in seen:
                        seen.add(key)
                        found.append({
                            "name": str(contact_name),
                            "number": str(number),
                        })

            return found[:10]
        except Exception as error:
            self.log("Ошибка чтения контактов: " + str(error))
            return []
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass

    def dial_number(self, phone):
        try:
            action = (
                self.Intent.ACTION_CALL if AUTO_CALL
                else self.Intent.ACTION_DIAL
            )
            intent = self.Intent(action, self.Uri.parse("tel:" + str(phone)))
            intent.addFlags(0x10000000)
            self.activity.startActivity(intent)
            return True, ""
        except Exception as error:
            return False, str(error)


def make_platform():
    try:
        from jnius import autoclass
        autoclass("android.os.Build")
        return AndroidPlatform()
    except Exception:
        return DesktopPlatform()


# ============================ КОНСОЛЬ ============================

def console_loop(bot, platform):
    print(f"{APP_NAME} {VERSION} — консольный режим.")
    print("Команды: выход, открой YouTube, позвони мама, запомни: факт.")
    while True:
        try:
            user_text = input("ты > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_text:
            continue

        answer, should_exit = bot.handle(user_text)
        print(f"{APP_NAME} > {answer}")
        if bot.voice_enabled:
            platform.speak(answer)
        if should_exit:
            break


# ============================ KIVY GUI (акварель + фон-картинка) ============================

def asset_path(stem):
    base = os.path.dirname(os.path.abspath(__file__))
    for c in (stem + '.png', stem + '.jpg', stem + '.jpeg',
              stem + '.PNG', stem + '.JPG', stem + '.png.jpg'):
        p = os.path.join(base, c)
        if os.path.exists(p):
            return p
    return stem + '.png'


C = {
    'sky':      (0.84, 0.91, 0.95, 1),
    'paper':    (0.96, 0.94, 0.90, 1),
    'accent':   (0.88, 0.54, 0.24, 1),
    'ink':      (0.29, 0.25, 0.22, 1),
    'ink_soft': (0.54, 0.49, 0.44, 1),
    'bot':      (1.00, 0.99, 0.97, 1),
    'user':     (0.98, 0.90, 0.71, 1),
}


def run_kivy(bot, platform):
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.graphics import Color, Rectangle, RoundedRectangle
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.image import Image
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput
    from kivy.uix.widget import Widget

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
        def build(self):
            Window.softinput_mode = "below_target"
            Window.clearcolor = C['sky']

            root = BoxLayout(orientation="vertical", padding=0, spacing=0)

            # ---- фон-картинка под всем ----
            with root.canvas.before:
                Color(1, 1, 1, 1)
                self.background = Rectangle(source=asset_path('bg'),
                                            pos=root.pos, size=root.size)
            root.bind(pos=lambda i, p: setattr(self.background, 'pos', p))
            root.bind(size=lambda i, s: setattr(self.background, 'size', s))

            # ---- шапка ----
            header = BoxLayout(size_hint_y=None, height=dp(64),
                               padding=[dp(12), dp(8)], spacing=dp(10))
            with header.canvas.before:
                Color(*C['paper'])
                header.bg = RoundedRectangle(pos=header.pos, size=header.size,
                                             radius=[0, 0, dp(16), dp(16)])
            header.bind(pos=lambda i, p: setattr(i.bg, 'pos', p))
            header.bind(size=lambda i, s: setattr(i.bg, 'size', s))

            # аватар — маленький квадрат
            avatar = Image(source=asset_path('yoshioka'),
                           size_hint=(None, None), size=(dp(40), dp(40)),
                           allow_stretch=True, keep_ratio=True)
            with avatar.canvas.before:
                Color(1, 1, 1, 1)
                avatar.frame = RoundedRectangle(pos=avatar.pos, size=avatar.size,
                                                radius=[dp(8)])
            avatar.bind(pos=lambda i, p: setattr(i.frame, 'pos', p))
            avatar.bind(size=lambda i, s: setattr(i.frame, 'size', s))

            tbox = BoxLayout(orientation="vertical")
            tbox.add_widget(Label(text="Ёсиока", font_size="18sp", bold=True,
                                  color=C['ink'], halign="left", valign="middle"))
            tbox.add_widget(Label(text=f"онлайн · v{VERSION}", font_size="11sp",
                                  color=C['ink_soft'], halign="left", valign="middle"))
            header.add_widget(avatar)
            header.add_widget(tbox)

            # ---- чат (прозрачный, фон просвечивает) ----
            self.scroll = ScrollView()
            self.chat_box = BoxLayout(orientation="vertical",
                                      padding=[dp(8), dp(10)], spacing=dp(6),
                                      size_hint_y=None)
            self.chat_box.bind(minimum_height=self.chat_box.setter('height'))
            self.scroll.add_widget(self.chat_box)

            # ---- ввод ----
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
            btn = Button(text="→", font_size="22sp", bold=True,
                         size_hint=(None, None), size=(dp(44), dp(44)),
                         background_color=C['accent'], color=(1, 1, 1, 1))
            btn.bind(on_release=lambda *_: self.on_send())
            row.add_widget(self.input)
            row.add_widget(btn)

            root.add_widget(header)
            root.add_widget(self.scroll)
            root.add_widget(row)

            self.thinking_line = None

            hello = f"Привет! Я Ёсиока v{VERSION} 🌼"
            if not platform.get_api_key():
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
            return line

        def on_send(self):
            user_text = self.input.text.strip()
            self.input.text = ""
            Clock.schedule_once(lambda dt: setattr(self.input, "focus", True), 0.1)
            if not user_text:
                return
            if user_text.upper().startswith("GEMINI"):
                key = user_text[6:].strip()
                if key:
                    if platform.save_api_key(key):
                        self.add("Ёсиока", "Ключ сохранён ✓", is_user=False)
                    else:
                        self.add("Ёсиока", "Не удалось сохранить ключ", is_user=False)
                return
            self.add("Ты", user_text, is_user=True)
            self.thinking_line = self.add("Ёсиока", "Ёсиока думает...", is_user=False)
            threading.Thread(target=self.work, args=(user_text,), daemon=True).start()

        def work(self, user_text):
            answer, should_exit = bot.handle(user_text)
            Clock.schedule_once(lambda dt: self.show_answer(answer, should_exit))

        def show_answer(self, answer, should_exit):
            if self.thinking_line is not None:
                self.chat_box.remove_widget(self.thinking_line)
                self.thinking_line = None
            self.add(APP_NAME, answer, is_user=False)
            if bot.voice_enabled:
                try:
                    platform.speak(answer)
                except Exception:
                    pass
            if should_exit:
                Clock.schedule_once(lambda dt: self.stop(), 1)

    YoshiokaApp().run()


# ============================ ЗАПУСК ============================

if __name__ == "__main__":
    platform = make_platform()
    bot = Yoshioka(platform)
    try:
        import kivy  # noqa: F401
        run_kivy(bot, platform)
    except ImportError:
        console_loop(bot, platform)
