import sys,re,copy
sys.path.insert(0,'/home/usuario/scripts')
import build as B
from build import *
FR={'A1':2,'A2':8,'ANEXO':9,'VP':10,'A5':15,'A6':16,'A9':18}
NP={'A1':11,'A2':11,'ANEXO':3,'VP':3,'A5':10,'A6':8,'A9':12}
orig_ft=B.frame_texts
def ft_for(src,page):
    l,t,s=orig_ft(FR[src]); s=re.sub(r'pág\. \d+ de \d+',f'pág. {page} de {NP[src]}',s); return l,t,s
order=[('A1',None),('FOT1',None),('A2',None),('ANEXO',None),('VP',None),('FOT2a',None),('FOT2b',None),('A5',None),('A6',None),('A9',None)]
specs=[];n=2;ranges={}
for src,_ in order:
    if src.startswith('FOT'):
        specs.append((n,src,None,{'FOT1':7,'FOT2a':13,'FOT2b':14}[src])); ranges[src]=(n,n); n+=1
    else:
        a=n
        for p in range(1,NP[src]+1): specs.append((n,src,p,None)); n+=1
        ranges[src]=(a,n-1)
TOTAL=n-1
print('TOTAL',TOTAL,ranges)
def make2(n,src,page,evpage):
    if src.startswith('FOT'):
        # photo pages: reuse make with original evidence page numbers for frame texts and crops
        return B.make(evpage,src,None)
    l,t,s=ft_for(src,page)
    d=B.piece(src,page,l,t,s)
    if src=='A1': B.rename_styles(d,'A1x')
    return B.finish(d)
def cover_full():
    d=B.build_cover()
    T=[e for e in d.element.body if e.tag==q('tbl')][1]
    from docx.table import Table
    Tb=Table(T,d)
    def rg(a,b): return f'{a}–{b}' if a!=b else str(a)
    inc={'A1':('Documento completo (11 págs.)',ranges['A1']),'Dron':('Las 2 fotografías',ranges['FOT1']),'A2':('Documento completo (11 págs.)',ranges['A2']),
         'A2 · A3':('Documento completo (3 págs.)',ranges['ANEXO']),'A3 · A5 · A8':('Documento completo (3 págs.)',ranges['VP']),'A3':('Las 14 fotografías',(ranges['FOT2a'][0],ranges['FOT2b'][1])),
         'A5 · A8':('Documento completo (10 págs.)',ranges['A5']),'A6':('Documento completo (8 págs.)',ranges['A6']),'A9 · A10':('Documento completo (12 págs.)',ranges['A9'])}
    for r in Tb.rows[1:]:
        key=r.cells[0].text.strip()
        if key in inc:
            set_cell(r.cells[2],inc[key][0]); set_cell(r.cells[3],rg(*inc[key][1]))
    for t in d.element.body.iter(q('t')):
        if t.text and '22 páginas' in t.text: t.text=t.text.replace('22 páginas',f'{TOTAL} páginas')
    return d
if __name__=='__main__':
    from docxcompose.composer import Composer
    master=docx.Document('/tmp/rb/src/A2.docx'); mb=master.element.body
    for e in list(mb):
        if not e.tag.endswith('sectPr'): mb.remove(e)
    comp=Composer(master)
    cov=cover_full(); B.rename_styles(cov,'CVx'); comp.append(cov)
    for n,src,page,evp in specs:
        comp.append(make2(n,src,page,evp))
    comp.save('/tmp/rb/Evidencia_editable.docx')
    import json; json.dump({'total':TOTAL,'ranges':ranges},open('/tmp/rb/full_ranges.json','w'))
