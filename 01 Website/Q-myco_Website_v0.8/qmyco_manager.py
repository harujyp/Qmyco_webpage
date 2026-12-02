from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
import json,sys,subprocess,webbrowser,urllib.request,urllib.error,urllib.parse,base64,threading,queue,zipfile,os
ROOT=Path(__file__).resolve().parent
# Exact legacy filenames only; never remove Atlas files, images, or user data.
def cleanup_gallery():
    removed=[];errors=[]
    for obsolete in ('gallery-link.js','gallery_bridge.py','atlas-data.js'):
        p=ROOT/obsolete
        try:
            if p.is_file() or p.is_symlink():p.unlink();removed.append(obsolete)
        except OSError as e:errors.append(f'{obsolete}: {e}')
    for p in (ROOT/'__pycache__').glob('gallery_bridge.*.pyc'):
        try:p.unlink();removed.append(p.name)
        except OSError as e:errors.append(str(e))
    return removed,errors
CFG=ROOT/'atlas-link.json'; LOCAL='http://127.0.0.1:8766'; ATLAS='http://127.0.0.1:8765'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
opener=urllib.request.build_opener(NoRedirect())
def api(base,path,auth=None,data=None,rev=None):
    headers={'Origin':base,'Accept':'application/json'}
    if auth:headers['Authorization']='Basic '+base64.b64encode((':'.join(auth)).encode()).decode()
    if data is not None:headers.update({'Content-Type':'application/json','If-Match':rev})
    req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data,ensure_ascii=True).encode(),headers=headers)
    with opener.open(req,timeout=45) as r:return json.load(r)
def good_atlas(p):return all((p/x).is_file() for x in ('atlas_server.py','data.json','manager.py')) and (p/'images').is_dir()
class Manager:
    def __init__(self,ui):
        self.ui=ui;ui.title('Q-myco 통합 관리 프로그램 v0.8');ui.geometry('790x680');self.p=None;self.children={};self.auth=None;self.remote=None;self.baseline=None;self.auto=False;self.busy=False;self.q=queue.Queue();self.path=tk.StringVar(value='연구용 도감 미연결');self.log=tk.StringVar(value='준비');self.url=tk.StringVar(value='https://');self.autovar=tk.BooleanVar(value=False)
        try:
            cfg=json.loads(CFG.read_text(encoding='utf8'));p=Path(cfg['atlas_folder']);self.url.set(cfg.get('online_url','https://'))
            if good_atlas(p):self.p=p;self.path.set(str(p))
        except Exception:pass
        f=ttk.Frame(ui,padding=22);f.pack(fill='both',expand=True);ttk.Label(f,text='Q-myco | Integrated Manager',font=('Calibri',22,'bold')).pack(anchor='w');ttk.Label(f,text='공식 홈페이지 · 연구용 도감 · Atlas Manager').pack(anchor='w',pady=(0,16))
        ttk.Label(f,textvariable=self.path,wraplength=650).pack(anchor='w');ttk.Button(f,text='연구용 도감 폴더 연결 / 변경',command=self.choose).pack(anchor='w',pady=8)
        for label,actions in [('로컬 실행',[('홈페이지',self.website),('연구용 도감',lambda:self.start('atlas')),('두 프로그램 실행',self.both),('Atlas Manager',self.atlas_manager)]),('관리',[('홈페이지 관리자',self.admin),('실행 서버 종료',self.stop),('온라인 배포 ZIP 생성',self.export),('공개용 도감 생성',self.public_atlas),('잔여 갤러리 파일 정리',self.cleanup)])]:
            ttk.Label(f,text=label,font=('Malgun Gothic',11,'bold')).pack(anchor='w',pady=(12,4));row=ttk.Frame(f);row.pack(fill='x');
            for title,fn in actions:ttk.Button(row,text=title,command=fn).pack(side='left',padx=(0,5))
        ttk.Separator(f).pack(fill='x',pady=15);ttk.Label(f,text='온라인 홈페이지 동기화 (HTTPS)',font=('Malgun Gothic',11,'bold')).pack(anchor='w');ttk.Entry(f,textvariable=self.url).pack(fill='x',pady=5);r=ttk.Frame(f);r.pack(fill='x');ttk.Button(r,text='계정 연결 / 기준 확인',command=self.connect).pack(side='left');ttk.Button(r,text='변경자료 업로드',command=self.sync).pack(side='left',padx=5);ttk.Button(r,text='온라인 → 로컬 가져오기',command=self.pull).pack(side='left');ttk.Checkbutton(f,text='저장 변경 자동 업로드 (15초 간격, 프로그램 실행 중)',variable=self.autovar,command=self.toggle).pack(anchor='w',pady=8);ttk.Label(f,textvariable=self.log,wraplength=650,foreground='#24513d').pack(anchor='w',pady=8);ui.after(150,self.poll);ui.after(15000,self.tick);ui.protocol('WM_DELETE_WINDOW',self.close);self.cleanup()
    def config(self):
        CFG.write_text(json.dumps({'atlas_folder':str(self.p) if self.p else '', 'online_url':self.url.get()},ensure_ascii=False,indent=2),encoding='utf8')
    def choose(self):
        p=filedialog.askdirectory(title='연구용 도감 폴더 선택')
        if p:
            if not good_atlas(Path(p)):messagebox.showerror('폴더 확인','atlas_server.py, manager.py, data.json, images가 있는 폴더를 선택하세요.');return
            self.p=Path(p);self.path.set(str(self.p));self.config()
    def start(self,key,open_browser=True):
        if key=='atlas' and not self.p:self.choose()
        if key=='atlas' and not self.p:return False
        folder,script,url=(ROOT,'website_server.py',LOCAL) if key=='website' else (self.p,'atlas_server.py',ATLAS)
        try:
            with urllib.request.urlopen(url+'/',timeout=.5) as r:pass
            if open_browser:webbrowser.open(url+'/')
            self.log.set('이미 실행 중: '+url);return True
        except Exception:pass
        try:
            args=[sys.executable,str(folder/script)]
            if key=='website' and not open_browser:args.append('--no-browser')
            self.children[key]=subprocess.Popen(args,cwd=folder,creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0));self.log.set('실행 요청: '+key);return True
        except OSError as e:messagebox.showerror('실행 실패',str(e));return False
    def cleanup(self):
        removed,errors=cleanup_gallery();self.log.set('갤러리 잔여 파일 정리: '+(', '.join(removed) or '없음'))
        if errors:messagebox.showwarning('정리 실패','\n'.join(errors))
    def website(self):
        if self.p:self.start('atlas',False)
        self.start('website')
    def public_atlas(self):
        if not self.p:self.choose()
        if self.p:subprocess.Popen([sys.executable,str(ROOT/'public_atlas.py'),str(self.p)],cwd=ROOT)
    def both(self):self.start('website');self.start('atlas')
    def atlas_manager(self):
        if not self.p:self.choose()
        if self.p:subprocess.Popen([sys.executable,str(self.p/'manager.py')],cwd=self.p,creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0))
    def admin(self):
        if self.start('website',False):self.ui.after(1300,lambda:webbrowser.open(LOCAL+'/admin.html'))
    def stop(self):
        for p in self.children.values():
            if p.poll() is None:p.terminate()
        self.children.clear();self.log.set('이 프로그램이 실행한 서버만 종료했습니다.')
    def export(self):
        if not messagebox.askyesno('공개 승인','현재 홈페이지 내용, 연구실적 및 배너 사진을 온라인 공개용으로 내보냅니다. 공개 권한을 확인했습니까? 연구용 도감 원본은 제외됩니다.'):return
        out=filedialog.asksaveasfilename(defaultextension='.zip',initialfile='Qmyco_Online_Deploy.zip',filetypes=[('ZIP','*.zip')]);
        if not out:return
        files=['index.html','research.html','admin.html','style.css','app.js','research.js','admin.js','content.js','defaults.js','slides.js','research-data.js','website-content.js','website_server.py','Caddyfile.example','ONLINE_SETUP.txt']
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            for name in files:z.write(ROOT/name,name)
            from website_server import state, read_assignment
            names={'logo.png','logo-green.png'}
            for slide in state()['slides']+read_assignment('defaults.js','QDefaults')['slides']:
                if slide['src'].startswith('assets/'):names.add(Path(slide['src']).name)
            for name in names:z.write(ROOT/'assets'/name,'assets/'+name)
        self.log.set('온라인 배포 패키지 생성: '+out)
    def worker(self,fn):
        if self.busy:return
        self.busy=True
        def run():
            try:self.q.put(('ok',fn()))
            except Exception as e:self.q.put(('error',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def connect(self):
        if self.busy:return
        u=self.url.get().strip().rstrip('/');p=urllib.parse.urlsplit(u)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.path or p.query or p.fragment:messagebox.showerror('주소 확인','https://도메인 형식으로 입력하세요.');return
        user=simpledialog.askstring('관리자 인증','계정 이름:');pw=simpledialog.askstring('관리자 인증','비밀번호:',show='*') if user else None
        if not user or not pw:return
        self.autovar.set(False);self.auto=False;self.baseline=None;self.remote=u;self.auth=(user,pw);self.config()
        self.worker(lambda:('connect',api(LOCAL,'/api/state'),api(u,'/api/state',self.auth)))
    def sync(self):
        if self.busy:return
        if not self.baseline: self.log.set('계정 연결 및 기준 확인이 먼저 필요합니다.');return
        def work():
            l=api(LOCAL,'/api/state');r=api(self.remote,'/api/state',self.auth)
            if r['revision']!=self.baseline:raise RuntimeError('온라인 변경 감지: 자동 업로드 중단. 온라인 자료 가져오기 또는 백업 후 계정 재연결 필요.')
            d={k:v for k,v in l['data'].items() if k not in ('version','hero') and v!=r['data'].get(k)}
            if not d:return ('synced',r['revision'],'변경 없음 · 전송 생략')
            res=api(self.remote,'/api/sync',self.auth,d,r['revision']);return ('synced',res['revision'],'업로드 완료: '+', '.join(d))
        self.worker(work)
    def pull(self):
        if not self.auth or self.busy:return
        if not messagebox.askyesno('온라인 자료 가져오기','로컬 홈페이지 내용을 온라인 자료로 교체합니다. 먼저 관리자 백업을 저장했습니까?'):return
        self.autovar.set(False);self.auto=False
        def work():
            l=api(LOCAL,'/api/state');r=api(self.remote,'/api/state',self.auth);api(LOCAL,'/api/save',data=r['data'],rev=l['revision']);return ('synced',r['revision'],'온라인 자료를 로컬에 저장했습니다.')
        self.worker(work)
    def toggle(self):
        if self.autovar.get() and (not self.baseline or not messagebox.askyesno('자동 공개','앞으로 저장되는 홈페이지 문구, 논문, 연구과제 및 배너 변경자료를 자동 공개합니다. 진행할까요?')):self.autovar.set(False)
        self.auto=self.autovar.get()
        if self.auto:self.sync()
    def tick(self):
        if self.auto:self.sync()
        self.ui.after(15000,self.tick)
    def poll(self):
        try:
            kind,v=self.q.get_nowait();self.busy=False
            if kind=='error':self.auto=False;self.autovar.set(False);self.log.set('중단: '+v)
            elif v[0]=='connect':
                _,l,r=v
                if l['revision']==r['revision']:self.baseline=r['revision'];self.log.set('인증 성공 · 로컬/온라인 일치')
                elif messagebox.askyesno('자료 불일치','로컬과 온라인 자료가 다릅니다. 온라인 자료를 로컬 기준으로 교체할 수 있도록 승인하시겠습니까? 아니오를 선택하면 업로드하지 않습니다.'):self.baseline=r['revision'];self.log.set('인증 성공 · 수동 업로드로 반영 가능')
                else:self.log.set('인증 성공 · 자료 불일치. 온라인 자료 가져오기 가능')
            else:self.baseline=v[1];self.log.set(v[2])
        except queue.Empty:pass
        self.ui.after(150,self.poll)
    def close(self):
        if self.busy:messagebox.showinfo('진행 중','동기화 작업이 끝난 뒤 종료하세요.');return
        self.auth=None;self.ui.destroy()
if __name__=='__main__':
    ui=tk.Tk();Manager(ui);ui.mainloop()
