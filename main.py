# -*- coding: utf-8 -*-
import json, os, re, ssl, threading, time, urllib.error, urllib.request
try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CONTEXT = ssl.create_default_context()

APP_NAME = "Ёсиока"; VERSION = "0.8"; CREATOR_NAME = "Gojo Sonar"
GEMINI_MODEL = "gemini-flash-lite-latest"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
BASE_PROMPT = ("Ты — Ёсиока, ИИ-помощник. Отвечай по-русски, спокойно и понятно. "
    "Не утверждай, что выполнила действие, если оно не было выполнено. "
    "Если не знаешь ответа, честно скажи об этом.")
APPS = {"майнкрафт":("Minecraft","com.mojang.minecraftpe"),"телеграм":("Telegram","org.telegram.messenger"),
    "телеграмм":("Telegram","org.telegram.messenger"),"ватсап":("WhatsApp","com.whatsapp"),
    "ютуб музыка":("YouTube Music","com.google.android.apps.youtube.music"),"ютуб":("YouTube","com.google.android.youtube"),
    "хром":("Chrome","com.android.chrome"),"гугл":("Google","com.google.android.googlequicksearchbox"),
    "джемини":("Gemini","com.google.android.apps.bard"),"почту":("Gmail","com.google.android.gm"),
    "почта":("Gmail","com.google.android.gm"),"карты":("Google Maps","com.google.android.apps.maps"),
    "фотки":("Google Фото","com.google.android.apps.photos"),"диск":("Google Drive","com.google.android.apps.docs"),
    "плей маркет":("Play Store","com.android.vending"),"настройки":("Настройки","com.android.settings"),
    "инстаграм":("Instagram","com.instagram.android"),"снапчат":("Snapchat","com.snapchat.android"),
    "фейсбук":("Facebook","com.facebook.katana"),"нетфликс":("Netflix","com.netflix.mediaclient"),
    "дискорд":("Discord","com.discord"),"стим":("Steam","com.valvesoftware.android.steam.community"),
    "дуолинго":("Duolingo","com.duolingo"),"термукс":("Termux","com.termux"),
    "пайдроид":("Pydroid 3","ru.iiec.pydroid3"),"клод":("Claude","com.anthropic.claude"),
    "грок":("Grok","ai.x.grok"),"чат джипити":("ChatGPT","com.openai.chatgpt"),
    "реплит":("Replit","com.replit.app"),"яндекс браузер":("Яндекс Браузер","com.yandex.browser"),
    "яндекс":("Яндекс","ru.yandex.searchplugin"),"капкат":("CapCut","com.lemon.lvoverseas"),
    "иншот":("InShot","com.camerasideas.instashot"),"фл студио":("FL Studio Mobile","com.imageline.FLM"),
    "озон":("OZON","ru.ozon.app.android"),"алибаба":("Alibaba","com.alibaba.intl.android.apps.poseidon"),
    "ибей":("eBay","com.ebay.mobile"),"вайргард":("WireGuard","com.wireguard.android"),
    "растдеск":("RustDesk","com.carriez.flutter_hbb"),"антуту":("AnTuTu","com.antutu.ABenchMark"),
    "эф дроид":("F-Droid","org.fdroid.fdroid"),"годот":("Godot Engine","org.godotengine.editor.v4"),
    "имо":("imo","com.imo.android.imoim"),"иксбокс":("Xbox","com.microsoft.xboxone.smartglass")}
LAUNCH_WORDS=("открой","запусти","открывай")
CREATOR_QUESTIONS=("кто тебя создал","кто тебе создал","кто тебя сделал","кто тебя придумал","кто твой создатель","кто тебя написал")
CONTACTS={}; AUTO_CALL=False

def normalize(v):
    v=str(v or "").lower().replace("ё","е"); v=re.sub(r"[«»\"'.,!?;:]+"," ",v)
    return re.sub(r"\s+"," ",v).strip()
APPS={normalize(k):v for k,v in APPS.items()}; CONTACTS={normalize(k):v for k,v in CONTACTS.items()}

class Yoshioka:
    def __init__(self,platform):
        self.platform=platform; self.history=[]; self.voice_enabled=True; self.memory=self._load_memory()
    def _load_memory(self):
        try:
            with open(self.platform.memory_path,"r",encoding="utf-8") as f: d=json.load(f)
            if not isinstance(d,dict): raise ValueError
            d.setdefault("name",None); d.setdefault("facts",[])
            if not isinstance(d["facts"],list): d["facts"]=[]
            return d
        except (OSError,ValueError,TypeError): return {"name":None,"facts":[]}
    def _save_memory(self):
        try:
            folder=os.path.dirname(self.platform.memory_path)
            if folder: os.makedirs(folder,exist_ok=True)
            tmp=self.platform.memory_path+".tmp"
            with open(tmp,"w",encoding="utf-8") as f: json.dump(self.memory,f,ensure_ascii=False,indent=2)
            os.replace(tmp,self.platform.memory_path); return True
        except OSError as e:
            self.platform.log(f"Память не сохранена: {e}"); return False
    def _build_system_prompt(self):
        p=BASE_PROMPT+f" Тебя создал {CREATOR_NAME}."
        if self.memory.get("name"): p+=f" Пользователя зовут {self.memory['name']}."
        f=self.memory.get("facts",[])
        if f: p+=" Известные факты: "+"; ".join(map(str,f[-10:]))+"."
        return p
    def _handle_memory_command(self,orig,text):
        m=re.search(r"меня зовут\s+([\w-]+)",text)
        if m:
            self.memory["name"]=m.group(1).capitalize(); s=self._save_memory()
            return f"Приятно познакомиться, {self.memory['name']}!"+("" if s else " Но сохранить имя не удалось.")
        if text.startswith("как меня зовут"):
            n=self.memory.get("name"); return f"Тебя зовут {n}." if n else "Ты ещё не говорил, как тебя зовут."
        if text.startswith("запомни"):
            fact=re.sub(r"^запомни[:,]?\s*","",orig,flags=re.IGNORECASE).strip()
            if not fact: return "Что запомнить? Например: запомни: я изучаю немецкий."
            self.memory.setdefault("facts",[]).append(fact)
            return f"Запомнила: {fact}" if self._save_memory() else "Запомнила, но файл сохранить не удалось."
        if text in ("что ты помнишь","что помнишь"):
            parts=[]
            if self.memory.get("name"): parts.append(f"Имя: {self.memory['name']}")
            parts+=("- "+str(i) for i in self.memory.get("facts",[]))
            return "\n".join(parts) if parts else "Пока ничего не помню."
        if text in ("забудь все","очисти память"):
            self.memory={"name":None,"facts":[]}; self._save_memory(); return "Память очищена."
        return None
    def _find_app(self,text):
        if not any(w in text for w in LAUNCH_WORDS): return None
        for k in sorted(APPS,key=len,reverse=True):
            if k in text: return APPS[k]
        return None
    def _launch_app(self,name,package):
        self.platform.log(f"Запускаю {name}..."); ok,out=self.platform.launch_app(package)
        if ok: return f"{name} запущен."
        self.platform.log("Ошибка: "+str(out)); return f"Не удалось открыть {name}. Возможно, не установлено."
    def _handle_call_command(self,text):
        cmd=text
        for w in ("есиока ","ёсиока ","йошиока "):
            if cmd.startswith(w): cmd=cmd[len(w):].strip()
        pr=next((p for p in ("позвони ","набери ","вызови ") if cmd.startswith(p)),None)
        if not pr: return None
        req=cmd[len(pr):].strip()
        if not req: return "Кому позвонить?"
        for k,ph in CONTACTS.items():
            if req==k or req in k or k in req:
                ok,r=self.platform.dial_number(ph); return f"Открываю звонок: {k}." if ok else f"Не удалось: {r}"
        matches=self.platform.find_contacts(req)
        if not matches: return f"Не нашла контакт «{req}». Проверь имя и разрешение на контакты."
        if len(matches)>1:
            ch="\n".join(f"{i+1}. {m['name']} — {m['number']}" for i,m in enumerate(matches[:5]))
            return "Нашла несколько. Уточни:\n"+ch
        c=matches[0]; ok,r=self.platform.dial_number(c["number"])
        if ok: return f"Открываю «{c['name']}»."
        self.platform.log("Ошибка звонилки: "+str(r)); return "Не удалось открыть телефон."
    def _ask_gemini(self,user_text):
        api_key=self.platform.get_api_key()
        if not api_key: return "Не найден ключ Gemini API. "+self.platform.key_hint
        payload={"system_instruction":{"parts":[{"text":self._build_system_prompt()}]},
            "contents":self.history+[{"role":"user","parts":[{"text":user_text}]}],
            "generationConfig":{"temperature":0.7,"maxOutputTokens":512}}
        data=json.dumps(payload).encode("utf-8")
        for a in range(3):
            req=urllib.request.Request(API_URL,data=data,headers={"Content-Type":"application/json","x-goog-api-key":api_key},method="POST")
            try:
                with urllib.request.urlopen(req,timeout=35,context=SSL_CONTEXT) as r: res=json.loads(r.read().decode("utf-8"))
                parts=res["candidates"][0]["content"]["parts"]; ans="".join(p.get("text","") for p in parts).strip()
                if not ans: return "Gemini вернул пустой ответ."
                self.history+=[{"role":"user","parts":[{"text":user_text}]},{"role":"model","parts":[{"text":ans}]}]
                self.history=self.history[-12:]; return ans
            except urllib.error.HTTPError as e:
                d=e.read().decode("utf-8",errors="replace")
                if e.code in (429,503) and a<2: time.sleep(2); continue
                return f"Ошибка Gemini ({e.code}): {d[:350]}"
            except (KeyError,IndexError,TypeError): return "Gemini не смог сформировать ответ."
            except Exception as e: return f"Нет связи с Gemini. Ошибка: {e}"
        return "Gemini перегружен. Попробуй позже."
    def handle(self,user_text):
        text=normalize(user_text)
        if not text: return "Напиши или скажи команду.",False
        if text in ("выход","exit","quit"): return "До встречи.",True
        if text=="очистить историю": self.history.clear(); return "История очищена.",False
        if text in ("голос вкл","голос выкл"):
            self.voice_enabled=text.endswith("вкл"); return ("Голос включён." if self.voice_enabled else "Голос выключен."),False
        if any(q in text for q in CREATOR_QUESTIONS): return f"Меня создал {CREATOR_NAME}.",False
        ma=self._handle_memory_command(user_text,text)
        if ma is not None: return ma,False
        ca=self._handle_call_command(text)
        if ca is not None: return ca,False
        app=self._find_app(text)
        if app: return self._launch_app(*app),False
        return self._ask_gemini(user_text),False

class DesktopPlatform:
    def __init__(self):
        self.memory_path=os.path.join(os.getcwd(),"yoshioka_memory.json")
        self.key_hint="Задай GEMINI_API_KEY или положи ключ в key.txt рядом с main.py."
    def log(self,m): print("[log]",m)
    def speak(self,t): print("[голос]",t)
    def get_api_key(self):
        k=os.environ.get("GEMINI_API_KEY")
        if k: return k
        try:
            with open("key.txt","r",encoding="utf-8") as f: return f.read().strip() or None
        except OSError: return None
    def save_api_key(self,key):
        try:
            with open("key.txt","w",encoding="utf-8") as f: f.write(key.strip())
            return True
        except OSError: return False
    def launch_app(self,p): return False,"На ПК недоступно."
    def find_contacts(self,q): return []
    def dial_number(self,ph): print(f"[тест] звонок {ph}"); return True,"тест"

class AndroidPlatform:
    def __init__(self):
        from jnius import autoclass
        self.autoclass=autoclass
        self.activity=autoclass("org.kivy.android.PythonActivity").mActivity
        self.Intent=autoclass("android.content.Intent"); self.Uri=autoclass("android.net.Uri")
        self.memory_path=os.path.join(self.activity.getFilesDir().getAbsolutePath(),"yoshioka_memory.json")
        self.key_hint="Напиши в чат: GEMINI твой_ключ"
        self._tts=None; self._tts_ready=False; self._tts_listener=None
        self._init_tts(); self._request_permissions()
    def log(self,m): print("[Ёсиока]",m)
    def _request_permissions(self):
        try:
            from android.permissions import Permission,request_permissions
            request_permissions([Permission.READ_CONTACTS],lambda p,g:self.log("Разрешения: "+str(g)))
        except Exception as e: self.log("Контакты: "+str(e))
    def _init_tts(self):
        try:
            from jnius import PythonJavaClass,java_method
            TTS=self.autoclass("android.speech.tts.TextToSpeech"); Locale=self.autoclass("java.util.Locale"); owner=self
            class L(PythonJavaClass):
                __javainterfaces__=["android/speech/tts/TextToSpeech$OnInitListener"]; __javacontext__="app"
                @java_method("(I)V")
                def onInit(self,s):
                    if s==0:
                        owner._tts_ready=True
                        try: owner._tts.setLanguage(Locale("ru","RU"))
                        except Exception as e: owner.log("RU TTS: "+str(e))
                    else: owner.log("TTS init err "+str(s))
            self._tts_listener=L(); self._tts=TTS(self.activity,self._tts_listener)
        except Exception as e: self.log("TTS: "+str(e))
    def speak(self,t):
        if self._tts is None or not self._tts_ready: return
        try: self._tts.speak(t,1,None,"yoshioka")
        except Exception as e: self.log("TTS err: "+str(e))
    def get_api_key(self):
        k=os.environ.get("GEMINI_API_KEY")
        if k: return k
        path=os.path.join(self.activity.getFilesDir().getAbsolutePath(),"GEMINI_API_KEY.txt")
        try:
            with open(path,"r",encoding="utf-8") as f: return f.read().strip() or None
        except OSError: return None
    def save_api_key(self,key):
        path=os.path.join(self.activity.getFilesDir().getAbsolutePath(),"GEMINI_API_KEY.txt")
        try:
            with open(path,"w",encoding="utf-8") as f: f.write(key.strip()); return True
        except OSError as e: self.log("Ключ не сохранён: "+str(e)); return False
    def launch_app(self,p):
        try:
            pm=self.activity.getPackageManager(); it=pm.getLaunchIntentForPackage(p)
            if it is None: return False,f"{p} не найден"
            it.addFlags(0x10000000); self.activity.startActivity(it); return True,""
        except Exception as e: return False,str(e)
    def find_contacts(self,q):
        cur=None; found=[]
        try:
            from android.permissions import check_permission,Permission
            if not check_permission(Permission.READ_CONTACTS): return []
            Phone=self.autoclass("android.provider.ContactsContract$CommonDataKinds$Phone")
            cur=self.activity.getContentResolver().query(Phone.CONTENT_URI,None,None,None,None)
            if cur is None: return []
            ni=cur.getColumnIndex(Phone.DISPLAY_NAME); mi=cur.getColumnIndex(Phone.NUMBER)
            if ni<0 or mi<0: return []
            w=normalize(q); seen=set()
            while cur.moveToNext():
                nm=cur.getString(ni); nu=cur.getString(mi)
                if not nm or not nu: continue
                nn=normalize(nm)
                if w in nn or nn in w:
                    k=(nm,nu)
                    if k not in seen: seen.add(k); found.append({"name":str(nm),"number":str(nu)})
            return found[:10]
        except Exception as e: self.log("Контакты: "+str(e)); return []
        finally:
            if cur is not None:
                try: cur.close()
                except Exception: pass
    def dial_number(self,ph):
        try:
            act=self.Intent.ACTION_CALL if AUTO_CALL else self.Intent.ACTION_DIAL
            it=self.Intent(act,self.Uri.parse("tel:"+str(ph))); it.addFlags(0x10000000)
            self.activity.startActivity(it); return True,""
        except Exception as e: return False,str(e)

def make_platform():
    try:
        from jnius import autoclass; autoclass("android.os.Build"); return AndroidPlatform()
    except Exception: return DesktopPlatform()

def console_loop(bot,platform):
    print(f"{APP_NAME} {VERSION} — консоль."); print("выход, открой YouTube, позвони мама, запомни: факт, GEMINI ключ.")
    while True:
        try: t=input("ты > ").strip()
        except (EOFError,KeyboardInterrupt): print(); break
        if not t: continue
        a,ex=bot.handle(t); print(f"{APP_NAME} > {a}")
        if bot.voice_enabled: platform.speak(a)
        if ex: break

def asset_path(stem):
    base=os.path.dirname(os.path.abspath(__file__))
    for c in (stem+'.png',stem+'.jpg',stem+'.jpeg',stem+'.PNG',stem+'.JPG',stem+'.png.jpg'):
        p=os.path.join(base,c)
        if os.path.exists(p): return p
    return stem+'.png'

C={'sky':(0.84,0.91,0.95,1),'paper':(0.96,0.94,0.90,1),'accent':(0.88,0.54,0.24,1),
   'ink':(0.29,0.25,0.22,1),'ink_soft':(0.54,0.49,0.44,1),'bot':(1.00,0.99,0.97,1),'user':(0.98,0.90,0.71,1)}

def run_kivy(bot,platform):
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.graphics import Color,Rectangle,RoundedRectangle
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.image import Image
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput
    from kivy.uix.widget import Widget

    class Bubble(Label):
        def __init__(self,text,is_user=False,**kw):
            super().__init__(**kw); self.text=text
            self.size_hint_y=None; self.size_hint_x=None
            self.halign="right" if is_user else "left"; self.valign="middle"
            self.font_size="14sp"; self.color=C['ink']; self.padding=[dp(12),dp(10)]
            with self.canvas.before:
                Color(*(C['user'] if is_user else C['bot']))
                self.bg=RoundedRectangle(pos=self.pos,size=self.size,radius=[dp(14)])
            self.bind(pos=lambda i,p:setattr(i.bg,'pos',p))
            self.bind(size=lambda i,s:setattr(i.bg,'size',s))
            self.bind(width=lambda i,w:setattr(i,"text_size",(w-dp(24),None)))
            self.bind(texture_size=lambda i,s:setattr(i,"height",s[1]+dp(20)))

    class YoshiokaApp(App):
        def build(self):
            Window.softinput_mode="below_target"; Window.clearcolor=C['sky']
            root=BoxLayout(orientation="vertical",padding=0,spacing=0)
            with root.canvas.before:
                Color(1,1,1,1); self.background=Rectangle(source=asset_path('bg'),pos=root.pos,size=root.size)
            root.bind(pos=lambda i,p:setattr(self.background,'pos',p))
            root.bind(size=lambda i,s:setattr(self.background,'size',s))
            header=BoxLayout(size_hint_y=None,height=dp(64),padding=[dp(12),dp(8)],spacing=dp(10))
            with header.canvas.before:
                Color(*C['paper']); header.bg=RoundedRectangle(pos=header.pos,size=header.size,radius=[0,0,dp(16),dp(16)])
            header.bind(pos=lambda i,p:setattr(i.bg,'pos',p)); header.bind(size=lambda i,s:setattr(i.bg,'size',s))
            avatar=Image(source=asset_path('yoshioka'),size_hint=(None,None),size=(dp(40),dp(40)),allow_stretch=True,keep_ratio=True)
            with avatar.canvas.before:
                Color(1,1,1,1); avatar.frame=RoundedRectangle(pos=avatar.pos,size=avatar.size,radius=[dp(8)])
            avatar.bind(pos=lambda i,p:setattr(i.frame,'pos',p)); avatar.bind(size=lambda i,s:setattr(i.frame,'size',s))
            tbox=BoxLayout(orientation="vertical")
            tbox.add_widget(Label(text="Ёсиока",font_size="18sp",bold=True,color=C['ink'],halign="left",valign="middle"))
            tbox.add_widget(Label(text=f"онлайн · v{VERSION}",font_size="11sp",color=C['ink_soft'],halign="left",valign="middle"))
            header.add_widget(avatar); header.add_widget(tbox)
            self.scroll=ScrollView()
            self.chat_box=BoxLayout(orientation="vertical",padding=[dp(8),dp(10)],spacing=dp(6),size_hint_y=None)
            self.chat_box.bind(minimum_height=self.chat_box.setter('height'))
            self.scroll.add_widget(self.chat_box)
            row=BoxLayout(size_hint_y=None,height=dp(56),padding=[dp(8),dp(6)],spacing=dp(6))
            with row.canvas.before:
                Color(*C['paper']); row.bg=RoundedRectangle(pos=row.pos,size=row.size,radius=[dp(16),dp(16),0,0])
            row.bind(pos=lambda i,p:setattr(i.bg,'pos',p)); row.bind(size=lambda i,s:setattr(i.bg,'size',s))
            self.input=TextInput(multiline=False,hint_text="Напиши Ёсиоке...",font_size="14sp",background_color=C['paper'],
                foreground_color=C['ink'],cursor_color=C['accent'],hint_text_color=C['ink_soft'],padding=[dp(14),dp(10)])
            self.input.bind(on_text_validate=lambda *_:self.on_send())
            btn=Button(text=">",font_size="22sp",bold=True,size_hint=(None,None),size=(dp(44),dp(44)),
                background_color=C['accent'],color=(1,1,1,1))
            btn.bind(on_release=lambda *_:self.on_send())
            row.add_widget(self.input); row.add_widget(btn)
            root.add_widget(header); root.add_widget(self.scroll); root.add_widget(row)
            self.thinking=None
            hello=f"Привет! Я Ёсиока v{VERSION} 🌼"
            if not platform.get_api_key(): hello+="\n\n⚠ Нет ключа Gemini. Напиши: GEMINI твой_ключ"
            self.add(APP_NAME,hello,is_user=False)
            return root
        def add(self,who,text,is_user=False):
            b=Bubble(text,is_user=is_user); b.width=min(Window.width-dp(40),dp(420))
            line=BoxLayout(size_hint_y=None,padding=[dp(8),dp(4)]); line.bind(minimum_height=line.setter('height'))
            sp=Widget(size_hint_x=1)
            if is_user: line.add_widget(sp); line.add_widget(b)
            else: line.add_widget(b); line.add_widget(sp)
            self.chat_box.add_widget(line)
            Clock.schedule_once(lambda dt:self.scroll.scroll_to(line),0.15)
            return line
        def on_send(self):
            t=self.input.text.strip(); self.input.text=""
            Clock.schedule_once(lambda dt:setattr(self.input,"focus",True),0.1)
            if not t: return
            if t.upper().startswith("GEMINI"):
                key=t[6:].strip()
                if key:
                    if platform.save_api_key(key): self.add("Ёсиока","Ключ сохранён ✓",is_user=False)
                    else: self.add("Ёсиока","Не удалось сохранить ключ",is_user=False)
                return
            self.add("Ты",t,is_user=True)
            self.thinking=self.add("Ёсиока","Ёсиока думает...",is_user=False)
            threading.Thread(target=self.work,args=(t,),daemon=True).start()
        def work(self,t):
            a,ex=bot.handle(t); Clock.schedule_once(lambda dt:self.show_answer(a,ex))
        def show_answer(self,a,ex):
            if self.thinking is not None: self.chat_box.remove_widget(self.thinking); self.thinking=None
            self.add(APP_NAME,a,is_user=False)
            if bot.voice_enabled:
                try: platform.speak(a)
                except Exception: pass
            if ex: Clock.schedule_once(lambda dt:self.stop(),1)
    YoshiokaApp().run()

if __name__=="__main__":
    platform=make_platform(); bot=Yoshioka(platform)
    try:
        import kivy  # noqa
        run_kivy(bot,platform)
    except ImportError:
        console_loop(bot,platform)
