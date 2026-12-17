import docx, pdfplumber, re, copy
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
NORM=re.compile(r'[^0-9a-záéíóúñü]')
def norm(s): return NORM.sub('',s.lower())
def page_texts(pdfpath):
    pdf=pdfplumber.open(pdfpath); out=[]
    for p in pdf.pages:
        lines=(p.extract_text() or '').split('\n'); out.append(norm(' '.join(lines[1:-1])))
    return out
def para_text(p): return ''.join(t.text or '' for t in p.iter(W+'t'))
def units(body):
    """yield (kind, element, parent_tbl) units: paragraphs at top level, table rows"""
    U=[]
    for el in body:
        if el.tag==W+'p': U.append(['p',el,None])
        elif el.tag==W+'tbl':
            rows=el.findall(W+'tr')
            for r in rows: U.append(['tr',r,el])
        elif el.tag.endswith('sectPr'): pass
        else: U.append(['x',el,None])
    return U
def locate(docxpath,pdfpath):
    d=docx.Document(docxpath); pages=page_texts(pdfpath)
    starts=[];big=''
    for t in pages: starts.append(len(big)); big+=t
    starts.append(len(big))
    U=units(list(d.element.body)); cur=0
    for u in U:
        t=norm(''.join(u[1].itertext())); u.append(None); u.append(t)
        if len(t)>=4:
            key=t[:40]; j=big.find(key,cur)
            if j<0 or j-cur>3000:
                for L in (20,10,6):
                    j=big.find(t[:L],cur)
                    if 0<=j and j-cur<3000: break
                else: j=-1
            if j>=0:
                u[3]=j; cur=j+len(t) if big[j:j+len(t)]==t else j+len(t)//2
    # fill missing positions with next known
    nxt=None
    for u in reversed(U):
        if u[3] is None: u[3]=nxt if nxt is not None else len(big)
        else: nxt=u[3]
    return d,U,starts,big
def pg(starts,j):
    return max(k for k in range(len(starts)-1) if starts[k]<=j) if j<starts[-1] else len(starts)-2
