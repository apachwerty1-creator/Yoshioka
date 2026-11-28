import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request

APP_NAME = "Ёсиока"
VERSION = "0.6"

# Имя создателя: впиши своё имя между кавычками
CREATOR_NAME = "Gojo Sonar"

# Облачная модель Gemini (ключ берётся из переменной GEMINI_API_KEY)
GEMINI_MODEL = "gemini-flash-lite-latest"
API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

# Файл памяти: сохраняется между запусками
MEMORY_FILE = "/storage/emulated/0/yosioka_memory.json"
VOICE_FILE = "/storage/emulated/0/yosioka_voice.mp3"

BASE_PROMPT = (
    "Ты — Ёсиока, ИИ-помощник. "
    "Отвечай по-русски, спокойно и понятно. "
    "Не говори, что выполнила действие, если его не было."
)

RULES = {
    "Claude": ["код", "программ", "python", "ошибк", "скрипт"],
    "Gemini": [
        "открой", "запусти", "приложени", "фото",
        "видео", "файл", "музык", "аудио",
    ],
    "Pi": ["поговори", "пообщаем", "скучно"],
    "Grok": [
        "найди", "новост", "свежая информаци",
        "актуальная информаци", "что нового",
    ],
    "Главный аналитик": [
        "проанализируй", "разбери", "составь план",
        "сложная задача", "объясни подробно",
    ],
}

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


def normalize(text):
    return text.lower().replace("ё", "е")


RULES = {n: [normalize(w) for w in ws] for n, ws in RULES.items()}
APPS = {normalize(k): v for k, v in APPS.items()}
LAUNCH_WORDS = [normalize(w) for w in LAUNCH_WORDS]

# История диалога в формате Gemini: роли "user" и "model"
history = []
voice_enabled = True


# ---------- Долговременная память ----------

def load_memory():
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("name", None)
        data.setdefault("facts", [])
        return data
    except (OSError, ValueError):
        return {"name": None, "facts": []}


def save_memory():
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(memory, f, ensure_ascii=False, indent=2)
        return True
    except OSError as error:
        print(f"{APP_NAME}: Не удалось сохранить память: {error}")
        return False


memory = load_memory()


CREATOR_QUESTIONS = [
    "кто тебя создал", "кто тебе создал", "кто тебя сделал",
    "кто тебя придумал", "кто твой создатель", "кто тебя написал",
]


def creator_answer(text):
    if any(q in text for q in CREATOR_QUESTIONS):
        return f"Меня создал {CREATOR_NAME}."
    return None


def build_system_prompt():
    prompt = BASE_PROMPT + f" Тебя создал {CREATOR_NAME}."
    if memory["name"]:
        prompt += f" Пользователя зовут {memory['name']}."
    if memory["facts"]:
        prompt += " Известные факты: " + "; ".join(memory["facts"][-10:]) + "."
    return prompt


def handle_memory_command(user_text, text):
    match = re.search(r"меня зовут\s+([\w-]+)", user_text, re.IGNORECASE)
    if match:
        memory["name"] = match.group(1).capitalize()
        ok = save_memory()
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
        save_memory()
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
        save_memory()
        return "Долговременная память очищена."

    return None


# ---------- Голос (необязательно) ----------

def speak(text):
    if not voice_enabled:
        return
    # убираем смайлики и символы разметки, чтобы голос их не зачитывал
    text = re.sub(r"[^\w\s.,!?:;()«»\"'-]", "", text)
    if not text.strip():
        return
    try:
        subprocess.run(["termux-tts-speak", "-l", "ru", text], timeout=120)
    except Exception as error:
        print(f"{APP_NAME}: Голос недоступен: {error}")


def reply(text):
    print(f"\n{APP_NAME}: {text}\n")
    speak(text)


# ---------- Запуск приложений ----------

def find_app(text):
    if not any(word in text for word in LAUNCH_WORDS):
        return None
    # длинные названия проверяем первыми: "ютуб музыка" раньше "ютуб"
    for key in sorted(APPS, key=len, reverse=True):
        if key in text:
            return APPS[key]
    return None


def run_cmd(cmd):
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
    except Exception as error:
        return False, str(error)

    output = (result.stdout + result.stderr).strip()
    bad = any(w in output for w in ("Error", "Exception", "Failed"))
    return result.returncode == 0 and not bad, output


def launch_app(name, package, activity=None):
    print(f"{APP_NAME}: Запускаю {name}...")

    attempts = [
        ["am", "start", "-a", "android.intent.action.MAIN",
         "-c", "android.intent.category.LAUNCHER", "-p", package],
        ["monkey", "-p", package, "-c",
         "android.intent.category.LAUNCHER", "1"],
    ]
    if activity:
        attempts.insert(1, ["am", "start", "-n", activity])

    last_output = ""
    for cmd in attempts:
        ok, output = run_cmd(cmd)
        if ok:
            reply(f"{name} запущен.")
            return
        last_output = output or last_output

    reply(f"Не удалось открыть {name}.")
    print("Ответ системы:", last_output or "пусто")


# ---------- Маршрутизация и Gemini ----------

def route(text):
    scores = {
        name: sum(word in text for word in words)
        for name, words in RULES.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def ask_gemini(user_text):
    global history

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return (
            "Не найден ключ GEMINI_API_KEY. "
            "Запусти Ёсиоку в Termux после source ~/.bashrc."
        )

    payload = {
        "system_instruction": {"parts": [{"text": build_system_prompt()}]},
        "contents": history + [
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
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))

            parts = result["candidates"][0]["content"]["parts"]
            answer = "".join(p.get("text", "") for p in parts).strip()
            if not answer:
                return "Gemini вернул пустой ответ."

            history.extend([
                {"role": "user", "parts": [{"text": user_text}]},
                {"role": "model", "parts": [{"text": answer}]},
            ])
            history = history[-12:]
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


# ---------- Главный цикл ----------

def main():
    global voice_enabled

    print("=" * 35)
    print(f"{APP_NAME} v{VERSION}")
    print("Ядро запущено.")
    print(f"Модель: Gemini ({GEMINI_MODEL})")
    print("=" * 35)
    if memory["name"]:
        print(f"{APP_NAME}: Привет, {memory['name']}!")
    print("Команды: выход | очистить историю | голос вкл/выкл")
    print("Память: меня зовут ... | запомни: ... | что ты помнишь | "
          "забудь все\n")

    while True:
        try:
            user_text = input("Ты: ").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{APP_NAME}: До встречи.")
            break

        if not user_text:
            continue

        text = normalize(user_text)

        if text in ["выход", "exit", "quit"]:
            print(f"{APP_NAME}: До встречи.")
            break

        if text == "очистить историю":
            history.clear()
            reply("История диалога очищена.")
            continue

        if text in ["голос вкл", "голос выкл"]:
            voice_enabled = text.endswith("вкл")
            reply("Голос включён." if voice_enabled else "Голос выключен.")
            continue

        creator = creator_answer(text)
        if creator:
            reply(creator)
            continue

        memory_answer = handle_memory_command(user_text, text)
        if memory_answer:
            reply(memory_answer)
            continue

        app = find_app(text)
        if app:
            launch_app(*app)
            continue

        selected_ai = route(text)
        if selected_ai:
            print(
                f"{APP_NAME}: Категория задачи — {selected_ai}. "
                "Пока отвечаю через Gemini."
            )

        reply(ask_gemini(user_text))


if __name__ == "__main__":
    main()
