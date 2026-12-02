"""Local-only publication selection. No private source records copied."""
from pathlib import Path
import json, re, zipfile, io, hashlib, tempfile, os
ROOT=Path(__file__).resolve().parent
FIELDS=('name','ko','authority','phylum','cls','order','family','genus')
def load_atlas(folder):
    d=json.loads((Path(folder)/'data.json').read_text(encoding='utf-8-sig'))
    return {t['id']:t for t in d['taxa'] if t.get('uncertain') is False and t.get('name')}
def safe_photo(folder,im):
    p=im.get('file','')
    if not re.fullmatch(r'images/[a-zA-Z0-9_-]+\.jpg',p):raise ValueError('이미지 경로 오류')
    base=(Path(folder)/'images').resolve(); f=(Path(folder)/p).resolve()
    if f.parent!=base or not f.is_file():raise ValueError('이미지 파일 없음 또는 경로 오류: '+p)
    return f
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def export(folder, approved, destination):
    from PIL import Image, ImageOps
    taxa=load_atlas(folder); rows=[]; dest=Path(destination).resolve()
    if dest.exists():raise ValueError('새 ZIP 파일명을 선택하세요. 기존 공개 자료를 덮어쓰지 않습니다.')
    if not approved:raise ValueError('공개 승인 종을 선택하세요.')
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp: temp=Path(tmp.name)
    try:
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for tid, approval in sorted(approved.items()):
                t=taxa.get(tid)
                if not t or approval['fields']!={k:str(t.get(k,'') or '') for k in FIELDS}:raise ValueError('종 정보 변경: 다시 승인하세요.')
                row=dict(approval['fields']);row['photos']=[]
                byid={im['id']:im for im in t.get('images',[])}
                for iid,sha in approval['photos'].items():
                    im=byid.get(iid)
                    if not im:raise ValueError('사진 삭제 또는 변경: 다시 승인하세요.')
                    p=safe_photo(folder,im); raw=p.read_bytes()
                    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('사진 변경: 다시 승인하세요.')
                    with Image.open(io.BytesIO(raw)) as src:
                        pic=ImageOps.exif_transpose(src).convert('RGB');pic.thumbnail((1600,1600)); buf=io.BytesIO();pic.save(buf,format='JPEG',quality=85)
                    name='images/'+hashlib.sha256(buf.getvalue()).hexdigest()+'.jpg'
                    if name not in z.namelist():z.writestr(name,buf.getvalue())
                    row['photos'].append(name)
                rows.append(row)
            for n in ('index.html','app.js','style.css'):z.write(ROOT/'public-atlas-template'/n,n)
            z.writestr('data.js','window.PUBLIC_TAXA = '+json.dumps(rows,ensure_ascii=True)+';\n')
        os.replace(temp,dest)
    finally:temp.unlink(missing_ok=True)
    return len(rows),sum(len(x['photos']) for x in rows)
def gui(folder):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from PIL import Image, ImageTk
    taxa=load_atlas(folder); approval={}; ids=[]; current=[]; root=tk.Tk();root.title('Q-myco 공개용 디지털도감 생성');root.geometry('1050x700')
    frm=ttk.Frame(root,padding=14);frm.pack(fill='both',expand=True)
    ttk.Label(frm,text='공개 승인 종 및 사진 선택',font=('Calibri',20,'bold')).pack(anchor='w');ttk.Label(frm,text='종마다 사진을 직접 확인하고 승인하세요. 사진 없이 종 정보만 공개할 수도 있습니다. 기본값: 모두 비공개.').pack(anchor='w')
    q=tk.StringVar();ttk.Entry(frm,textvariable=q).pack(fill='x',pady=6)
    panes=ttk.Panedwindow(frm,orient='horizontal');panes.pack(fill='both',expand=True);left=ttk.Frame(panes);right=ttk.Frame(panes);panes.add(left,weight=1);panes.add(right,weight=2)
    lb=tk.Listbox(left,exportselection=False);lb.pack(fill='both',expand=True);info=tk.StringVar();ttk.Label(right,textvariable=info,wraplength=570).pack(anchor='w');pl=tk.Listbox(right,selectmode='extended',exportselection=False,height=9);pl.pack(fill='x');preview=ttk.Label(right);preview.pack(pady=6);status=tk.StringVar();ttk.Label(frm,textvariable=status,wraplength=950).pack(anchor='w')
    def refresh(*_):
        current.clear();pl.delete(0,'end');preview.configure(image='');preview.image=None;info.set('');ids.clear();lb.delete(0,'end');s=q.get().casefold()
        for tid,t in sorted(taxa.items(),key=lambda x:x[1]['name'].casefold()):
            if s not in (t['name']+' '+t.get('ko','')).casefold():continue
            ids.append(tid);lb.insert('end',('✓ ' if tid in approval else '')+t['name']+' · '+t.get('ko',''))
        status.set(f'승인 종 {len(approval)}개 / 검색 {len(ids)}개')
    def select(*_):
        if not lb.curselection():return
        tid=ids[lb.curselection()[0]];t=taxa[tid];current[:]=[tid];pl.delete(0,'end');preview.configure(image='');preview.image=None
        info.set(' / '.join(str(t.get(k,'') or '') for k in FIELDS))
        for i,im in enumerate(t.get('images',[])):
            pl.insert('end',im.get('name',im['id']))
            if im['id'] in approval.get(tid,{}).get('photos',{}):pl.selection_set(i)
    def show(*_):
        if not current or not pl.curselection():return
        try:
            im=taxa[current[0]]['images'][pl.curselection()[-1]]
            with Image.open(safe_photo(folder,im)) as pic:pic.thumbnail((430,260)); photo=ImageTk.PhotoImage(pic.copy())
            preview.configure(image=photo);preview.image=photo
        except Exception as e:status.set(str(e))
    def approve():
        if not current:return
        tid=current[0];t=taxa[tid]
        if not messagebox.askyesno('공개 승인',f"{t['name']} 및 선택 사진 {len(pl.curselection())}장을 공개하도록 승인합니까? 미기록종 후보 및 공개권한을 직접 확인하세요."):return
        try:
            approval[tid]={'fields':{k:str(t.get(k,'') or '') for k in FIELDS},'photos':{t['images'][i]['id']:digest(safe_photo(folder,t['images'][i])) for i in pl.curselection()}};refresh();current.clear();pl.delete(0,'end');preview.configure(image='');info.set('')
        except Exception as e:messagebox.showerror('오류',str(e))
    def revoke():
        if current:approval.pop(current[0],None);current.clear();refresh();pl.delete(0,'end');preview.configure(image='');info.set('')
    def run():
        p=filedialog.asksaveasfilename(defaultextension='.zip',initialfile='Qmyco_Public_Atlas.zip',filetypes=[('ZIP','*.zip')]);
        if not p:return
        try:a,b=export(folder,approval,p);messagebox.showinfo('완료',f'공개 종 {a}개, 사진 {b}장. ZIP을 별도 폴더에 풀어 index.html을 열거나 정적 호스팅에 배포하세요.')
        except Exception as e:messagebox.showerror('생성 실패',str(e))
    def save_selection():
        p=filedialog.asksaveasfilename(defaultextension='.json',initialfile='public-approval-private.json');
        if p:Path(p).write_text(json.dumps(approval,ensure_ascii=False,indent=2),encoding='utf8')
    def restore():
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json')]);
        if p:
            try:
                a=json.loads(Path(p).read_text(encoding='utf8'));assert isinstance(a,dict);approval.clear();approval.update(a);refresh();current.clear();pl.delete(0,'end')
            except Exception as e:messagebox.showerror('오류',str(e))
    r=ttk.Frame(frm);r.pack(fill='x',pady=8)
    for label,fn in [('선택 종 및 사진 승인',approve),('승인 취소',revoke),('승인 목록 저장(내부용)',save_selection),('승인 목록 불러오기',restore),('공개용 ZIP 생성',run)]:ttk.Button(r,text=label,command=fn).pack(side='left',padx=4)
    q.trace_add('write',refresh);lb.bind('<<ListboxSelect>>',select);pl.bind('<<ListboxSelect>>',show);refresh();root.mainloop()
if __name__=='__main__':
    import sys
    gui(Path(sys.argv[1]))
