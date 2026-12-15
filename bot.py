"""NEXORA · Telegram Bot API, Python 3.9+. No external dependencies."""
import sqlite3
import getpass, json, os, re, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
ITEMS = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
PRICES = {k: ("Бот" if n < 6 else "Mini App", name, price)
          for n, (k, name, _, price, *_) in enumerate(ITEMS)}
BUTTON = "Открыть NEXORA"
CONTACT = "https://t.me/neksoradev"
def rub(n):
    return f"{n:,} ₽".replace(",", " ")

class ApiError(Exception):
    pass

def api(method, **params):
    req = Request("https://api.telegram.org/bot" + TOKEN + "/" + method,
                  data=json.dumps(params).encode(),headers={"Content-Type":"application/json"})
    try:
        with urlopen(req, timeout=45) as res:
            return json.load(res)["result"]
    except HTTPError as e:
        if e.code == 429:
            wait=json.loads(e.read()).get("parameters",{}).get("retry_after",5)
            time.sleep(min(wait,120))
        raise ApiError(e.code) from None

def send(chat, text, **kw):
    return api("sendMessage", chat_id=chat, text=text, **kw)

EN={r[0]:(r[4],r[6]) for r in ITEMS}
def language(uid, fallback="ru", change=None):
    with DB:
        DB.execute("CREATE TABLE IF NOT EXISTS languages(uid INTEGER PRIMARY KEY,lang TEXT)")
        if change in ("en","ru"):
            DB.execute("INSERT OR REPLACE INTO languages VALUES (?,?)",(uid,change))
        row=DB.execute("SELECT lang FROM languages WHERE uid=?",(uid,)).fetchone()
    return row[0] if row else fallback

def keyboard(en=False):
    from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode
    url=urlsplit(URL)
    query=dict(parse_qsl(url.query))
    query["lang"]="en" if en else "ru"
    link=urlunsplit(url._replace(query=urlencode(query)))
    return dict(resize_keyboard=True,keyboard=[
        [dict(text="Open NEXORA" if en else BUTTON,web_app=dict(url=link))],
        [dict(text="Prices" if en else "Цены"),dict(text="Contact" if en else "Связаться")], [dict(text="Русский" if en else "English")]])

def parse(raw):
    try:
        data=json.loads(raw)
        if not isinstance(data,dict) or data.get("v")!=1 or data.get("consent") is not True:
            return None
        task=data["task"].strip() if isinstance(data["task"],str) else ""
        if not 5<=len(task)<=500 or any(ord(c)<32 and c not in "\r\n\t" for c in task):
            return None
        if data["id"]=="idea":
            return ("EN" if data.get("lang")=="en" else "RU")+" · Своя задача · нужна оценка\n\n"+task
        kind,name,price=PRICES[data["id"]]
        if data.get("lang")=="en":
            title,usd=EN[data["id"]]
            return f"EN · {kind} · {title}\nОт ${usd} · аванс 40% от ${usd*.4:.2f}\n\nЗадача клиента\n{task}"
        return f"{kind} · {name}\nОт {rub(price)} · аванс 40% от {rub(price*2//5)}\n\nЗадача клиента\n{task}"
    except (ValueError,TypeError,KeyError,RecursionError):
        return None

def recipient():
    raw=os.getenv("OWNER_ID","").strip()
    if re.fullmatch(r"[1-9][0-9]{0,15}",raw) and int(raw)<2**52:
        return int(raw)
    if raw:
        print("Проверьте OWNER_ID. Пока доступна отправка вручную.")
    return None

def draft(uid,payload,en,failed=False):
    data=json.loads(payload["data"])
    key=data["id"]
    if key=="idea":
        label="Custom project" if en else "Своя задача"
    else:
        kind,name,price=PRICES[key]
        title,usd=EN[key]
        label=(("Bot" if kind=="Бот" else kind)+f" · {title} · from ${usd}" if en
               else f"{kind} · {name} · от {rub(price)}")
    msg=("Hi Andrey! I’d like to discuss a project." if en else "Андрей, здравствуйте! Хочу обсудить проект.")
    msg+="\n"+label+"\n\n"+data["task"].strip()
    # Do not put customer details into URLs.
    send(uid,msg,link_preview_options={"is_disabled":True})
    notice=(("Delivery not confirmed." if failed else "Draft ready. Nothing has been sent yet.")+
            " Forward the message above to @neksoradev or copy it into the chat and press Send." if en else
            ("Доставка не подтверждена." if failed else "Черновик готов. Заявка ещё не отправлена.")+
            " Перешлите сообщение выше Андрею (@neksoradev) или скопируйте его в чат и нажмите «Отправить».")
    buttons=[[dict(text="Message Andrey" if en else "Написать Андрею",url=CONTACT)]]
    return send(uid,notice,reply_markup=dict(inline_keyboard=buttons))

def handle(m):
    chat=m.get("chat",{})
    if chat.get("type")!="private" or chat.get("id")!=m.get("from",{}).get("id"):
        return
    uid=chat["id"]
    text=m.get("text","").strip()
    fallback="en" if (m["from"].get("language_code") or "ru").startswith("en") else "ru"
    change={"English":"en","Русский":"ru","/en":"en","/ru":"ru"}.get(text)
    en=language(uid,fallback,change)=="en"
    if text=="/id":
        return send(uid,("Your Telegram ID — " if en else "Ваш Telegram ID — ")+str(uid))
    if text=="/language":
        return send(uid,"Выберите язык / Choose a language",reply_markup=dict(resize_keyboard=True,keyboard=[[dict(text="Русский"),dict(text="English")]]))
    if uid==OWNER and not change and text and not text.startswith("/") and m.get("reply_to_message"):
        parent=m["reply_to_message"]["message_id"]
        dest=DB.execute("SELECT uid FROM routes WHERE msg=? AND created>CAST(strftime('%s','now') AS INTEGER)-2592000",(parent,)).fetchone()
        if not dest:
            return send(uid,"Ответьте на исходную заявку за последние 30 дней.")
        if len(text)>1500:return send(uid,"Сократите ответ до 1500 символов.")
        try:
            send(dest[0],("Reply from Andrey" if language(dest[0])=="en" else "Ответ от Андрея")+" · NEXORA DEV\n\n"+text)
        except (ApiError,OSError,ValueError):
            return send(uid,"Доставку ответа подтвердить не удалось.")
        return send(uid,"Ответ отправлен клиенту.")
    if "web_app_data" in m:
        payload=m["web_app_data"]
        order=parse(payload.get("data","")) if payload.get("button_text")in (BUTTON,"Open NEXORA") else None
        if not order:
            return send(uid,"Please reopen the app via /start and try again." if en else "Не удалось прочитать заявку. Откройте приложение заново через /start.")
        if time.monotonic()-last.get(uid,-100)<30:
            return send(uid,"Please wait 30 seconds before sending another request." if en else "Подождите 30 секунд перед следующей заявкой.")
        locale=json.loads(payload["data"]).get("lang")
        en=language(uid,"en" if en else "ru",locale if locale in ("en","ru") else "en" if en else "ru")=="en"
        if OWNER is None:
            last[uid]=time.monotonic()
            return draft(uid,payload,en)
        user=m["from"].get("username")
        who="@"+user if user else "без @имени"
        number=str(m["message_id"])
        try:
            sent=send(OWNER,f"Новая заявка № {number}\nКлиент {who} · ответьте на это сообщение текстом\n\n"+order,
                      link_preview_options={"is_disabled":True})
            with DB:
                DB.execute("INSERT OR REPLACE INTO routes(msg,uid,created) VALUES(?,?,?)",
                           (sent["message_id"],uid,int(time.time())))
        except (ApiError,OSError,ValueError,sqlite3.Error):
            return draft(uid,payload,en,failed=True)
        last[uid]=time.monotonic()
        return send(uid,f"Request #{number} sent to Andrey. We’ll agree on the price and timeline before the deposit. Contact me at "+CONTACT if en else f"Заявка № {number} передана Андрею. Стоимость и срок согласуем до аванса. Для прямой связи — "+CONTACT,reply_markup=keyboard(en))
    if text in ("Цены","Prices","/prices"):
        lines = ([
            f"Telegram bots from ${ITEMS[0][6]} · Mini Apps from ${ITEMS[6][6]}",
            "For example, the simplest bot asks up to three questions and sends the answers to one chat.",
            "Sample budgets"
        ] if en else [
            f"Разработка бота — от {rub(ITEMS[0][3])}. Мини-приложение — от {rub(ITEMS[6][3])}.",
            "За стартовую цену бот задаст клиенту до трёх вопросов и пришлёт вам ответы одним сообщением.",
            "Примеры для ориентира"
        ])
        for i in [1,2,4]:
            _,name,_,price,title,_,usd=ITEMS[i]
            lines[-1]+=f"\n• {title} — from ${usd}" if en else f"\n• {name} — от {rub(price)}"
        lines.append("The price depends on what customers can do, what your team needs and which services we connect. Tap Open NEXORA and describe your idea. I’ll quote the price and timeline for free before you decide." if en else "Цена зависит от того, что делает клиент, какие действия нужны сотрудникам и какие сервисы подключаем. Нажмите «Открыть NEXORA» и опишите задачу своими словами. Бесплатно оценю стоимость и срок до начала работы.")
        return send(uid,"\n\n".join(lines),reply_markup=keyboard(en))
    if text in ("Связаться","Contact","/contact"):
        return send(uid,"Andrey · NEXORA DEV\n"+CONTACT if en else "Андрей · NEXORA DEV\n"+CONTACT,reply_markup=keyboard(en))
    intro = ("Hi, I’m Andrey. I build Telegram bots and Mini Apps. What would you like to make easier?\n\nBots start at $24. Tap Open NEXORA and tell me what you need in your own words. I’ll suggest a solution and estimate the price and timeline for free." if en else
             "Привет! Я Андрей. Разрабатываю ботов и мини-приложения для Telegram. Какую задачу хотите упростить?\n\nБоты — от 1 990 ₽. Нажмите «Открыть NEXORA» и расскажите, как всё должно работать. Я предложу решение и бесплатно оценю стоимость и срок.")
    return send(uid,intro,reply_markup=keyboard(en))

def main():
    global TOKEN,URL,OWNER,DB
    TOKEN=os.getenv("BOT_TOKEN") or getpass.getpass("Токен нового бота от BotFather (ввод скрыт): ").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+",TOKEN):
        print("Проверьте формат токена.");return
    me=api("getMe")
    if api("getWebhookInfo").get("url"):
        print("Этот бот уже подключён к другому сервису. Используйте нового бота.");return
    URL=(os.getenv("APP_URL") or input("Публичная HTTPS-ссылка на приложение: ")).strip()
    u=urlparse(URL)
    if u.scheme!="https" or not u.hostname or u.username or any(c.isspace() for c in URL):
        print("Нужен адрес вида https://example.netlify.app/");return
    state=Path.home()/".nexora-mini"
    state.mkdir(exist_ok=True,mode=0o700)
    DB=sqlite3.connect(state/(str(me["id"])+".sqlite3"))
    with DB:
        DB.execute("CREATE TABLE IF NOT EXISTS routes(msg INTEGER PRIMARY KEY,uid INTEGER,created INTEGER)")
        DB.execute("DELETE FROM routes WHERE created<?",(int(time.time())-2592000,))
    OWNER=recipient()
    print("Бот https://t.me/"+me["username"],flush=True)
    print("Автоотправка заявок включена." if OWNER else "Меню открыто. Заявки через личный чат @neksoradev.",flush=True)
    api("setMyCommands",language_code="en",commands=[dict(command=k,description=v) for k,v in [("start","Open menu"),("prices","View prices"),("contact","Contact Andrey"),("language","Change language")]])
    api("setMyCommands",commands=[dict(command=k,description=v) for k,v in [
        ("start","Открыть меню"),("prices","Посмотреть цены"),("contact","Написать Андрею"),("language","Русский / English")]])
    offset=0
    while True:
        try:
            updates=api("getUpdates",offset=offset,timeout=25,allowed_updates=["message"])
            for update in updates:
                offset=update["update_id"]+1
                try:
                    handle(update.get("message",{}))
                except (ApiError,OSError,ValueError):
                    print("Не удалось ответить. Проверьте соединение и доступность личного чата.")
        except ApiError as e:
            if e.args[0] in (401,404,409):raise
            time.sleep(5)
        except (OSError,ValueError):
            print("Связь прервалась, повтор через 5 секунд.");time.sleep(5)

last={}
if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:print("Бот остановлен.")
    except ApiError as e:print("Ошибка Telegram",e.args[0],"Проверьте токен и убедитесь, что не запущена вторая копия.")
    except (ValueError,OSError,EOFError,sqlite3.Error):print("Проверьте подключение, адрес приложения и доступ к домашней папке.")
