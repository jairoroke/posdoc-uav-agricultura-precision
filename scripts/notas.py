import copy,sys
from docx import Document
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
d=Document(sys.argv[1]); body=d.element.body
def txt(e): return ''.join(t.text or '' for t in e.iter(W+'t'))
NOTES={
'A1':'Nota sobre este extracto: del informe original (11 págs.) se incluyen las págs. 1, 4, 5, 7 y 9, que muestran el equipo, el software instalado y los resultados de las pruebas. Para que la evidencia sea breve y no pase de 2 MB se omiten 2. Relación con el proyecto, el inicio de 3. Equipo de cómputo utilizado, 6. Problemas encontrados y cómo se resolvieron, 7.1 Pruebas del código, la continuación de 7.3, 8. Pendientes, 9. Conclusión y 10. Evidencias. Por eso la numeración salta, por ejemplo de 1 a 4 y de 5 a 7.2. El informe completo está disponible si se solicita.',
'A2':'Nota: extracto de la pág. 3 de 11 del protocolo (criterios de selección de parcelas). Se omiten 1. Objetivo y alcance, 2. Marco normativo y permisos, 3.3 y 3.4, y las secciones 4 a 8.',
'ANEXO':'Nota: extracto de la pág. 2 de 3 del anexo (secciones 2 a 4). Se omiten 1. Qué cambia y 5. Lo que falta para cerrar el recálculo.',
'A5':'Nota: extracto de la pág. 2 de 10 del manual (secciones 2 y 3). Se omiten 1. Objetivo, alcance y estado, y las secciones 4 a 12 (metadatos, respaldo, integridad, versionado, trazabilidad, roles, privacidad, curación y referencias).',
'A6':'Nota: extracto de las págs. 2 y 4 de 8 de la guía. Se omiten 1. Propósito, alcance y roles; 2.3 Qué no se etiqueta y el inicio de 3. Ejemplos visuales; y las secciones 4 a 6 (reglas, flujo de trabajo y control de calidad, anexos).',
'A9':'Nota: extracto de las págs. 1 y 6 a 9 de 12 del reporte. Se omiten las págs. 2 a 5 (fórmulas desde 2.2, 3. Interpretación de la meta, 4. Protocolo de evaluación y 5.1 Datos públicos) y 10 a 12 (final de 7. Limitaciones, 8. Reproducibilidad y 9. Referencias).',
}
FRAME={'A2':'pág. 3 de 11','ANEXO':'MAPIR Survey3 · pág. 2 de 3','A5':'trazabilidad de datos · pág. 2 de 10','A6':'gusano cogollero · pág. 2 de 8','A9':'métricas base · pág. 1 de 12'}
# template body paragraph
tmpl=None
for p in body.iter(W+'p'):
    if txt(p).startswith('Se instaló y probó el entorno'): tmpl=p;break
def mk(text):
    np_=copy.deepcopy(tmpl)
    for r in np_.findall(W+'r'): np_.remove(r)
    P=Paragraph(np_,None); r=P.add_run(text); r.italic=True; r.font.size=Pt(8.5); r.font.color.rgb=RGBColor(0x59,0x59,0x59)
    pf=P.paragraph_format; pf.space_before=Pt(4); pf.space_after=Pt(4)
    return np_
kids=list(body)
# A1
for p in body.iter(W+'p'):
    if 'Con el filtro, el dron las rodeó' in txt(p): p.addnext(mk(NOTES['A1'])); print('A1');break
for k,key in FRAME.items():
    kids=list(body)
    for i,e in enumerate(kids):
        if e.tag==W+'tbl' and key in txt(e):
            j=i+1
            while kids[j].tag!=W+'p' or 'CDA-IPN' not in txt(kids[j]): j+=1
            kids[j].addnext(mk(NOTES[k])); print(k); break
d.save(sys.argv[2])
