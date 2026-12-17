import json, docx, re
from docx.text.paragraph import Paragraph
from docx.table import Table
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def norm(s): return re.sub(r'[^0-9a-záéíóúñü]','',s.lower())
def body_elems(doc): return [e for e in doc.element.body if not e.tag.endswith('sectPr')]
def etext(e,doc):
    if e.tag==W+'p': return Paragraph(e,doc).text
    if e.tag==W+'tbl':
        try: return Table(e,doc).cell(0,0).text
        except Exception: return ''
    return ''
def align(name):
    U=json.load(open('/tmp/rb/uno_pages.json'))[name+'.docx']
    items=U['items']; doc=docx.Document(f'/tmp/rb/src/{name}.docx'); B=body_elems(doc)
    res=[None]*len(B); j=0
    for i,e in enumerate(B):
        t=norm(etext(e,doc))[:15]
        kind='tbl' if e.tag==W+'tbl' else 'p'
        # search forward in items for match
        for k in range(j, min(j+4,len(items))):
            it=items[k]; ut=norm(it[-1])[:15]
            if it[0]==kind and ut==t:
                res[i]=it; j=k+1; break
    # fill unmatched: page of neighbor
    for i in range(len(B)):
        if res[i] is None:
            prev=next((res[k] for k in range(i-1,-1,-1) if res[k]),None)
            nxt=next((res[k] for k in range(i+1,len(B)) if res[k]),None)
            pp=(prev[2] if prev and prev[0]=='p' else (prev[1][-1] if prev else 1))
            np_=(nxt[1] if nxt and nxt[0]=='p' else (nxt[1][0] if nxt else pp))
            res[i]=['p',np_ if pp!=np_ and B[i].findall('.//'+W+'drawing') else pp, None,None,0,'']
            res[i][2]=res[i][1]
    unmatched=sum(1 for i in range(len(B)) if not res[i][-1] and norm(etext(B[i],doc)))
    return doc,B,res,U['pages'],unmatched
if __name__=='__main__':
    for n in ['A1','A2','ANEXO','VP','A5','A6','A9']:
        doc,B,res,np_,um=align(n); print(n,np_,len(B),'unmatched-with-text',um)
