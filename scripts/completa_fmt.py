import copy,re,sys,json
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from lxml import etree
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
src,dst=sys.argv[1],sys.argv[2]
d=Document(src); body=d.element.body
def txt(e): return ''.join(t.text or '' for t in e.iter(W+'t'))
def has_img(e): return any(True for _ in e.iter(A+'blip')) or any(True for _ in e.iter('{urn:schemas-microsoft-com:vml}imagedata')) or any(True for _ in e.iter(W+'object'))
def is_pb(e): return e.tag==W+'p' and e.find(f'{W}pPr/{W}pageBreakBefore') is not None and not txt(e).strip()
def is_frame(e):
    if e.tag!=W+'tbl': return False
    rows=e.findall(W+'tr'); return len(rows)==1 and len(rows[0].findall(W+'tc'))==2 and ' pág. ' in txt(e)
def is_cda(e): return e.tag==W+'p' and txt(e).strip().startswith('CDA-IPN · Estancia Posdoctoral')
def has_sect(e): return e.find(f'{W}pPr/{W}sectPr') is not None
def is_empty(e): return e.tag==W+'p' and not txt(e).strip() and not has_img(e) and not has_sect(e) and not list(e.iter(W+'fldChar')) and not list(e.iter(W+'fldSimple'))
log={}
DATE=re.compile(r'\s*\((\d{2})/12/2026\)')
def frame_key(e):
    t=txt(e); t=t.split(' · pág.')[0]; t=DATE.sub('',t); t=t.replace(' del 05/12/2026','').strip(); return t
# ---------- step 4: frames once ----------
kids=list(body); seen=set(); removed=0; boundaries=[]
i=0
for e in kids:
    pass
kids=list(body)
for idx,e in enumerate(kids):
    if is_frame(e):
        k=frame_key(e)
        if k in seen:
            prev=e.getprevious()
            nxt=e.getnext()
            # remove frame + CDA line + preceding pb
            if nxt is not None and is_cda(nxt): body.remove(nxt)
            if prev is not None and is_pb(prev): 
                before=prev.getprevious(); body.remove(prev)
            else: before=prev
            after=e.getnext(); body.remove(e); removed+=1
            boundaries.append((before,after))
        else: seen.add(k)
log['frames_removed']=removed; log['frames_kept']=len(seen)
# merge split paragraphs / tables at boundaries
def grid(t): return [g.get(W+'w') for g in t.iter(W+'gridCol')]
mp=mt=0
for before,after in boundaries:
    # skip empties
    a=before
    while a is not None and is_empty(a): a=a.getprevious()
    b=after
    while b is not None and is_empty(b): b=b.getnext()
    if a is None or b is None: continue
    if a.tag==W+'tbl' and b.tag==W+'tbl' and grid(a)==grid(b):
        rows=b.findall(W+'tr')
        for r in rows:
            if r.find(f'{W}trPr/{W}tblHeader') is not None: continue
            a.append(r)
        x=a.getnext()
        while x is not None and x is not b:
            y=x.getnext()
            if is_empty(x): body.remove(x)
            x=y
        body.remove(b); mt+=1
        continue
    if a.tag==W+'p' and b.tag==W+'p' and not has_img(a) and not has_img(b):
        ta=txt(a).rstrip(); tb=txt(b).lstrip()
        sty=a.find(f'{W}pPr/{W}pStyle'); sty=sty.get(W+'val') if sty is not None else ''
        if ta and tb and not re.search(r'[.:;!?»)\]]$',ta) and 'eading' not in sty and 'tulo' not in sty and not re.search(r'https?://\S+$',ta):
            log.setdefault('pares',[]).append((ta[-30:],tb[:30],sty))
            # remove empties between
            x=a.getnext()
            while x is not None and x is not b:
                y=x.getnext()
                if is_empty(x): body.remove(x)
                x=y
            rb=b.findall(W+'r')
            if not txt(a).endswith((' ','\xa0')) and not txt(b).startswith((' ','\xa0')):
                for t in rb[0].iter(W+'t'):
                    t.text=' '+(t.text or ''); t.set('{http://www.w3.org/XML/1998/namespace}space','preserve'); break
            for r in rb: a.append(r)
            body.remove(b); mp+=1
log['parrafos_unidos']=mp; log['tablas_unidas']=mt
# ---------- step 5a: manual page breaks ----------
npb=0
for e in list(body):
    if is_pb(e): body.remove(e); npb+=1
    elif e.tag==W+'p':
        for br in e.iter(W+'br'):
            if br.get(W+'type')=='page': br.getparent().remove(br); npb+=1
log['saltos_quitados']=npb
# collapse empties
ne=0
for e in list(body):
    if is_empty(e):
        p=e.getprevious()
        if p is not None and is_empty(p): body.remove(e); ne+=1
log['vacios_quitados']=ne
# ---------- spacer before each activity frame ----------
def set_spacing(p,after,size1=True,before=0):
    pPr=p.find(W+'pPr')
    if pPr is None: pPr=etree.SubElement(p,W+'pPr'); p.insert(0,pPr)
    sp=pPr.find(W+'spacing')
    if sp is None: sp=etree.SubElement(pPr,W+'spacing')
    sp.set(W+'before',str(before)); sp.set(W+'after',str(after)); sp.set(W+'line','240'); sp.set(W+'lineRule','auto')
    if size1:
        rPr=pPr.find(W+'rPr')
        if rPr is None: rPr=etree.SubElement(pPr,W+'rPr')
        for tg in ('sz','szCs'):
            s=rPr.find(W+tg)
            if s is None: s=etree.SubElement(rPr,W+tg)
            s.set(W+'val','2')
def new_empty():
    p=etree.Element(W+'p'); return p
frames=[e for e in body if is_frame(e)]
for f in frames:
    # keep frame with next
    for p in f.iter(W+'p'):
        Paragraph(p,None).paragraph_format.keep_with_next=True
    for tr in f.findall(W+'tr'):
        trPr=tr.find(W+'trPr')
        if trPr is None: trPr=etree.Element(W+'trPr'); tr.insert(0,trPr)
        if trPr.find(W+'cantSplit') is None: etree.SubElement(trPr,W+'cantSplit')
    n=f.getnext()
    if n is not None and is_cda(n): Paragraph(n,None).paragraph_format.keep_with_next=True
    prev=f.getprevious()
    if prev is not None and has_sect(prev): continue   # first activity after cover section
    if prev is None or not is_empty(prev):
        sp=new_empty(); f.addprevious(sp); prev=sp
    set_spacing(prev,1134)   # 56.7 pt
d.save(dst)
json.dump(log,open(dst+'.log.json','w'),ensure_ascii=False)
print(log)
