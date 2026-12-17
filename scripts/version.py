import sys
from docx import Document
from docx.oxml.ns import qn
src,dst=sys.argv[1],sys.argv[2]
d=Document(src)
def allparas():
    for p in d.element.body.iter(qn('w:p')): yield p
def ptext(p): return [t for t in p.iter(qn('w:t'))]
def rep(old,new):
    n=0
    for p in allparas():
        ts=ptext(p); full=''.join(t.text or '' for t in ts)
        k=full.find(old)
        if k<0: continue
        o,nw=old,new
        pre=0
        while pre<min(len(o),len(nw)) and o[pre]==nw[pre]: pre+=1
        suf=0
        while suf<min(len(o),len(nw))-pre and o[-1-suf]==nw[-1-suf]: suf+=1
        k=k+pre; old_c=o[pre:len(o)-suf]; new_c=nw[pre:len(nw)-suf]
        if not old_c: 
            # pure insertion: attach to the run holding char k-1
            old_c=o[pre-1:pre] if pre>0 else o[:1]; new_c=old_c+new_c if pre>0 else new_c+old_c; k=k-1 if pre>0 else k
        pos=0; idx=[]
        for i,t in enumerate(ts):
            a=pos; b=pos+len(t.text or ''); pos=b
            if b>k and a<k+len(old_c): idx.append((i,a))
        i0,a0=idx[0]
        joined=''.join(ts[i].text or '' for i,_ in idx)
        s=k-a0; e=s+len(old_c)
        ts[i0].text=joined[:s]+new_c+joined[e:]
        ts[i0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        for i,_ in idx[1:]: ts[i].text=''
        n+=1
    if n==0: print('NO MATCH:',old[:70])
    return n
R=[
('Esta versión agrega la primera corrida','Este reporte incluye la primera corrida'),
('Corrida de esta versión.','Corrida realizada.'),
('Vuelo piloto y base piloto v0.1: organización','Reporte del vuelo piloto (base de datos v0.1): organización'),
('de métricas base v1.0','de métricas base:'),
]
for o,n in R: rep(o,n)
d.save(dst)
