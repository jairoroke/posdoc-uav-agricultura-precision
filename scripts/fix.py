import sys, copy, docx
sys.path.insert(0,'/home/usuario/scripts')
from build import q, TPL, Paragraph
from docx.shared import Cm
from lxml import etree
d=docx.Document('/tmp/rb/Evidencia_editable.docx')
s=d.sections[-1]
s.top_margin=Cm(1.3); s.bottom_margin=Cm(1.7); s.header_distance=Cm(0.5); s.footer_distance=Cm(0.6)
s.left_margin=Cm(2.5); s.right_margin=Cm(2.5)
s.different_first_page_header_footer=False
# header empty
h=s.header._element
for c in list(h): h.remove(c)
etree.SubElement(h,q('p'))
f=s.footer._element
for c in list(f): f.remove(c)
tpl=docx.Document(TPL)
for c in tpl.sections[0].footer._element: f.append(copy.deepcopy(c))
# style PieEvidencia may be missing: drop pStyle
for ps in f.iter(q('pStyle')): ps.getparent().remove(ps)
# cover section break: before first frame (first pb_para with pageBreakBefore after cover)
body=d.element.body
first_pb=next(p for p in body.iter(q('p')) if p.find(q('pPr')) is not None and p.find(q('pPr')).find(q('pageBreakBefore')) is not None)
prev=first_pb.getprevious()
while prev is not None and prev.tag!=q('p'): prev=prev.getprevious()
sp=copy.deepcopy(body.find(q('sectPr')))
for tag,val in (('top',864),('bottom',864),('left',864),('right',864)):
    sp.find(q('pgMar')).set(q(tag),str(val))
ppr=prev.find(q('pPr'))
if ppr is None: ppr=etree.SubElement(prev,q('pPr')); prev.insert(0,ppr)
ppr.append(sp)
# next section starts new page anyway; remove pageBreakBefore on first frame para to avoid blank page
first_pb.find(q('pPr')).remove(first_pb.find(q('pPr')).find(q('pageBreakBefore')))
d.core_properties.title='Evidencia del Informe de Avance 2026 (Formato_IAV_EPM)'
d.core_properties.author='Jairo Olguín Roque'
d.save('/tmp/rb/Evidencia_editable2.docx')
