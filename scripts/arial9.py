import sys,docx
from docx.oxml.ns import qn
W=lambda t:qn('w:'+t)
d=docx.Document(sys.argv[1])
ORDER=['rStyle','rFonts','b','bCs','i','iCs','caps','smallCaps','strike','dstrike','outline','shadow','emboss','imprint','noProof','snapToGrid','vanish','webHidden','color','spacing','w','kern','position','sz','szCs']
def fix_rPr(rPr):
    f=rPr.find(W('rFonts'))
    if f is None:
        f=rPr.makeelement(W('rFonts'),{}); 
        st=rPr.find(W('rStyle'))
        if st is not None: st.addnext(f)
        else: rPr.insert(0,f)
    for a in ('asciiTheme','hAnsiTheme','cstheme','eastAsiaTheme'):
        if f.get(W(a)) is not None: del f.attrib[W(a)]
    for a in ('ascii','hAnsi','cs','eastAsia'): f.set(W(a),'Arial')
    for tag in ('sz','szCs'):
        e=rPr.find(W(tag))
        if e is None:
            e=rPr.makeelement(W(tag),{})
            # insert after last element whose order index < tag
            idx=ORDER.index(tag); pos=None
            for k,c in enumerate(list(rPr)):
                nm=c.tag.split('}')[1]
                if nm in ORDER and ORDER.index(nm)<idx: pos=k
            rPr.insert(pos+1 if pos is not None else 0,e)
        e.set(W('val'),'18')
def walk(root):
    n=0
    for r in root.iter(W('r')):
        rPr=r.find(W('rPr'))
        if rPr is None: rPr=r.makeelement(W('rPr'),{}); r.insert(0,rPr)
        fix_rPr(rPr); n+=1
    for p in root.iter(W('pPr')):
        rp=p.find(W('rPr'))
        if rp is not None: fix_rPr(rp)
    return n
n=walk(d.element.body)
for s in d.sections:
    for hf in (s.header,s.footer,s.first_page_header,s.first_page_footer,s.even_page_header,s.even_page_footer):
        try: n+=walk(hf._element)
        except Exception: pass
st=d.styles.element
for rPr in st.iter(W('rPr')): fix_rPr(rPr)
for s in st.iter(W('style')):
    if s.get(W('type')) in ('paragraph','character','table') and s.find(W('rPr')) is None:
        rPr=s.makeelement(W('rPr'),{}); s.append(rPr); fix_rPr(rPr)
print('runs',n)
d.save(sys.argv[2])
