import sys,pypdfium2 as p
d=p.PdfDocument(sys.argv[1])
keys=['Informe de instalación y pruebas iniciales · pág','Hoja de fotografías del dron','Protocolo de vuelos y selección de parcelas v1.1 · pág','Anexo al protocolo: tabla de vuelo con las cámaras MAPIR Survey3 (02','Vuelo piloto y base piloto v0.1','Fotografías del vuelo piloto · pág','Manual de organización, respaldo y trazabilidad de datos · pág','Manual de etiquetado de daño por gusano cogollero (27/09/2026) · pág','Reporte técnico de métricas base v1.0 · pág']
for i in range(len(d)):
    pg=d[i];tp=pg.get_textpage();H=pg.get_height()
    for k in keys:
        s=tp.search(k[:40]);r=s.get_next()
        if r:
            box=tp.get_charbox(r[0]);print(i+1,round((H-box[3])/H,2),k[:30])
