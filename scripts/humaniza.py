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
('como obstáculos: con el filtro, el dron','como obstáculos. Con el filtro, el dron'),
('su masa publicadas: el dron pesa','su masa publicadas. El dron pesa'),
('no es una desviación de la ruta: es casi todo a lo largo de la línea','no indica que el dron se saliera de la ruta. Casi todo ese error va a lo largo de la línea'),
('así que no hubo choque físico: la violación se mide con h.','así que no hubo choque físico y la violación se midió con h.'),
('durante todo el serpentín: el filtro frenó','durante todo el serpentín, porque el filtro frenó'),
('se cumple hasta 18.7 m: a 18 m serían','se cumple hasta 18.7 m; a 18 m serían'),
('a 8–12 m: lo cumple solo hasta 7.4 m.','a 8–12 m, porque lo cumple solo hasta 7.4 m.'),
('Encaja mejor en mapeo (F2): a 30 m da','Encaja mejor en mapeo (F2), donde a 30 m da'),
('insuficiente para decodificar: en F2 los marcadores','insuficiente para decodificarlos. Por eso, en F2 los marcadores'),
('el mismo cálculo no cierra: el nivel al aterrizar','el mismo cálculo no cierra, porque el nivel al aterrizar'),
('separados por un hueco: ninguna foto entre 351 y 501;','separados por un hueco, sin fotos entre 351 y 501;'),
('y no lo recupera: la nitidez mediana baja','y no lo recupera. La nitidez mediana baja'),
('que separar: la herramienta dividió por imagen y lo advierte,','que separar, así que la herramienta dividió por imagen y lo advirtió,'),
('Siguen sin existir imágenes UAV propias del proyecto: estas cifras validan','Todavía no hay imágenes UAV propias del proyecto, así que estas cifras validan'),
('figura 1b): con más épocas','figura 1b). Con más épocas'),
('No hay repositorio git del código:','No hay repositorio git del código;'),
('de todas las fotos.  La distribución','de todas las fotos. La distribución'),
('tomadas a mano: valida el flujo de trabajo, no estima','tomadas a mano; valida el flujo de trabajo, pero no estima'),
]
for o,n in R: rep(o,n)
d.save(dst)
