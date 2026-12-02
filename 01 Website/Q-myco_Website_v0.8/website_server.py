from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json, re, os, tempfile, threading, webbrowser
ROOT=Path(__file__).resolve().parent
HOST='127.0.0.1:8766'
LOCK=threading.Lock()

def validate(d):
    if not isinstance(d,dict) or d.get('version') not in (1,2,3): raise ValueError('Invalid schema')
    out={'version':d['version']}
    for group, keys, required in [('projects',['title','org','category','role'],['title','org','category','role']),('papers',['title','journal','volume','doi','category','role'],['title','journal','category','role'])]:
        rows=d.get(group)
        if not isinstance(rows,list) or len(rows)>20000: raise ValueError('Invalid records')
        out[group]=[]
        for r in rows:
            if not isinstance(r,dict) or type(r.get('year')) is not int or not 1900<=r['year']<=2100: raise ValueError('Invalid year')
            item={'year':r['year']}
            for k in keys:
                v=r.get(k,'')
                if not isinstance(v,str) or len(v)>20000 or (k in required and not v.strip()): raise ValueError('Invalid field: '+k)
                item[k]=v
            if group=='papers':
                a=r.get('authors')
                if not isinstance(a,list) or not a or not all(isinstance(x,str) and x.strip() and len(x)<1000 for x in a): raise ValueError('Invalid authors')
                item['authors']=a
                if item['doi'] and not re.fullmatch(r'10\.\d{4,9}/\S+',item['doi']): raise ValueError('Invalid DOI')
            out[group].append(item)
    h=d.get('hero',{}); src=h.get('src',''); caption=h.get('caption','')
    if not isinstance(src,str) or not isinstance(caption,str) or len(caption)>300 or not (re.fullmatch(r'assets/[\w-]+\.jpg',src) and (ROOT/src).is_file() or re.fullmatch(r'data:image/jpeg;base64,[A-Za-z0-9+/=]+',src)) or len(src)>8*1024*1024: raise ValueError('Invalid photo')
    out['hero']={'src':src,'caption':caption}
    if d['version'] in (2,3):
        def text_fields(obj,keys):
            if not isinstance(obj,dict): raise ValueError('Invalid text')
            result={}
            for k in keys:
                v=obj.get(k)
                if not isinstance(v,str) or len(v)>20000: raise ValueError('Invalid text: '+k)
                result[k]=v
            return result
        out['about']=text_fields(d.get('about'),['title','body','note'])
        services=d.get('services')
        if not isinstance(services,list) or len(services)!=5: raise ValueError('Invalid services')
        out['services']=[text_fields(x,['label','title','body']) for x in services]
        slides=d.get('slides')
        if not isinstance(slides,list) or not 1<=len(slides)<=10: raise ValueError('Invalid slides')
        out['slides']=[]
        for h in slides:
            if not isinstance(h,dict): raise ValueError('Invalid slide')
            src=h.get('src',''); caption=h.get('caption','')
            if not isinstance(src,str) or not isinstance(caption,str) or len(caption)>300 or len(src)>8*1024*1024 or not (re.fullmatch(r'assets/[\w-]+\.jpg',src) and (ROOT/src).is_file() or re.fullmatch(r'data:image/jpeg;base64,[A-Za-z0-9+/=]+',src)): raise ValueError('Invalid slide photo')
            out['slides'].append({'src':src,'caption':caption})
        interval=d.get('interval')
        if type(interval) is not int or not 3<=interval<=30: raise ValueError('Invalid interval')
        out['interval']=interval
        out['hero']=out['slides'][0]
    if d["version"]==3:
        b=d.get("banner",{}); out["banner"]={}
        for k in ("slogan","lead"):
            v=b.get(k);
            if not isinstance(v,str) or len(v)>500: raise ValueError("Invalid banner text")
            out["banner"][k]=v
        for k,lo,hi in (("size",28,100),("height",320,900)):
            v=b.get(k);
            if type(v) is not int or not lo<=v<=hi: raise ValueError("Invalid banner dimensions")
            out["banner"][k]=v
    return out

import hashlib,hmac,sys
from urllib.parse import urlsplit
ONLINE='--online' in sys.argv
DOMAIN=os.environ.get('QMYCO_DOMAIN','') if ONLINE else HOST
SECRET=os.environ.get('QMYCO_PROXY_SECRET','') if ONLINE else ''
ORIGIN=('https://' if ONLINE else 'http://')+DOMAIN
if ONLINE and (not re.fullmatch(r'[A-Za-z0-9.-]+',DOMAIN) or len(SECRET)<32): raise RuntimeError('Set QMYCO_DOMAIN and strong QMYCO_PROXY_SECRET')
TARGET=ROOT/'website-content.js'
PUBLIC={'/','/index.html','/research.html','/style.css','/app.js','/research-data.js','/research.js','/website-content.js','/content.js','/defaults.js','/slides.js'}
PRIVATE={'/admin.html','/admin.js','/api/state','/api/save','/api/sync'}
def read_assignment(name,key):
    t=(ROOT/name).read_text(encoding='utf-8'); m=re.search(r'window\.'+key+r'\s*=\s*',t)
    return json.JSONDecoder().raw_decode(t[m.end():])[0]
def state():
    raw=read_assignment('website-content.js','QMYCO_SAVED')
    d=read_assignment('defaults.js','QDefaults')
    c=raw or {'projects':read_assignment('research-data.js','PROJECTS'),'papers':read_assignment('research-data.js','PUBLICATIONS')}
    c={**d,**c,'banner':{**d['banner'],**c.get('banner',{})},'version':3}
    if raw and 'slides' not in raw and 'hero' in raw: c['slides']=[raw['hero']]+[x for x in d['slides'] if x['src']!=raw['hero']['src']]
    c['hero']=c['slides'][0]
    if c['about']['note']=='대표 박재영 · 서울대학교 생명과학부 이학박사 · 회사 소개 자료(2017) 및 연구 참여 지원서 기준': c['about']['note']=''
    return validate(c)
def revision(d): return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()
def save(d):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=ROOT,delete=False) as f:
        temp=Path(f.name);f.write('window.QMYCO_SAVED = '+json.dumps(d,ensure_ascii=True,indent=2)+';\n')
    try: os.replace(temp,TARGET)
    finally: temp.unlink(missing_ok=True)
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT),**kw)
    def end_headers(self):
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','same-origin');super().end_headers()
    def permitted(self,path):
        if self.headers.get('Host')!=DOMAIN:return False
        if not ONLINE and (self.headers.get('X-Forwarded-For') or self.headers.get('X-Forwarded-Proto')):return False
        if ONLINE and path in PRIVATE:return hmac.compare_digest(self.headers.get('X-Qmyco-Proxy',''),SECRET)
        return True
    def reply(self,code,data,ctype='application/json; charset=utf-8',rev=None):
        b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=True).encode();self.send_response(code);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(b)))
        if rev:self.send_header('X-Qmyco-Revision',rev)
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(b)
    def do_HEAD(self):self.do_GET()
    def do_GET(self):
        path=urlsplit(self.path).path
        if not self.permitted(path):self.send_error(403);return
        if path=='/api/public-config':
            url=os.environ.get('QMYCO_PUBLIC_ATLAS','') if ONLINE else 'http://127.0.0.1:8765/'
            if ONLINE and not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::443)?(?:/[^\s]*)?',url):url=''
            self.reply(200,{'atlas':url,'mode':'public' if ONLINE else 'research'});return
        if path in ('/api/state','/website-content.js'):
            with LOCK:d=state();r=revision(d)
            if path=='/api/state':self.reply(200,{'data':d,'revision':r});return
            self.reply(200,('window.QMYCO_SAVED = '+json.dumps(d,ensure_ascii=True)+';\nwindow.QRevision = '+json.dumps(r)+';\n').encode(),'application/javascript; charset=utf-8',r);return
        if path not in PUBLIC|PRIVATE or path.startswith('/api/'):
            if not re.fullmatch(r'/assets/[A-Za-z0-9_-]+\.(jpg|png)',path):self.send_error(404);return
        for key in ('If-Modified-Since','If-None-Match'):
            if key in self.headers:del self.headers[key]
        super().do_GET() if self.command=='GET' else super().do_HEAD()
    def do_POST(self):
        path=urlsplit(self.path).path
        if path not in ('/api/save','/api/sync') or not self.permitted(path) or self.headers.get('Origin')!=ORIGIN or self.headers.get_content_type()!='application/json':self.send_error(403);return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=64*1024*1024:raise ValueError('Invalid payload size')
            incoming=json.loads(self.rfile.read(n))
            with LOCK:
                old=state();r=revision(old)
                if self.headers.get('If-Match')!=r:self.reply(409,{'error':'다른 곳에서 변경됨. 새로고침 또는 동기화 충돌 해결 필요.'});return
                if path=='/api/sync':
                    if not isinstance(incoming,dict) or not set(incoming)<=set(old)-{'version','hero'}:raise ValueError('Invalid delta')
                    incoming={**old,**incoming};incoming['hero']=incoming['slides'][0]
                d=validate(incoming);save(d);r=revision(d)
            self.reply(200,{'revision':r},rev=r)
        except (ValueError,TypeError,AttributeError,KeyError,IndexError) as e:self.send_error(400,str(e))
        except OSError:self.send_error(500,'Could not write content')
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8766),Handler)
    print('Q-myco Website v0.8: '+ORIGIN+'/',flush=True)
    if not ONLINE and '--no-browser' not in sys.argv:threading.Timer(.4,lambda:webbrowser.open(ORIGIN+'/')).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
