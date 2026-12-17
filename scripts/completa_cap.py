import re,sys,json,copy
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.text.paragraph import Paragraph
from lxml import etree
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
src,dst=sys.argv[1],sys.argv[2]
d=Document(src); body=d.element.body
def txt(e): return ''.join(t.text or '' for t in e.iter(W+'t'))
log={'pies':[], 'fechas':[]}
BOLD=re.compile(r'(Figura \d+[a-z]?\.?|\([a-z]\)–\([a-z]\)|\([a-z]–[a-z]\)|\([a-z]\))')
def fmt_caption(p,text,center=True):
    for r in p.findall(W+'r')+p.findall(W+'hyperlink'): p.remove(r)
    P=Paragraph(p,None)
    parts=BOLD.split(text)
    first=True
    for k,s in enumerate(parts):
        if not s: continue
        b=bool(BOLD.fullmatch(s))
        # only the leading "Figura N." and letters are bold
        if s.startswith('Figura') and not (first or re.fullmatch(r'Figura \d+[a-z]?',s)): b=False
        r=P.add_run(s); r.bold=b; r.italic=False; r.font.size=Pt(9); r.font.name='Arial'
        rf=r._r.get_or_add_rPr().get_or_add_rFonts(); 
        for a in ('w:ascii','w:hAnsi','w:cs'): rf.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'+a.split(':')[1],'Arial')
        first=False
    if center: P.alignment=WD_ALIGN_PARAGRAPH.CENTER
def find_p(start):
    for p in body.iter(W+'p'):
        if txt(p).startswith(start): return p
    raise SystemExit('no '+start)
# ---- nuevos textos
NEW={
'Figura 2. Tarot F450 del proyecto':'Figura 2. Tarot F450 del proyecto. (a) Ensamble CAD: estructura con brazos rojos, patas verde claro, hélices negras y la electrónica al centro. (b) Modelo en Gazebo con el autopiloto Pixhawk Cube Orange, antes de la misión, sobre un fondo gris y con su sombra (corrida 7, recorte de la captura gazebo_00b_autopiloto.png).',
'Figura 3. Parcela de maíz simulada':'Figura 3. Parcela de maíz simulada. (a) Vista general durante el vuelo: un cuadro de plantas sobre suelo pardo. (b) Acercamiento a un surco con mazorcas: plantas altas de hojas largas sobre suelo pardo. Recortes de las capturas gazebo_02b_vista_general.png y gazebo_05_mazorcas_surco.png de la corrida 7.',
'Figura 7. Planta alta 2':'Figura 7. Planta alta 2 en Gazebo con el controlador PID: vista de la parcela simulada con la planta alta al centro y el dron, pequeño, junto a ella. (a) Sin filtro, el dron pasa por la planta. (b) Con filtro, la rodea. Recortes de las capturas gazebo_03_planta2.png; la cámara mira al sur.',
'Figura 1. Vuelos piloto del 05/12/2026':None,
}
for k,v in NEW.items():
    p=find_p(k)
    if v is None:
        v=txt(p).replace('Vuelos piloto del 05/12/2026','Vuelos piloto'); log['fechas'].append('Pie de la figura 1 del vuelo piloto: «del 05/12/2026»')
    fmt_caption(p,v); log['pies'].append(v[:40])
# etiquetas 2a/2b bajo figuras de dos imágenes del A1
def label_line(after_p,n):
    lp=copy.deepcopy(after_p)
    for c in list(lp):
        if c.tag!=W+'pPr': lp.remove(c)
    P=Paragraph(lp,None); P.alignment=WD_ALIGN_PARAGRAPH.LEFT
    pPr=lp.find(W+'pPr')
    tabs=etree.SubElement(pPr,W+'tabs')
    for pos in (2360,7060):
        t=etree.SubElement(tabs,W+'tab'); t.set(W+'val','center'); t.set(W+'pos',str(pos))
    for s in ('\t','Figura %da'%n,'\t','Figura %db'%n):
        r=P.add_run(s); r.bold=s!='\t'; r.font.size=Pt(9); r.font.name='Arial'
    after_p.addnext(lp)
for n,cap in ((2,'Figura 2. Tarot F450'),(3,'Figura 3. Parcela'),(7,'Figura 7. Planta alta 2')):
    c=find_p(cap); img=c.getprevious()
    assert any(True for _ in img.iter(A+'blip')), cap
    label_line(img,n)
# ---- Dron hoja
for t in body.iter(W+'t'):
    if t.text in ('Fotografía 1','Fotografía 2'): t.text={'Fotografía 1':'Figura 1a','Fotografía 2':'Figura 1b'}[t.text]
p1=find_p('Fotografía 1. Dron Tarot'); p2=find_p('Fotografía 2. Dron Tarot')
fmt_caption(p1,'Figura 1. Dron Tarot F450 del proyecto. (a) Dron sobre un tapete verde de una mesa de trabajo: brazos rojos, patas verde claro impresas en 3D y GPS en mástil; alrededor, un radiocontrol, un teclado, una bocina y un estuche blanco. Tomada el 23/09/2025 (fecha visible en la pantalla de la computadora), antes del inicio de la beca el 01/02/2026. (b) Dron con computadora NVIDIA Jetson en caja de acrílico, antenas y cámara estéreo ZED (verde) en un soporte impreso en 3D; detrás, el monitor muestra el escritorio de la Jetson con una ventana de la cámara ZED para seguimiento de cuerpos y detección de objetos, en tonos magenta. La fecha de la toma no aparece en la imagen ni en el archivo.')
body.remove(p2); log['pies'].append('Dron: Fotografía 1 y 2 -> Figura 1a/1b + pie general')
# ---- FOT-02
letters='abcdefg'
for key in ('V01_0025','V02_0020'):
    tbl=[t for t in body.iter(W+'tbl') if key in txt(t)][0]
    n=1 if key.startswith('V01') else 2; k=0
    for p in tbl.iter(W+'p'):
        tt=txt(p)
        if re.match(r'\d{2}:\d{2}:\d{2} h · V0\d_\d{4}',tt.strip()):
            ts=list(p.iter(W+'t')); ts[0].text='Figura %d%s · '%(n,letters[k])+ts[0].text.lstrip(); k+=1
            # bold only the label: split run
            r=ts[0].getparent(); rr=copy.deepcopy(r)
            lab='Figura %d%s'%(n,letters[k-1]); rest=ts[0].text[len(lab):]
            ts[0].text=lab; rr.find(W+'t').text=rest; rr.find(W+'t').set('{http://www.w3.org/XML/1998/namespace}space','preserve')
            rPr=r.find(W+'rPr')
            if rPr is None: rPr=etree.Element(W+'rPr'); r.insert(0,rPr)
            if rPr.find(W+'b') is None: etree.SubElement(rPr,W+'b')
            r.addnext(rr)
    log['pies'].append('FOT-02 etiquetas %d: %d'%(n,k))
fmt_caption(find_p('V01 · Survey3N (RGB). 160 disparos'),'Figura 1. V01 · Survey3N (RGB). 160 disparos RAW + JPG entre 14:58:31 y 15:03:51 h. Aquí, 7 fotos de 14:59:19 a 15:01:59 h; las 7 quedaron incluidas en la base curada piloto-rgb-v0.1. Vista cenital de la parcela P01: (a) suelo desnudo claro con piedras, plantas pequeñas dispersas y un objeto claro con su sombra; (b) hileras de plantas verdes de hojas largas y angostas, con vegetación seca parda y sombras alargadas; (c) y (d) suelo claro con plantas verdes de hojas largas dispersas, matas secas pardas y las sombras alargadas de las plantas; (e) hileras más densas de plantas verde amarillento, con vegetación seca y sombras; (f) y (g) franjas de vegetación verde baja y densa separadas por surcos de suelo claro, con vegetación seca en una orilla.')
fmt_caption(find_p('V02 · Survey3W (RGN'),'Figura 2. V02 · Survey3W (RGN: rojo, verde e infrarrojo cercano), en falso color: la vegetación se ve violeta y el suelo desnudo, gris o pardo. 254 disparos entre 15:15:53 y 15:24:24 h. Aquí, 7 fotos de 15:16:32 a 15:18:23 h, antes de que la lente perdiera el enfoque (15:19:49 h); las 7 quedaron incluidas en piloto-rgn-v0.1. Abajo a la derecha, la cámara imprime la fecha, la hora UTC, la velocidad y las coordenadas. (a) Suelo desnudo gris pardo, sin vegetación visible; (b) suelo desnudo con pocas plantas pequeñas en violeta y dos sombras oscuras grandes; (c) arriba, plantas dispersas y tres sombras oscuras sobre suelo desnudo; abajo, una franja densa de vegetación violeta; (d) y (e) vegetación violeta densa en casi toda la imagen, con sombras alargadas oscuras; (f) y (g) franjas diagonales de vegetación violeta densa con sombras, separadas por un surco de suelo.')
# ---- formato de todos los pies "Figura N."
for p in list(body.iter(W+'p')):
    t=txt(p)
    if re.match(r'Figura \d+\. ',t):
        fmt_caption(p,t)
# ---- fechas
DATE=re.compile(r' \((\d{2})/12/2026\)')
for tbl in body.iter(W+'tbl'):
    for t in tbl.iter(W+'t'):
        if t.text and (DATE.search(t.text) or ' del 05/12/2026' in t.text):
            o=t.text; t.text=DATE.sub('',t.text).replace(' del 05/12/2026',''); log['fechas'].append('Recuadro: '+o.strip()[:60])
for p in list(body.iter(W+'p')):
    t=txt(p)
    if re.fullmatch(r'Fecha: \d{2}/12/2026',t.strip()): p.getparent().remove(p); log['fechas'].append('Portada: '+t)
    if t.strip()=='Fotografías del vuelo piloto del 05/12/2026':
        for x in p.iter(W+'t'):
            if x.text and ' del 05/12/2026' in x.text: x.text=x.text.replace(' del 05/12/2026','')
        log['fechas'].append('Título FOT-02: '+t)
for tr in list(body.iter(W+'tr')):
    tcs=tr.findall(W+'tc')
    if tcs and txt(tcs[0]).strip().startswith('Fecha del informe'):
        log['fechas'].append('Fila: '+txt(tr)[:80]); tr.getparent().remove(tr)
d.save(dst)
json.dump(log,open(dst+'.log.json','w'),ensure_ascii=False,indent=0)
print(json.dumps(log,ensure_ascii=False,indent=0))
