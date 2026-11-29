"""Ядро Ёсиоки: только логика, без input/print/subprocess.
Всё платформенное (голос, запуск приложений, ключ, путь к памяти)
приходит через объект platform."""
import json
import re
import ssl
import time
import urllib.error
import urllib.request

try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CONTEXT = ssl.create_default_context()

APP_NAME = "Ёсиока"
VERSION = "0.7"

CREATOR_NAME = "Gojo Sonar"

GEMINI_MODEL = "gemini-flash-lite-latest"
API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

BASE_PROMPT = (
    "Ты — Ёсиока, ИИ-помощник. "
    "Отвечай по-русски, спокойно и понятно. "
    "Не говори, что выполнила действие, если его не было."
)

# ключ -> (название, пакет) или (название, пакет, activity)
APPS = {
    "майнкрафт": (
        "Minecraft",
        "com.mojang.minecraftpe",
        "com.mojang.minecraftpe/com.mojang.minecraftpe.MainActivity",
    ),
    "телеграм": ("Telegram", "org.telegram.messenger"),
    "телеграмм": ("Telegram", "org.telegram.messenger"),
    "ватсап": ("WhatsApp", "com.whatsapp"),
    "ютуб музыка": ("YT Music", "com.google.android.apps.youtube.music"),
    "ютуб": ("YouTube", "com.google.android.youtube"),
    "хром": ("Chrome", "com.android.chrome"),
    "гугл": ("Google", "com.google.android.googlequicksearchbox"),
    "джемини": ("Gemini", "com.google.android.apps.bard"),
    "почту": ("Gmail", "com.google.android.gm"),
    "почта": ("Gmail", "com.google.android.gm"),
    "карты": ("Maps", "com.google.android.apps.maps"),
    "фотки": ("Google Фото", "com.google.android.apps.photos"),
    "диск": ("Drive", "com.google.android.apps.docs"),
    "плей маркет": ("Play Store", "com.android.vending"),
    "настройки": ("Настройки", "com.android.settings"),
    "инстаграм": ("Instagram", "com.instagram.android"),
    "снапчат": ("Snapchat", "com.snapchat.android"),
    "фейсбук": ("Facebook", "com.facebook.katana"),
    "нетфликс": ("Netflix", "com.netflix.mediaclient"),
    "дискорд": ("Discord", "com.discord"),
    "стим": ("Steam", "com.valvesoftware.android.steam.community"),
    "фри фаер": ("Free Fire", "com.dts.freefireth"),
    "колл оф дьюти": ("Call of Duty", "com.activision.callofduty.shooter"),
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
    "годот": ("Godot Engine 4", "org.godotengine.editor.v4"),
    "имо": ("imo", "com.imo.android.imoim"),
    "иксбокс": ("Xbox", "com.microsoft.xboxone.smartglass"),
}

LAUNCH_WORDS = ["открой", "запусти"]

CREATOR_QUESTIONS = [
    "кто тебя создал", "кто тебе создал", "кто тебя сделал",
    "кто тебя придумал", "кто твой создатель", "кто тебя написал",
]


def normalize(text):
    return text.lower().replace("ё", "е")


APPS = {normalize(k): v for k, v in APPS.items()}
LAUNCH_WORDS = [normalize(w) for w in LAUNCH_WORDS]


class Yoshioka:
    """platform должен иметь:
       memory_path, key_hint,
       log(text), speak(text), get_api_key(),
       launch_app(package, activity) -> (ok, output)"""

    def __init__(self, platform):
        self.platform = platform
        self.history = []
        self.voice_enabled = True
        self.memory = self._load_memory()

    # ---------- Память ----------

    def _load_memory(self):
        try:
            with open(self.platform.memory_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data.setdefault("name", None)
            data.setdefault("facts", [])
            return data
        except (OSError, ValueError):
            return {"name": None, "facts": []}

    def _save_memory(self):
        try:
            with open(self.platform.memory_path, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, ensure_ascii=False, indent=2)
            return True
        except OSError as error:
            self.platform.log(
                f"{APP_NAME}: Не удалось сохранить память: {error}"
            )
            return False

    def _build_system_prompt(self):
        prompt = BASE_PROMPT + f" Тебя создал {CREATOR_NAME}."
        if self.memory["name"]:
            prompt += f" Пользователя зовут {self.memory['name']}."
        if self.memory["facts"]:
            prompt += (
                " Известные факты: "
                + "; ".join(self.memory["facts"][-10:]) + "."
            )
        return prompt

    def _handle_memory_command(self, user_text, text):
        memory = self.memory

        match = re.search(r"меня зовут\s+([\w-]+)", user_text, re.IGNORECASE)
        if match:
            memory["name"] = match.group(1).capitalize()
            ok = self._save_memory()
            tail = "" if ok else " (но сохранить в файл не получилось)"
            return f"Приятно познакомиться, {memory['name']}!{tail}"

        if text.startswith("как меня зовут"):
            if memory["name"]:
                return f"Тебя зовут {memory['name']}."
            return "Ты ещё не говорил(а), как тебя зовут."

        if text.startswith("запомни"):
            fact = re.sub(r"^запомни[:,]?\s*", "", user_text,
                          flags=re.IGNORECASE).strip()
            if not fact:
                return "Что именно запомнить? Напиши: запомни: ..."
            memory["facts"].append(fact)
            self._save_memory()
            return f"Запомнила: {fact}"

        if text in ["что ты помнишь", "что помнишь"]:
            parts = []
            if memory["name"]:
                parts.append(f"Имя: {memory['name']}")
            parts.extend(f"- {fact}" for fact in memory["facts"])
            return "\n".join(parts) if parts else "Пока ничего не помню."

        if text in ["забудь все", "очисти память"]:
            memory["name"] = None
            memory["facts"] = []
            self._save_memory()
            return "Долговременная память очищена."

        return None

    # ---------- Приложения ----------

    def _find_app(self, text):
        if not any(word in text for word in LAUNCH_WORDS):
            return None
        # длинные названия проверяем первыми: "ютуб музыка" раньше "ютуб"
        for key in sorted(APPS, key=len, reverse=True):
            if key in text:
                return APPS[key]
        return None

    def _launch_app(self, name, package, activity=None):
        self.platform.log(f"{APP_NAME}: Запускаю {name}...")
        ok, output = self.platform.launch_app(package, activity)
        if ok:
            return f"{name} запущен."
        self.platform.log("Ответ системы: " + (output or "пусто"))
        return f"Не удалось открыть {name}."

    # ---------- Gemini ----------

    def _ask_gemini(self, user_text):
        api_key = self.platform.get_api_key()
        if not api_key:
            return "Не найден ключ GEMINI_API_KEY. " + self.platform.key_hint

        payload = {
            "system_instruction": {
                "parts": [{"text": self._build_system_prompt()}]
            },
            "contents": self.history + [
                {"role": "user", "parts": [{"text": user_text}]}
            ],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 512},
        }
        data = json.dumps(payload).encode("utf-8")

        for attempt in range(3):
            request = urllib.request.Request(
                API_URL,
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                method="POST",
            )

            try:
                with urllib.request.urlopen(
                    request, timeout=30, context=SSL_CONTEXT
                ) as response:
                    result = json.loads(response.read().decode("utf-8"))

                parts = result["candidates"][0]["content"]["parts"]
                answer = "".join(p.get("text", "") for p in parts).strip()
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
                # 429 и 503 обычно временные: пробуем ещё раз
                if error.code in (429, 503) and attempt < 2:
                    time.sleep(2)
                    continue
                return f"Ошибка Gemini ({error.code}): {details[:300]}"

            except (KeyError, IndexError):
                return "Gemini не дал ответа (возможно, сработал фильтр)."

            except Exception as error:
                return (
                    "Не удалось связаться с Gemini. "
                    f"Проверь интернет. Ошибка: {error}"
                )

        return "Gemini сейчас перегружен, попробуй чуть позже."

    # ---------- Главный вход ----------

    def handle(self, user_text):
        """Принимает текст пользователя, возвращает (ответ, выйти_ли)."""
        text = normalize(user_text)

        if text in ["выход", "exit", "quit"]:
            return "До встречи.", True

        if text == "очистить историю":
            self.history.clear()
            return "История диалога очищена.", False

        if text in ["голос вкл", "голос выкл"]:
            self.voice_enabled = text.endswith("вкл")
            answer = "Голос включён." if self.voice_enabled else "Голос выключен."
            return answer, False

        if any(q in text for q in CREATOR_QUESTIONS):
            return f"Меня создал {CREATOR_NAME}.", False

        memory_answer = self._handle_memory_command(user_text, text)
        if memory_answer:
            return memory_answer, False

        app = self._find_app(text)
        if app:
            return self._launch_app(*app), False

        return self._ask_gemini(user_text), False 
