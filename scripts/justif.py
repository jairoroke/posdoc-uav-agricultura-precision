import sys,docx
from docx.oxml.ns import qn
W=lambda t:qn('w:'+t)
d=docx.Document(sys.argv[1]);body=d.element.body
styles={s.style_id:s for s in d.styles}
T=lambda e:''.join(t.text or '' for t in e.iter(W('t')))
def sal(sid):
    s=styles.get(sid)
    while s is not None:
        j=s.element.find(W('pPr')+'/'+W('jc'))
        if j is not None: return j.get(W('val'))
        s=s.base_style
n=0
for p in body.iter(W('p')):
    if not T(p).strip() or p.find('.//'+W('drawing')) is not None: continue
    pPr=p.find(W('pPr'))
    if pPr is None: pPr=p.makeelement(W('pPr'),{}); p.insert(0,pPr)
    ps=pPr.find(W('pStyle')); sid=ps.get(W('val')) if ps is not None else 'Normal'
    nm=styles[sid].name if sid in styles else sid
    if any(k in nm for k in ('Heading','Title','Título','Subtitle','Caption')): continue
    jc=pPr.find(W('jc')); cur=jc.get(W('val')) if jc is not None else sal(sid)
    if cur in ('center','right','end','both'): continue
    if jc is None:
        jc=pPr.makeelement(W('jc'),{}); r=pPr.find(W('rPr'))
        (r.addprevious(jc) if r is not None else pPr.append(jc))
    jc.set(W('val'),'both'); n+=1
print('justificados',n); d.save(sys.argv[2])
