import sys,re,docx
from docx.oxml.ns import qn
from copy import deepcopy
d=docx.Document(sys.argv[1]); body=d.element.body
W=lambda t:qn('w:'+t)
def txt(e): return ''.join(t.text or '' for t in e.iter(W('t')))
def kwn(p):
    pPr=p.find(W('pPr'))
    if pPr is None:
        pPr=p.makeelement(W('pPr'),{}); p.insert(0,pPr)
    if pPr.find(W('keepNext')) is None:
        k=pPr.makeelement(W('keepNext'),{}); pPr.insert(1 if pPr.find(W('pStyle')) is not None else 0,k)
els=list(body)
n=0
for i,e in enumerate(els):
    if e.tag==W('tbl') and len(e.findall(W('tr')))==1 and ' pág. ' in txt(e):
        # date fix in frame
        for t in e.iter(W('t')):
            if t.text and '09/12/2026' in t.text:
                t.text=t.text.replace(', 09/12/2026','')
        # keep following paragraphs with next until first table, plus first 2 rows of that table
        j=i+1
        while j<len(els) and els[j].tag==W('p'):
            kwn(els[j]); j+=1
        if j<len(els) and els[j].tag==W('tbl'):
            for tr in els[j].findall(W('tr'))[:1]:
                for p in tr.iter(W('p')): kwn(p)
        n+=1
print('frames',n)
d.save(sys.argv[2])
