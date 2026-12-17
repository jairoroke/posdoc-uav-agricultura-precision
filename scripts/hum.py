import sys, docx
R=[
(" permite probar en simulación los planes de vuelo (actividad 2) y la integración con el piloto automático (fase 4) antes de volar.",
 " sirve para probar en simulación los planes de vuelo (actividad 2) y la integración con el piloto automático (fase 4) antes de volar."),
(" estandariza la adquisición de datos (fase 1) con productores de comunidades hñähñú.",
 " los vuelos de la fase 1 con productores de comunidades hñähñú seguirán un solo procedimiento."),
(" valida alturas, traslapes y flujo de datos antes de la campaña principal.",
 " prueba alturas, traslapes y flujo de datos antes de la campaña principal."),
(" reproducibilidad del dataset abierto comprometido, conforme a los Lineamientos de Ciencia Abierta.",
 " el dataset abierto comprometido se podrá reproducir, conforme a los Lineamientos de Ciencia Abierta."),
(" etiquetas consistentes y auditables para el dataset.",
 " las etiquetas del dataset serán consistentes y se podrán auditar."),
(" formación de recursos humanos (tesistas) y calidad del dataset.",
 " apoya la formación de tesistas y el control de calidad del dataset."),
(" punto de partida para YOLOv8 (actividad 11, enero de 2027).",
 " estas CNN son el punto de partida para YOLOv8 (actividad 11, enero de 2027)."),

("Son fotos tomadas a mano: falta entrenar con imágenes propias del dron, que se capturarán en la campaña de primavera-verano 2027.",
 "Estas fotos se tomaron a mano; falta entrenar con imágenes propias del dron, que se capturarán en la campaña de primavera-verano 2027."),
("Datos: protocolo de vuelos v1.0;", "Datos: protocolo de vuelos v1.1;"),
("base piloto v0.1 organizada con manifiesto SHA-256 y curada, inicio del dataset abierto del proyecto.",
 "base piloto v0.1, organizada con manifiesto SHA-256 y curada, que es el inicio del dataset abierto del proyecto."),
("Se espera fortalecer la línea con:", "La línea se fortalecerá con:"),
]
def paras(doc):
    seen=set()
    def walk(container):
        for p in container.paragraphs:
            if p._p not in seen: seen.add(p._p); yield p
        for t in getattr(container,'tables',[]):
            for r in t.rows:
                for c in r.cells:
                    yield from walk(c)
    yield from walk(doc)
def rep(p, old, new):
    runs=p.runs; full=''.join(r.text for r in runs); i=full.find(old)
    if i<0: return False
    j=i+len(old); pos=0; first=True
    for r in runs:
        a,b=pos,pos+len(r.text); pos=b
        if b<=i or a>=j: continue
        s,e=max(i,a)-a, min(j,b)-a
        r.text = r.text[:s] + (new if first else '') + r.text[e:]
        first=False
    return True
src,dst=sys.argv[1],sys.argv[2]
d=docx.Document(src); hits={o:0 for o,_ in R}
for p in paras(d):
    for o,n in R:
        if rep(p,o,n): hits[o]+=1
from docx.shared import Pt
for p in paras(d):
    for r in p.runs:
        if r.font.name=='Consolas' and r.font.size: r.font.size=Pt(r.font.size.pt-1)
d.save(dst)
for o,c in hits.items(): print(c, o[:60])
