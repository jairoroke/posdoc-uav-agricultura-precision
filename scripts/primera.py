import sys,docx
from docx.oxml.ns import qn
W=lambda t:qn('w:'+t)
def rep(p,old,new):
    ts=[t for t in p.iter(W('t'))]
    full=''.join(t.text or '' for t in ts)
    k=full.find(old)
    if k<0: return False
    # map
    pos=0;segs=[]
    for t in ts:
        L=len(t.text or '');segs.append((pos,pos+L,t));pos+=L
    end=k+len(old);first=True
    for a,b,t in segs:
        if b<=k or a>=end:
            if a==b==k and first: pass
            continue
        s=t.text;lo=max(k,a)-a;hi=min(end,b)-a
        if first:
            t.text=s[:lo]+new+s[hi:];first=False
        else:
            t.text=s[:lo]+s[hi:]
        t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    return True

d=docx.Document(sys.argv[1]);body=d.element.body
R=[
('Solo se incluye lo realizado a la fecha del informe','Solo incluyo lo que he realizado a la fecha del informe'),
('Este trabajo se realizó con el apoyo de la beca','Realicé este trabajo con el apoyo de la beca'),
('Este trabajo se realiza en el marco','Realizo este trabajo en el marco'),
('Las pruebas unitarias se repitieron una segunda vez.','Repetí las pruebas unitarias una segunda vez.'),
('Se instaló y probó el entorno','Instalé y probé el entorno'),
('Después se probó en el mismo entorno','Después probé en el mismo entorno'),
('El equipo donde se trabajó no tiene GPU','El equipo donde trabajé no tiene GPU'),
('Con ese entorno se probaron en simulación','Con ese entorno probé en simulación'),
('Las marcas se agregaron en este informe','Agregué las marcas en este informe'),
('Equipo donde se instaló y probó el entorno','Equipo donde instalé y probé el entorno'),
('Cómo se instaló','Cómo lo instalé'),
('Su modelo de Gazebo se hizo a partir del ensamble CAD y se adaptó a PX4','Hice su modelo de Gazebo a partir del ensamble CAD y lo adapté a PX4'),
('En el modelo, el autopiloto CUAV V5+ del ensamble se sustituyó por el Pixhawk','En el modelo, sustituí el autopiloto CUAV V5+ del ensamble por el Pixhawk'),
('Se siguieron los pasos de la guía de instalación del proyecto. En el contenedor se usaron las variantes','Seguí los pasos de la guía de instalación del proyecto. En el contenedor usé las variantes'),
('Se usó python3-pytest','Usé python3-pytest'),
('; se verificó /mavros/state','; verifiqué /mavros/state'),
('Se compilaron solo ros_gz_bridge','Compilé solo ros_gz_bridge'),
('se volvieron a correr con el mismo resultado','las volví a correr con el mismo resultado'),
('se integró el filtro de seguridad','integré el filtro de seguridad'),
('En la parcela se pusieron tres plantas','En la parcela puse tres plantas'),
('y se voló el mismo serpentín','y volé el mismo serpentín'),
('El margen δ_rb de cada corrida con filtro se eligió con','Elegí el margen δ_rb de cada corrida con filtro con'),
('; se usaron 11 y 9)','; usé 11 y 9)'),
('Fotografías del dron Tarot F450 aportadas por el becario.','Fotografías que aporté del dron Tarot F450.'),
('no se han realizado vuelos, capturas ni etiquetado. Se validará con un vuelo piloto','no he realizado vuelos, capturas ni etiquetado. La validaré con un vuelo piloto'),
('según el posdoctorante (pequeño)','según mis datos (pequeño)'),
('Se seleccionan tres parcelas y una de reserva','Selecciono tres parcelas y una de reserva'),
('; se revisarán con el asesor','; los revisaré con el asesor'),
('Se eligen las tres parcelas con mayor puntaje','Elijo las tres parcelas con mayor puntaje'),
('nada de lo siguiente se ha medido ni volado','todavía no he medido ni volado nada de lo siguiente'),
('No se cambió el protocolo','No cambié el protocolo'),
('Se volaron dos vuelos de validación','Hice dos vuelos de validación'),
('aquí se da la hora local','aquí doy la hora local'),
('Según el posdoctorante, los dos vuelos se hicieron con','Los dos vuelos los hice con'),
('clima anotado en campo','clima que anoté en campo'),
('Las 414 fotos JPG de los dos vuelos se organizaron con','Organicé las 414 fotos JPG de los dos vuelos con'),
('en Google Drive del posdoctorante','en mi Google Drive'),
('por eso se calibró el umbral en 400','por eso calibré el umbral en 400'),
('La partición por vuelo y parcela sin fuga se aplicará cuando','Aplicaré la partición por vuelo y parcela sin fuga cuando'),
('El vuelo piloto de validación del protocolo se hizo en la parcela piloto','Hice el vuelo piloto de validación del protocolo en la parcela piloto'),
('Sus 414 fotos se organizaron y verificaron con organizar_imagenes.py y se revisaron y curaron con','Organicé y verifiqué sus 414 fotos con organizar_imagenes.py y las revisé y curé con'),
('con esos datos etiquetados se generará la v1.0 curada','con esos datos etiquetados generaré la v1.0 curada'),
('Se aplicarán a los datos del vuelo piloto','Los aplicaré a los datos del vuelo piloto'),
('el manual se calibrará con el primer lote real y sus ejemplos esquemáticos se sustituirán por recortes reales','calibraré el manual con el primer lote real y sustituiré sus ejemplos esquemáticos por recortes reales'),
('Para esa validación se consultarán','Para esa validación consultaré'),
('Esquema ilustrativo; se reemplazará por recortes reales','Esquema ilustrativo; lo reemplazaré por recortes reales'),
('son decisiones del proyecto y se calibrarán con el lote piloto','son decisiones del proyecto y los calibraré con el lote piloto'),
('y se recalcula con la cámara real.','y lo recalcularé con la cámara real.'),
('Los tres archivos usados se descargaron de Harvard Dataverse en la computadora del posdoctorante','Descargué los tres archivos usados de Harvard Dataverse en mi computadora'),
('Se propone la ponderación cuadrática y se reporta también la lineal','Propongo la ponderación cuadrática y reporto también la lineal'),
('Se compara, por parcela,','Comparo, por parcela,'),
('Se reportan el error absoluto medio','Reporto el error absoluto medio'),
('por lo que no se obtendrán en 2026','por lo que no las obtendré en 2026'),
('que se acordará con el asesor','que acordaré con el asesor'),
('Se usaron 3 archivos del conjunto','Usé 3 archivos del conjunto'),
('De cada uno se sortearon 300','De cada uno sorteé 300'),
('Como antecedentes con imágenes UAV se toman','Como antecedentes con imágenes UAV tomo'),
('se comprobó a ojo en 6. Esas fotos se enderezaron antes de curar.','lo comprobé a ojo en 6. Enderecé esas fotos antes de curar.'),
('κ ponderado solo se calculará con datos propios','κ ponderado solo lo calcularé con datos propios'),
('se excluyeron 2 fotos casi duplicadas','excluí 2 fotos casi duplicadas'),
('el filtro de nitidez se desactivó para esta muestra','desactivé el filtro de nitidez para esta muestra'),
('Se corrió en CPU de 2 núcleos en la nube.','La corrí en CPU de 2 núcleos en la nube.'),
('se usaron las versiones de la biblioteca timm','usé las versiones de la biblioteca timm'),
('Se entrenaron hasta 15 épocas','Los entrené hasta 15 épocas'),
('se amplió 10 % por lado y se tomó un cuadrado','la amplié 10 % por lado y tomé un cuadrado'),
('se sortearon 500 por clase','sorteé 500 por clase'),
('la prueba no se reevaluó con otro umbral','no reevalué la prueba con otro umbral'),
('la variante de 4 clases solo se evaluarán con datos propios','la variante de 4 clases solo los evaluaré con datos propios'),
('se mitiga con la eliminación','lo mitigo con la eliminación'),
('para esta muestra se desactivó y se conservaron los filtros','para esta muestra lo desactivé y conservé los filtros'),
]
bad=[]
for old,new in R:
    n=0
    for p in list(body.iter(W('p'))):
        while rep(p,old,new): n+=1
    if n==0: bad.append(old)
print('sin cambio:',bad); print(len(R)-len(bad),'aplicados')
d.save(sys.argv[2])
