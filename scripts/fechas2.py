import sys,docx
from docx.oxml.ns import qn
W=lambda t:qn('w:'+t)
d=docx.Document(sys.argv[1]);body=d.element.body
def rep(p,old,new):
    ts=[t for t in p.iter(W('t'))]
    full=''.join(t.text or '' for t in ts)
    k=full.find(old)
    if k<0: return False
    # map
    pos=0;segs=[]
    for t in ts:
        L=len(t.text or '');segs.append((pos,pos+L,t));pos+=L
    end=k+len(old);first=True
    for a,b,t in segs:
        if b<=k or a>=end:
            if a==b==k and first: pass
            continue
        s=t.text;lo=max(k,a)-a;hi=min(end,b)-a
        if first:
            t.text=s[:lo]+new+s[hi:];first=False
        else:
            t.text=s[:lo]+s[hi:]
        t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    return True
R=[('Instalación y pruebas del entorno de simulación, 7 y 8 de diciembre de 2026. Las pruebas unitarias se repitieron el 9 de diciembre de 2026.','Instalación y pruebas del entorno de simulación. Las pruebas unitarias se repitieron una segunda vez.'),
(' se volvieron a correr el 9 de diciembre de 2026 con el mismo resultado',' se volvieron a correr con el mismo resultado'),
('Corrida del 7 de diciembre de 2026, de 10:41 a 10:49,','Corrida de 10:41 a 10:49,'),
(' (8 de diciembre de 2026)',''),
('v1.0 — 09/12/2026','v1.0'),
('v1.1 (borrador para revisión del asesor) — 09/12/2026','v1.1 (borrador para revisión del asesor)'),
('(centro del área volada el 05/12/2026)','(centro del área volada)'),
('Vuelo piloto del 5 de diciembre de 2026: base piloto v0.1','Vuelo piloto: base piloto v0.1'),
('v1.1 — 09/12/2026','v1.1'),
('El 5 de diciembre de 2026 se volaron','Se volaron'),
('Borrador v0.10 — para revisión del asesor — 09/12/2026','Borrador v0.10 — para revisión del asesor'),
('se hizo el 05/12/2026 (parcela','se hizo en la parcela piloto (parcela'),
(' fijó el protocolo — 09/12/2026',' fijó el protocolo'),
('subconjunto ka-v0.1, 09/12/2026)','subconjunto ka-v0.1)'),
(' de Harvard Dataverse el 08 y 09/12/2026 en la computadora',' de Harvard Dataverse en la computadora'),
('Corrida de esta versión (09/12/2026).','Corrida de esta versión.'),
]
log=[]
for old,new in R:
    n=0
    for p in list(body.iter(W('p'))):
        while rep(p,old,new): n+=1
    log.append((n,old[:50]))
for x in log: print(x)
# drop Fecha column of Tabla 7 (registro de corridas)
def T(e): return ''.join(t.text or '' for t in e.iter(W('t')))
for tbl in body.iter(W('tbl')):
    rows=tbl.findall(W('tr'))
    if not rows: continue
    hdr=[T(tc) for tc in rows[0].findall(W('tc'))]
    if hdr[:3]==['Id','Modelo','Semilla'] and 'Fecha' in hdr:
        j=hdr.index('Fecha')
        grid=tbl.find(W('tblGrid'));gc=grid.findall(W('gridCol'))
        w=int(gc[j].get(W('w')));grid.remove(gc[j])
        g2=gc[j+1];g2.set(W('w'),str(int(g2.get(W('w')))+w))
        for r in rows:
            tcs=r.findall(W('tc'))
            nxt=tcs[j+1].find(W('tcPr')).find(W('tcW'))
            cw=tcs[j].find(W('tcPr')).find(W('tcW'))
            if nxt is not None and cw is not None: nxt.set(W('w'),str(int(nxt.get(W('w')))+int(cw.get(W('w')))))
            r.remove(tcs[j])
        print('columna Fecha quitada',j)
d.save(sys.argv[2])
