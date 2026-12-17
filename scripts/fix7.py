import sys,docx,json
from docx.oxml.ns import qn
W=lambda t:qn('w:'+t)
d=docx.Document(sys.argv[1]);body=d.element.body
top=set(json.loads(sys.argv[3])); brk=set(json.loads(sys.argv[4]))
def txt(e): return ''.join(t.text or '' for t in e.iter(W('t')))
frames=[e for e in body if e.tag==W('tbl') and len(e.findall(W('tr')))==1 and ' pág. ' in txt(e)]
for k,f in enumerate(frames):
    sp=f.getprevious()
    if sp is None or sp.tag!=W('p') or txt(sp).strip() or sp.find('.//'+W('sectPr')) is not None: continue
    pPr=sp.find(W('pPr'))
    if k in top or k in brk:
        s=pPr.find(W('spacing')); s.set(W('after'),'0'); s.set(W('before'),'0')
    if k in brk and pPr.find(W('pageBreakBefore')) is None:
        e=pPr.makeelement(W('pageBreakBefore'),{}); 
        ps=pPr.find(W('pStyle')); pPr.insert(1 if ps is not None else 0,e)
    print(k,txt(f)[:40],'top' if k in top else '','brk' if k in brk else '')
d.save(sys.argv[2])
