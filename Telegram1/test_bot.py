import bot,sqlite3,json,tempfile
from pathlib import Path
from types import SimpleNamespace
def run():
    bot.URL='https://example.org'
    bot.CODE='secret'
    bot.OWNER=None
    bot.DB=sqlite3.connect(':memory:')
    bot.DB.execute('CREATE TABLE routes(msg INTEGER PRIMARY KEY,uid INTEGER,created INTEGER)')
    log=[]
    def mock(uid,text,**options):
        log.append((uid,text,options))
        return {"message_id":len(log)}
    bot.send=mock
    def handle(uid=123,text="",**more):
        bot.handle({"chat":{"type":"private","id":uid},"from":{"id":uid},"text":text,"message_id":10,**more})
    with tempfile.TemporaryDirectory() as folder:
        bot.OWNER_FILE=Path(folder)/"id.txt"
        handle(text="/pair bad")
        assert not bot.OWNER_FILE.exists()
        handle(99,"/pair secret")
        bot.OWNER=int(bot.OWNER_FILE.read_text())
        assert bot.OWNER==99
        handle(text="/pair secret")
        assert bot.OWNER_FILE.read_text()=="99"
        handle(text="/start")
        assert log[-1][2]['reply_markup']['keyboard'][0][0]['web_app']['url']==bot.URL+'?lang=ru'
        for key,(kind,title,p) in bot.PRICES.items():
            body=dict(v=1,id=key,consent=True,task="Нужна запись",price=1)
            assert bot.rub(p) in bot.parse(json.dumps(body))
        for bad in ['bad','[]','{}','null','{"id":[]}',json.dumps(dict(body,consent=False))]:
            assert bot.parse(bad) is None
        payload={"button_text":bot.BUTTON,"data":json.dumps(body)}
        handle(web_app_data=payload)
        assert log[-2][0]==99 and log[-1][0]==123 and 'передана' in log[-1][1]
        parent=len(log)-1
        handle(web_app_data=payload)
        assert 'Подождите' in log[-1][1]
        handle(888,"Кто",reply_to_message={"message_id":parent})
        assert log[-1][0]==888
        handle(99,"Уточним детали",reply_to_message={"message_id":parent})
        assert log[-2][0]==123 and 'Уточним' in log[-2][1]
        handle(99,"Неизвестный",reply_to_message={"message_id":42})
        assert log[-1][0]==99
        handle(211,"English")
        assert "lang=en" in log[-1][2]["reply_markup"]["keyboard"][0][0]["web_app"]["url"]
        handle(211,"/prices")
        assert "from $24" in log[-1][1] and "from $84" in log[-1][1]
        for k,(_,usd) in bot.EN.items():
            body=dict(v=1,id=k,consent=True,task="Build me a shop",lang="en",price=1)
            assert f"${usd} " in bot.parse(json.dumps(body))
        handle(211,web_app_data={"button_text":"Open NEXORA","data":json.dumps(body)})
        assert log[-2][0]==99 and "$180" in log[-2][1] and "sent to Andrey" in log[-1][1]
        handle(99,"Got it",reply_to_message={"message_id":len(log)-1})
        assert log[-2][0]==211 and "Reply from Andrey" in log[-2][1]
        handle(211,"Русский")
        handle(211,"/prices")
        assert "1 990 ₽" in log[-1][1]
        for lang in ("ru","en"):
            idea=dict(v=1,id="idea",lang=lang,task="Schedule visits",consent=True,price=7)
            report=bot.parse(json.dumps(idea))
            assert lang.upper() in report and "Schedule visits" in report and "7" not in report
            assert not bot.parse(json.dumps(dict(idea,consent=False)))
        bot.DB.close()
        print('OK · владелец, меню, 13 цен, приём заявок, повтор, ответ владельца')
if __name__=='__main__':run()
