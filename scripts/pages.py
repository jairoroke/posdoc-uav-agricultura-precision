import docx, pdfplumber, re, json, sys
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def norm(s): return re.sub(r'[^0-9a-záéíóúñü]','',s.lower())
def assign(name):
    d=docx.Document(f'/tmp/rb/src/{name}.docx')
    pdf=pdfplumber.open(f'/tmp/rb/src/{name}.pdf')
    pages=[]
    for p in pdf.pages:
        t=p.extract_text() or ''
        lines=t.split('\n')
        # drop header (first line) and footer (last line)
        pages.append(norm(' '.join(lines[1:-1])))
    starts=[];acc=0;big=''
    for t in pages: starts.append(len(big)); big+=t
    cur=0; res=[]; curpage=0
    body=[e for e in d.element.body if not e.tag.endswith('sectPr')]
    for i,el in enumerate(body):
        t=norm(''.join(el.itertext()))
        if len(t)>=6:
            key=t[:30]
            j=big.find(key,cur)
            if j<0 or j-cur>4000:
                key=t[:12]; j2=big.find(key,cur)
                if j2>=0 and j2-cur<4000: j=j2
                else: j=-1
            if j>=0:
                pg=max(k for k,s in enumerate(starts) if s<=j); curpage=pg
                cur=j+min(len(t),len(big)-j)//2
        res.append(curpage)
    return res, len(pdf.pages)
if __name__=='__main__':
    out={}
    for n in sys.argv[1:]:
        r,np_=assign(n); out[n]=r
        from collections import Counter
        print(n, np_, sorted(Counter(r).items()))
    json.dump(out,open('/tmp/rb/pages.json','w'))
