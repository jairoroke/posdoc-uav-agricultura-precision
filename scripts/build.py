import sys, copy, re, json, io
sys.path.insert(0,'/home/usuario/scripts')
import docx, pdfplumber
from docx.shared import Pt, Cm, Emu
from docx.text.paragraph import Paragraph
from docx.table import Table
from align import align, body_elems, norm
from lxml import etree
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def q(t): return W+t
EVPDF='/mnt/project-files/posdoc-informe-2026/enviar/Evidencia_Informe_Avance_SECIHTI_2026_plantilla_SECIHTI.pdf'
TPL='/mnt/user-data/uploads/hearth/85793866-ddad-4f91-be38-c7bfc76382ca/85793866-ddad-4f91-be38-c7bfc76382ca'
ev=pdfplumber.open(EVPDF)
def frame_texts(n):
    L=(ev.pages[n-1].extract_text() or '').split('\n'); return L[1],L[0],L[2]  # label,title,subtitle
tpl=docx.Document(TPL); TB=[e for e in tpl.element.body]
FRAME=copy.deepcopy(TB[29])
COLMAP={'w:color="F2C200"':'w:color="44546A"','w:fill="111111"':'w:fill="44546A"','w:val="F2C200"':'w:val="FFFFFF"','w:fill="FFF8D6"':'w:fill="F2F2F2"','w:fill="F2C200"':'w:fill="3366FF"','w:fill="FFF3B0"':'w:fill="DEEAF6"'}
def recolor_xml(s):
    for a,b in COLMAP.items(): s=s.replace(a,b)
    return s
def make_frame(label,title,sub,width=9406):
    f=copy.deepcopy(FRAME)
    tbl=Table(f,None)
    cells=[c for c in f.iter(q('tc'))]
    def settext(tc,texts):
        ps=tc.findall(q('p'))
        for p,t in zip(ps,texts):
            rs=p.findall(q('r'))
            for r in rs[1:]: p.remove(r)
            ts=rs[0].findall(q('t'))
            ts[0].text=t
            for x in ts[1:]: rs[0].remove(x)
    settext(cells[0],[label]); settext(cells[1],[title,sub])
    # widths
    f.find(q('tblPr')).find(q('tblW')).set(q('w'),str(width))
    g=f.find(q('tblGrid')).findall(q('gridCol')); g[0].set(q('w'),'1650'); g[1].set(q('w'),str(width-1650))
    for tc,w in zip(cells,[1650,width-1650]): tc.find(q('tcPr')).find(q('tcW')).set(q('w'),str(w))
    return f
def pb_para(doc_el_maker=None):
    p=etree.SubElement(etree.Element('x'),q('p'))
    ppr=etree.SubElement(p,q('pPr')); etree.SubElement(ppr,q('pageBreakBefore'))
    sp=etree.SubElement(ppr,q('spacing')); sp.set(q('before'),'0'); sp.set(q('after'),'0'); sp.set(q('line'),'20'); sp.set(q('lineRule'),'exact')
    rpr=etree.SubElement(ppr,q('rPr')); sz=etree.SubElement(rpr,q('sz')); sz.set(q('val'),'2')
    return p
def cut_runs(p,keep_from,keep_to):
    """keep characters [keep_from,keep_to) of paragraph w:t text"""
    pos=0
    for t in list(p.iter(q('t'))):
        s=t.text or ''; a,b=pos,pos+len(s); pos=b
        lo=max(keep_from,a)-a; hi=min(keep_to,b)-a
        t.text = s[lo:hi] if hi>lo else ''
    if keep_from>0:
        for d in p.iter(q('drawing')): d.getparent().remove(d)
def piece(src,page,label,title,sub,hdr_line=True):
    doc,B,res,npages,_=align(src)
    first_kept=True
    for e,r in zip(B,res):
        body=e.getparent()
        if r[0]=='tbl':
            rows=e.findall(q('tr')); pages=r[1]
            if len(rows)!=len(pages):  # fallback whole table
                keep = page in pages
                if not keep: body.remove(e)
                continue
            if page not in pages: body.remove(e); continue
            for tr,pg in zip(rows,pages):
                hdr = tr.find(q('trPr')) is not None and tr.find(q('trPr')).find(q('tblHeader')) is not None
                if pg!=page and not (hdr and pages[0]<page): e.remove(tr)
        else:
            p1,p2,split=r[1],r[2],r[3]
            if not (p1<=page<=p2): body.remove(e); continue
            if p1!=p2 and split is not None:
                L=len(Paragraph(e,None).text)
                txt=Paragraph(e,None).text
                k=txt.find('reducido a 224×224 px; se ')
                if page==p1: cut_runs(e,0,split)
                else: cut_runs(e,split,10**9)
    # strip inner sectPr and page breaks
    for s in doc.element.body.iter(q('sectPr')):
        if s.getparent().tag==q('pPr'): s.getparent().remove(s)
    for x in list(doc.element.body.iter(q('pageBreakBefore'))): x.getparent().remove(x)
    for x in list(doc.element.body.iter(q('br'))):
        if x.get(q('type'))=='page': x.getparent().remove(x)
    # source header line
    hp=None
    if hdr_line:
        h=doc.sections[-1].header
        if h.paragraphs and h.paragraphs[0].text.strip(): hp=copy.deepcopy(h.paragraphs[0]._p)
    b=doc.element.body
    while True:
        els=[e for e in b if not e.tag.endswith('sectPr')]
        last=els[-1] if els else None
        if last is not None and last.tag==q('p') and not ''.join(last.itertext()).strip() and not last.findall('.//'+q('drawing')) and len(els)>1: b.remove(last)
        else: break
    first=b[0]
    first.addprevious(pb_para()); first.addprevious(make_frame(label,title,sub))
    if hp is not None: first.addprevious(hp)
    return doc
def recolor_doc(doc):
    # document + styles
    xml=etree.tostring(doc.element).decode()
    new=etree.fromstring(recolor_xml(xml))
    doc.element.body.getparent().replace(doc.element.body, new.find(q('body')))
    st=doc.styles.element; sx=recolor_xml(etree.tostring(st).decode())
    sx=re.sub(r'(<w:style [^>]*w:styleId="Heading[123]".*?<w:color w:val=")([0-9A-F]{6})', lambda m:m.group(1)+'3366FF', sx, flags=re.S)
    newst=etree.fromstring(sx)
    for c in list(st): st.remove(c)
    for c in list(newst): st.append(c)

def set_par_text(p,text):
    rs=p.findall(q('r'))
    if not rs: Paragraph(p,None).add_run(text); return
    ts=[t for t in rs[0].findall(q('t'))]
    for r in rs[1:]: p.remove(r)
    if ts:
        ts[0].text=text
        for x in ts[1:]: rs[0].remove(x)
def crop_img(pageno,bbox,path,res=220):
    pg=ev.pages[pageno-1]; im=pg.crop(bbox).to_image(resolution=res); im.save(path)
def photo_piece(n, tag, title, sub, intro, grid, notes, cols=3):
    """grid: list of (bbox,caption); notes: list of (paragraph text, bold_prefix) placed after grid"""
    doc,B,res,npages,_=align('VP')
    keep=B[:5]
    for e in B[5:]: e.getparent().remove(e)
    set_par_text(B[0],tag); set_par_text(B[1],title); set_par_text(B[2],sub)
    T=Table(B[3],doc)
    T.rows[4].cells[1].paragraphs[0].runs[0].text='v1.0 — 09/12/2026'
    for r in T.rows[4].cells[1].paragraphs[0].runs[1:]: r.text=''
    T._tbl.remove(T.rows[5]._tr)
    body=doc.element.body
    sect=body[-1]
    def addp(text,size=10,bold_prefix=None,italic=False,small=False):
        p=doc.add_paragraph()
        if bold_prefix:
            r=p.add_run(bold_prefix); r.bold=True; r.font.size=Pt(size); r.font.name='Arial'
        r=p.add_run(text); r.font.size=Pt(size); r.font.name='Arial'; r.italic=italic
        p.paragraph_format.space_after=Pt(4)
        return p
    addp(intro,10.5)
    rows=(len(grid)+cols-1)//cols
    tb=doc.add_table(rows=rows,cols=cols)
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    for i,(bbox,cap,wcm) in enumerate(grid):
        c=tb.cell(i//cols,i%cols); p=c.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        from docx.enum.text import WD_LINE_SPACING
        p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.SINGLE; p.paragraph_format.space_before=Pt(4); p.paragraph_format.space_after=Pt(0)
        fn=f'/tmp/rb/img_{n}_{i}.png'; crop_img(n,bbox,fn)
        p.add_run().add_picture(fn,width=Cm(wcm))
        p2=c.add_paragraph(); p2.alignment=WD_ALIGN_PARAGRAPH.CENTER; p2.paragraph_format.space_after=Pt(4)
        if ' · ' in cap:
            a,b=cap.split(' · ',1); r=p2.add_run(a); r.bold=True; r.font.size=Pt(7); r.font.name='Arial'
            r=p2.add_run(' · '+b); r.font.size=Pt(6.5); r.font.name='Arial'
        else:
            r=p2.add_run(cap); r.bold=True; r.font.size=Pt(8); r.font.name='Arial'
    for text,bp,size in notes: addp(text,size,bp)
    return doc

def cover_piece():
    d=docx.Document(TPL); b=d.element.body; els=list(b)
    for e in els[13:]:
        if not e.tag.endswith('sectPr'): b.remove(e)
    # update index table from 22-page pdf
    pg=ev.pages[0]; tabs=pg.extract_tables()
    rows=[r for r in max(tabs,key=len)]
    T=Table(els[9],d)
    # first line of cover subtitle
    for p in d.element.body.iter(q('p')):
        pass
    return d,rows,T

def rename_styles(doc,prefix):
    st=doc.styles.element
    ids=[s.get(q('styleId')) for s in st.findall(q('style'))]
    for s in st.findall(q('style')):
        sid=s.get(q('styleId'))
        if s.get(q('default'))=='1': continue
        s.set(q('styleId'),prefix+sid)
        n=s.find(q('name'));
        if n is not None: n.set(q('val'),prefix+' '+n.get(q('val')))
    defaults={s.get(q('styleId')) for s in st.findall(q('style')) if s.get(q('default'))=='1'}
    def fix(root):
        for tag in ('pStyle','rStyle','tblStyle','basedOn','next','link'):
            for x in root.iter(q(tag)):
                v=x.get(q('val'))
                if v in ids and v not in defaults: x.set(q('val'),prefix+v)
    fix(st); fix(doc.element.body)

def heading_blue(doc):
    st=doc.styles.element
    for s in st.findall(q('style')):
        if (s.get(q('styleId')) or '').endswith(('Heading1','Heading2','Heading3','Title')):
            for c in s.iter(q('color')): c.set(q('val'),'3366FF')
    for p in doc.element.body.iter(q('p')):
        ps=p.find(q('pPr')); sty=ps.find(q('pStyle')).get(q('val')) if ps is not None and ps.find(q('pStyle')) is not None else ''
        if 'Heading' in sty or sty.endswith('Title'):
            for c in p.iter(q('color')):
                if c.get(q('val')) in ('111111','1F1F1F'): c.set(q('val'),'3366FF')

def finish(doc):
    recolor_doc(doc); heading_blue(doc); return doc

def set_cell(cell,text):
    ps=cell.paragraphs
    for p in ps[1:]: p._p.getparent().remove(p._p)
    set_par_text(ps[0]._p,text)

def build_cover():
    d=docx.Document(TPL); b=d.element.body; els=list(b)
    for e in els[13:]:
        if not e.tag.endswith('sectPr'): b.remove(e)
    rows=max(ev.pages[0].extract_tables(),key=len)
    T=Table(els[9],d)
    tmpl=copy.deepcopy(T.rows[1]._tr)
    for r in list(T.rows)[1:]: T._tbl.remove(r._tr)
    for i,row in enumerate(rows[1:]):
        tr=copy.deepcopy(tmpl); T._tbl.append(tr)
        from docx.table import _Row
        R=_Row(tr,T)
        for c,v in zip(R.cells,row): set_cell(c,v.replace('\n',' '))
        # alternate shading consistent with template: copy fill from template row
    for p in b.iter(q('p')):
        for t in p.iter(q('t')):
            if t.text and '19 páginas' in t.text: t.text=t.text.replace('19 páginas','22 páginas')
    return d

SPECS=[(2,'A1',1),(3,'A1',4),(4,'A1',5),(5,'A1',7),(6,'A1',9),(7,'FOT1',None),(8,'A2',3),(9,'ANEXO',2),(10,'VP',1),(11,'VP',2),(12,'VP',3),(13,'FOT2a',None),(14,'FOT2b',None),(15,'A5',2),(16,'A6',2),(17,'A6',4),(18,'A9',1),(19,'A9',6),(20,'A9',7),(21,'A9',8),(22,'A9',9)]
def make(n,src,page):
    label,title,sub=frame_texts(n)
    if src=='FOT1':
        d=photo_piece(n,'FOT-01','Plataforma física: fotografías del dron','Dron Tarot F450 · hoja de 2 fotografías',
          'Fotografías del dron Tarot F450 aportadas por el becario. La fecha se indica solo cuando consta en la imagen.',
          [((116,306,354,485),'Fotografía 1',8.4),((363,306,497,485),'Fotografía 2',4.7)],
          [('Dron Tarot F450 con GPS en mástil y patas impresas en 3D, junto a un radiocontrol FlySky. Tomada el 23/09/2025 (fecha visible en la pantalla de la computadora), antes del inicio de la beca el 01/02/2026.','Fotografía 1. ',10),
           ('Dron Tarot F450 con computadora NVIDIA Jetson en caja de acrílico y cámara estéreo ZED en un soporte impreso en 3D; en el monitor, el escritorio de la Jetson con una ventana de la cámara ZED para seguimiento de cuerpos y detección de objetos. La fecha de la toma no aparece en la imagen ni en el archivo.','Fotografía 2. ',10),
           ('Hoja preparada en el marco de la estancia posdoctoral apoyada por la SECIHTI (solicitud 13678512).',None,7.5)],cols=2)
    elif src=='FOT2a':
        caps=['14:59:19 h · V01_0025','14:59:29 h · V01_0030','15:00:13 h · V01_0052','15:00:19 h · V01_0055','15:01:01 h · V01_0076','15:01:53 h · V01_0102','15:01:59 h · V01_0105']
        bb=[(117,329,236,419),(247,329,366,419),(376,329,496,419),(117,432,236,521),(247,432,366,521),(376,432,496,521),(117,536,236,625)]
        d=photo_piece(n,'FOT-02','Fotografías del vuelo piloto del 05/12/2026','Actividad A3 · parcela P01 · 14 fotografías de la base piloto v0.1',
          'Parcela P01 (San Antonio Sabanillas, Cardonal), fotos tomadas con el dron y las cámaras MAPIR Survey3N (RGB) y Survey3W (RGN). Las 14 están en el manifiesto de la base piloto v0.1. Hora local (EXIF en UTC menos 6 h); el código es su nombre en la base (V01_0025 = P01_20261205_V01_0025.jpg).',
          [(b_,c,4.2) for b_,c in zip(bb,caps)],
          [('160 disparos RAW + JPG entre 14:58:31 y 15:03:51 h. Aquí, 7 fotos de 14:59:19 a 15:01:59 h; las 7 quedaron incluidas en la base curada piloto-rgb-v0.1.','V01 · Survey3N (RGB). ',9.5)])
    elif src=='FOT2b':
        caps=['15:16:32 h · V02_0020','15:16:35 h · V02_0021','15:16:37 h · V02_0022','15:16:41 h · V02_0024','15:17:03 h · V02_0035','15:17:55 h · V02_0061','15:18:23 h · V02_0075']
        bb=[(117,110,236,200),(247,110,366,200),(376,110,496,200),(117,213,236,302),(247,213,366,302),(376,213,496,302),(117,317,236,406)]
        d=photo_piece(n,'','','','',[(b_,c,4.2) for b_,c in zip(bb,caps)],
          [('254 disparos entre 15:15:53 y 15:24:24 h. Aquí, 7 fotos de 15:16:32 a 15:18:23 h, antes de que la lente perdiera el enfoque (15:19:49 h); las 7 quedaron incluidas en piloto-rgn-v0.1. Abajo a la derecha, la cámara imprime la fecha, la hora UTC, la velocidad y las coordenadas.','V02 · Survey3W (RGN: rojo, verde e infrarrojo cercano), en falso color. ',9.5),
           ('Las fotos de esta hoja son copias reducidas; los originales, de 4000 × 3000 px, están en la base piloto v0.1 con su SHA-256 en el manifiesto de cada vuelo.',None,8),
           ('Hoja preparada en el marco de la estancia posdoctoral apoyada por la SECIHTI (solicitud 13678512).',None,7.5)])
        # drop the title block (first 5 elements incl. empty intro paragraph)
        b=d.element.body; els=[e for e in b if not e.tag.endswith('sectPr')]
        for e in els[:6]: b.remove(e)
        first=[e for e in b][0]
    else:
        d=piece(src,page,label,title,sub)
        if src=='A1': rename_styles(d,'A1x')
        return finish(d)
    # photo pieces: add frame + header line
    b=d.element.body; first=b[0]
    h=d.sections[-1].header; hp=copy.deepcopy(h.paragraphs[0]._p) if h.paragraphs and h.paragraphs[0].text.strip() else None
    first.addprevious(pb_para()); first.addprevious(make_frame(label,title,sub))
    if hp is not None: first.addprevious(hp)
    return finish(d)

if __name__=='__main__':
    from docxcompose.composer import Composer
    master=docx.Document('/tmp/rb/src/A2.docx'); mb=master.element.body
    for e in list(mb):
        if not e.tag.endswith('sectPr'): mb.remove(e)
    comp=Composer(master)
    cov=build_cover(); rename_styles(cov,'CVx'); comp.append(cov)
    only=[int(x) for x in sys.argv[1:]] or None
    for n,src,page in SPECS:
        if only and n not in only: continue
        comp.append(make(n,src,page)); print('page',n,'ok',flush=True)
    comp.save('/tmp/rb/Evidencia_editable.docx')
