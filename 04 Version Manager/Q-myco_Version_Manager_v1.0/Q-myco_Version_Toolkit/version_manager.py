from pathlib import Path
import hashlib,json,datetime,shutil,tempfile,os
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
ROOT=Path(__file__).resolve().parent
M=json.loads((ROOT/'release-manifest.json').read_text(encoding='utf8'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def check(folder,files):
    return [(n,'missing' if not (folder/n).is_file() else 'modified') for n,h in files.items() if digest(folder/n)!=h]
def install(folder):
    for n in ('data.json','atlas_server.py','manager.py'):
        if not (folder/n).is_file():raise ValueError('연구용 도감 폴더를 선택하세요: '+n)
    if not (folder/'images').is_dir():raise ValueError('images 폴더 없음')
    target=folder/'index.html'; payload=ROOT/'index-v0.9.4.html'
    if digest(payload)!=M['atlas_new_index_sha256']:raise ValueError('패치 파일 해시 불일치')
    if digest(target)==M['atlas_new_index_sha256']:return '이미 v0.9.4 적용됨'
    diff=check(folder,M['atlas_expected_base'])
    if diff:raise ValueError('기준 v0.9.2 badge 파일과 불일치. 자동 적용 중단: '+str(diff))
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'); backup=folder/'_version_backups'/stamp;backup.mkdir(parents=True);shutil.copy2(target,backup/'index.html')
    f=tempfile.NamedTemporaryFile(dir=folder,delete=False);tmp=Path(f.name)
    try:
        with f:f.write(payload.read_bytes())
        os.replace(tmp,target)
    finally:tmp.unlink(missing_ok=True)
    return '적용 완료. 복원용 원본: '+str(backup/'index.html')
def main():
    ui=tk.Tk();ui.title('Q-myco Version Manager 1.0');ui.geometry('760x480');f=ttk.Frame(ui,padding=16);f.pack(fill='both',expand=True)
    ttk.Label(f,text='Q-myco | Version Manager',font=('Calibri',22,'bold')).pack(anchor='w');ttk.Label(f,text='Website v0.8 / Research Atlas v0.9.4').pack(anchor='w')
    output=tk.Text(f,wrap='word',height=16);output.pack(side='bottom',fill='both',expand=True,pady=10)
    def log(s):output.delete('1.0','end');output.insert('end',s)
    def pick(title):
        s=filedialog.askdirectory(title=title);return Path(s) if s else None
    def website():
        p=pick('공식 홈페이지 폴더');
        if p:
            d=check(p,M['website_files']);log('Website v0.8 기준 코드/기본 자산 검사\n'+('일치' if not d else '\n'.join(n+': '+v for n,v in d))+'\nwebsite-content.js는 사용자 수정자료로 검사 제외. 변경 파일은 자동 삭제/복원하지 않습니다.')
    def atlas():
        p=pick('연구용 도감 폴더');
        if p:
            expected=dict(M['atlas_expected_base']);h=digest(p/'index.html');version='v0.9.4' if h==M['atlas_new_index_sha256'] else 'v0.9.2 badge' if h==expected['index.html'] else '미확인/사용자 변경';
            if version=='v0.9.4':expected['index.html']=M['atlas_new_index_sha256']
            d=check(p,expected);log('Research Atlas 화면 버전: '+version+'\n'+('검사 대상 파일 일치' if not d else '\n'.join(n+': '+v for n,v in d))+'\n데이터, 서버, 기타 패치 적용 상태는 별도 확인 필요.')
    def update():
        p=pick('연구용 도감 폴더');
        if p and messagebox.askyesno('업데이트','도감 서버를 종료했고 백업을 완료했습니까? 기준 파일 일치 시 index.html만 교체합니다.'):
            try:log(install(p))
            except Exception as e:log('중단: '+str(e))
    for t,fn in [('홈페이지 버전 검사',website),('연구용 도감 버전 검사',atlas),('연구용 도감 v0.9.4 적용',update)]:ttk.Button(f,text=t,command=fn).pack(anchor='w',pady=4)
    ui.mainloop()
if __name__=='__main__':main()
