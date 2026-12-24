# -*- coding: utf-8 -*-
"""
Ёсиока 0.8 — единый main.py
Ядро + Android-платформа + Kivy-интерфейс + консольный режим.

Возможности:
- Gemini API (ключ хранится отдельно, не в исходнике)
- локальная память JSON
- запуск Android-приложений
- поиск контактов в телефонной книге Android
- звонки через стандартную звонилку (ACTION_DIAL)
- Android TTS
- Kivy GUI на Android и консольный режим на ПК

На ПК Android-функции заменяются безопасными заглушками.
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

# Ключи словаря — варианты названий, значения — (отображаемое имя, Android package).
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

# Необязательные контакты-резервы. Можно оставить пустым:
# основной поиск выполняется по телефонной книге Android.
CONTACTS = {
    # "маме": "+992XXXXXXXXX",
    # "папе": "+992XXXXXXXXX",
}

# Только ACTION_DIAL: открывает стандартную звонилку с номером.
# Пользователь сам нажимает кнопку вызова.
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
        # Поддерживает: «Ёсиока, позвони маме», «позвони маме».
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

        # Сначала проверяем резервные контакты, если они указаны.
        for key, phone in CONTACTS.items():
            if requested == key or requested in key or key in requested:
                ok, result = self.platform.dial_number(phone)
                return f"Открываю звонок: {key}." if ok else f"Не удалось открыть звонок: {result}"

        # Затем ищем контакт в телефонной книге Android.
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

    def launch_app(self, package):
        return False, "Запуск Android-приложений недоступен на ПК."

    def find_contacts(self, query):
        # На ПК можно проверить логику звонка через CONTACTS.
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

    def launch_app(self, package):
        try:
            package_manager = self.activity.getPackageManager()
            intent = package_manager.getLaunchIntentForPackage(package)
            if intent is None:
                return False, f"Пакет {package} не найден."
            intent.addFlags(0x10000000)  # FLAG_ACTIVITY_NEW_TASK
            self.activity.startActivity(intent)
            return True, ""
        except Exception as error:
            return False, str(error)

    def find_contacts(self, query):
        """Ищет совпадения по имени в телефонной книге Android."""
        cursor = None
        found = []
        try:
            # Проверяем разрешение до обращения к контактам.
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
            # По умолчанию открывается звонилка. Вызов подтверждает пользователь.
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


# ============================ KIVY GUI ============================

def run_kivy(bot, platform):
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput

    Window.clearcolor = (0.07, 0.08, 0.10, 1)

    class YoshiokaApp(App):
        def build(self):
            self.lines = []
            root = BoxLayout(
                orientation="vertical",
                padding=8,
                spacing=7,
            )

            header = Label(
                text=f"[b]{APP_NAME} {VERSION}[/b]",
                markup=True,
                size_hint_y=None,
                height=42,
                font_size=20,
            )
            root.add_widget(header)

            self.scroll = ScrollView()
            self.chat_label = Label(
                text="",
                size_hint_y=None,
                halign="left",
                valign="top",
                markup=True,
                font_size=16,
            )
            self.chat_label.bind(texture_size=self._update_label_size)
            self.scroll.add_widget(self.chat_label)
            root.add_widget(self.scroll)

            bottom = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=54,
                spacing=5,
            )
            self.input = TextInput(
                hint_text="Напиши Ёсиоке...",
                multiline=False,
                font_size=17,
            )
            self.input.bind(on_text_validate=self.send)

            send_button = Button(
                text="➤",
                size_hint_x=None,
                width=58,
                font_size=22,
            )
            send_button.bind(on_press=self.send)

            bottom.add_widget(self.input)
            bottom.add_widget(send_button)
            root.add_widget(bottom)

            self.append(f"[color=7ee0a0]{APP_NAME} готова.[/color]")
            return root

        def _update_label_size(self, instance, size):
            instance.size = (max(1, self.scroll.width - 20), size[1])

        def append(self, message):
            self.lines.append(message)
            self.chat_label.text = "\n\n".join(self.lines[-80:])
            Clock.schedule_once(
                lambda dt: self.scroll.scroll_to(
                    self.chat_label, padding=10, animate=True
                ),
                0.05,
            )

        def send(self, *_):
            user_text = self.input.text.strip()
            if not user_text:
                return
            self.input.text = ""
            self.append(f"[color=9ad0ff]Ты:[/color] {user_text}")
            self.append("[color=888888]Ёсиока думает...[/color]")
            threading.Thread(
                target=self.work,
                args=(user_text,),
                daemon=True,
            ).start()

        def work(self, user_text):
            answer, should_exit = bot.handle(user_text)
            Clock.schedule_once(
                lambda dt: self.show_answer(answer, should_exit)
            )

        def show_answer(self, answer, should_exit):
            if self.lines and self.lines[-1] == "[color=888888]Ёсиока думает...[/color]":
                self.lines.pop()
            self.append(f"[color=7ee0a0]Ёсиока:[/color] {answer}")
            if bot.voice_enabled:
                platform.speak(answer)
            if should_exit:
                self.stop()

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
