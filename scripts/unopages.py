import uno, sys, json, time, subprocess, os
from com.sun.star.beans import PropertyValue
def P(n,v): p=PropertyValue(); p.Name=n; p.Value=v; return p
proc=subprocess.Popen(['soffice','--headless','--invisible','--norestore','--accept=socket,host=localhost,port=2002;urp;'])
time.sleep(6)
local=uno.getComponentContext(); res=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
for i in range(20):
    try: ctx=res.resolve('uno:socket,host=localhost,port=2002;urp;StarOffice.ComponentContext'); break
    except Exception: time.sleep(1)
desk=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
out={}
for path in sys.argv[1:]:
    doc=desk.loadComponentFromURL(uno.systemPathToFileUrl(os.path.abspath(path)),'_blank',0,(P('Hidden',True),))
    vc=doc.getCurrentController().getViewCursor(); T=doc.getText()
    def page(r): vc.gotoRange(r,False); return vc.getPage()
    items=[]
    en=T.createEnumeration()
    while en.hasMoreElements():
        el=en.nextElement()
        if el.supportsService('com.sun.star.text.TextTable'):
            rows={}
            for nm in el.getCellNames():
                r=int(''.join(c for c in nm if c.isdigit()))
                if r not in rows:
                    rows[r]=page(el.getCellByName(nm).getText().getStart())
            items.append(['tbl',[rows[k] for k in sorted(rows)],el.getCellByName(el.getCellNames()[0]).getString()[:40]])
        else:
            p1=page(el.getStart()); p2=page(el.getEnd()); split=None
            if p1!=p2:
                s=el.getString(); lo,hi=0,len(s)
                while lo<hi:
                    mid=(lo+hi)//2
                    tc=T.createTextCursorByRange(el.getStart()); tc.goRight(mid,False)
                    if page(tc)>p1: hi=mid
                    else: lo=mid+1
                split=lo
            items.append(['p',p1,p2,split,len(el.getString()),el.getString()[:40]])
    out[os.path.basename(path)]={'items':items,'pages':doc.getCurrentController().PageCount}
    doc.close(True)
json.dump(out,open('/tmp/rb/uno_pages.json','w'))
proc.terminate()
