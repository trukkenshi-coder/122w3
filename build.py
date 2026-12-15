from pathlib import Path
import base64,json
p=Path(__file__).resolve().parent
h=(p/'page.html').read_text(encoding="utf-8").replace('CATALOG_DATA',json.dumps(json.loads((p/'catalog.json').read_text(encoding="utf-8")),ensure_ascii=False).replace('<',r'\u003c'))
(p/'web/index.html').write_text(h, encoding="utf-8")
h=h.replace('<script src="https://telegram.org/js/telegram-web-app.js?59"></script>','')
for f in (p/'web').iterdir():
    if f.suffix not in ['.woff2','.webp']:continue
    typ='font/woff2' if f.suffix=='.woff2' else 'image/webp'
    h=h.replace(f.name,'data:'+typ+';base64,'+base64.b64encode(f.read_bytes()).decode())
h=h.replace('</body>', '<pre hidden>'+(p/'web/Onest-OFL.txt').read_text(encoding="utf-8")+'</pre></body>')
(p/'Preview.html').write_text(h, encoding="utf-8")
