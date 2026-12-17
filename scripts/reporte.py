import sys
from docx import Document
from docx.oxml.ns import qn
src,dst=sys.argv[1],sys.argv[2]
d=Document(src)
def allparas():
    for p in d.element.body.iter(qn('w:p')): yield p
def ptext(p): return [t for t in p.iter(qn('w:t'))]
def rep(old,new):
    n=0
    for p in allparas():
        ts=ptext(p); full=''.join(t.text or '' for t in ts)
        k=full.find(old)
        if k<0: continue
        o,nw=old,new
        pre=0
        while pre<min(len(o),len(nw)) and o[pre]==nw[pre]: pre+=1
        suf=0
        while suf<min(len(o),len(nw))-pre and o[-1-suf]==nw[-1-suf]: suf+=1
        k=k+pre; old_c=o[pre:len(o)-suf]; new_c=nw[pre:len(nw)-suf]
        if not old_c: 
            # pure insertion: attach to the run holding char k-1
            old_c=o[pre-1:pre] if pre>0 else o[:1]; new_c=old_c+new_c if pre>0 else new_c+old_c; k=k-1 if pre>0 else k
        pos=0; idx=[]
        for i,t in enumerate(ts):
            a=pos; b=pos+len(t.text or ''); pos=b
            if b>k and a<k+len(old_c): idx.append((i,a))
        i0,a0=idx[0]
        joined=''.join(ts[i].text or '' for i,_ in idx)
        s=k-a0; e=s+len(old_c)
        ts[i0].text=joined[:s]+new_c+joined[e:]
        ts[i0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        for i,_ in idx[1:]: ts[i].text=''
        n+=1
    if n==0: print('NO MATCH:',old[:70])
    return n
R=[
# índice
('Manual de organización, respaldo y trazabilidad de datos','Reporte de organización, respaldo y trazabilidad de datos'),
('Manual de etiquetado de daño por gusano cogollero','Reporte de la guía de etiquetado del daño por gusano cogollero'),
# A1
('Las versiones salen de la bitácora','Las versiones se tomaron de la bitácora'),
('El mundo de la parcela se genera con','El mundo de la parcela se generó con'),
('5. Procedimiento de instalación','5. Instalación realizada'),
('En un equipo del CDA-IPN con Ubuntu 24.04 se usan los scripts instalacion/01 a 05, que instalan por apt.','Para los equipos del CDA-IPN con Ubuntu 24.04 quedaron listos los scripts instalacion/01 a 05, que instalan por apt.'),
('Inventario del equipo: bash instalacion/00_verificar_entorno.sh → resultados/entorno.json.','Inventario del equipo: se levantó con instalacion/00_verificar_entorno.sh (resultados/entorno.json).'),
('ROS 2 Jazzy: instalacion/nube/01n_instalar_ros2_jazzy_binario.sh','ROS 2 Jazzy: se instaló con instalacion/nube/01n_instalar_ros2_jazzy_binario.sh'),
('Gazebo Harmonic y puente ros_gz: instalacion/nube/02n_instalar_gazebo_harmonic.sh','Gazebo Harmonic y puente ros_gz: se instalaron con instalacion/nube/02n_instalar_gazebo_harmonic.sh'),
('MAVROS con PX4 SITL: /mavros/state con connected = true y la pose del dron publicada.','MAVROS con PX4 SITL: /mavros/state dio connected = true y se publicó la pose del dron.'),
('Nodo de la misión: despegue,','Nodo de la misión: completó despegue,'),
('con la interfaz de Gazebo abierta: MUNDO=parcela_maiz_mazorca VEHICULO=tarot_f450 bash ejecutar_simulacion_nube.sh. El nodo despega el Tarot F450, recorre','con la interfaz de Gazebo abierta (MUNDO=parcela_maiz_mazorca VEHICULO=tarot_f450 bash ejecutar_simulacion_nube.sh). El nodo despegó el Tarot F450, recorrió'),
(', regresa y aterriza, todo en modo OFFBOARD. Los valores de la tabla 5 salen de',', regresó y aterrizó, todo en modo OFFBOARD. Los valores de la tabla 5 se tomaron de'),
('Corrida   con la interfaz','Corrida hecha con la interfaz'),
# A2
('Se seleccionan tres parcelas y una de reserva:','Se definió seleccionar tres parcelas y una de reserva:'),
('Pesos, escala y umbral son decisiones del proyecto que priorizan','Pesos, escala y umbral se fijaron para priorizar'),
('durante el ciclo; se revisarán con el asesor.','durante el ciclo; están en revisión con el asesor.'),
('3.1 Criterios eliminatorios (deben cumplirse todos)','3.1 Criterios eliminatorios definidos (se exigen todos)'),
('Cada criterio se califica de 0 a 3','Se acordó calificar cada criterio de 0 a 3'),
('Se eligen las tres parcelas con mayor puntaje; una candidata con menos de 60 puntos se sustituye (umbral del proyecto).','Se eligen las tres de mayor puntaje; el umbral fijado para aceptar una candidata es de 60 puntos.'),
('Tiempoasda de traslado','Tiempo de traslado'),
('4. Lo que implica para el protocolo','4. Conclusiones para el protocolo'),
('F1 a 10 m no conviene con la Survey3N.','Se concluyó que F1 a 10 m no conviene con la Survey3N.'),
# Vuelo piloto
('Antes de la campaña, revisar la fijación del enfoque de la lente de la Survey3W y repetir una prueba de vibración en tierra.','Antes de la campaña se revisará la fijación del enfoque de la lente de la Survey3W y se repetirá una prueba de vibración en tierra.'),
(', que deberá tomarse en cada vuelo.','; se acordó tomarla en cada vuelo.'),
# A5
('2. Ciclo de vida de los datos','2. Ciclo de vida de los datos definido'),
('Cada imagen recorre cinco etapas; la trazabilidad permite recorrerlas en sentido inverso','Se definieron cinco etapas para cada imagen; con la trazabilidad se recorren en sentido inverso'),
('Reglas:','Reglas establecidas:'),
('los crudos son inmutables;','los crudos no se modifican;'),
('3. Estructura de carpetas y convención de nombres','3. Estructura de carpetas y convención de nombres adoptadas'),
('La estructura es la misma en la copia de trabajo y en cada respaldo:','Se implementó la misma estructura en la copia de trabajo y en cada respaldo:'),
# A6
('Tabla 2. Convenciones de archivos.','Tabla 2. Convenciones de archivos definidas.'),
('Tras cada exportación se verifica que el orden sea exactamente este (coincide con el orden alfabético de los nombres); si no, se remapea antes de entrenar.','Se estableció verificar este orden tras cada exportación (coincide con el orden alfabético de los nombres) y remapearlo antes de entrenar si cambia.'),
('Se etiquetan con el nombre que asignó organizar_imagenes.py; nunca se renombran ni se editan.','Conservan el nombre que asignó organizar_imagenes.py; se acordó no renombrarlas ni editarlas.'),
('Para un detector de 2 clases se fusiona con','Para un detector de 2 clases se previó fusionarlas con'),
('2. Clases y criterios','2. Clases y criterios definidos'),
('La unidad etiquetada es la planta de maíz dañada. La severidad va codificada en la clase,','Se definió como unidad de etiquetado la planta de maíz dañada y se codificó la severidad en la clase,'),
# A9
('Este reporte define las métricas base del proyecto y el protocolo para obtenerlas','En este reporte se definieron las métricas base del proyecto y el protocolo para obtenerlas'),
('Las teselas se obtienen recortando','Las teselas se obtuvieron recortando'),
('YOLOv8n se entrena a 640 px.','YOLOv8n se entrenó a 640 px.'),
('5.3 Cómo calcula las métricas evaluar_detector.py','5.3 Cálculo de las métricas con evaluar_detector.py'),
('Lee la verdad de terreno','Se leyeron la verdad de terreno'),
(', un archivo por imagen, y aplica --fusionar a ambas.',', un archivo por imagen, y se aplicó --fusionar a ambas.'),
('empareja de forma voraz según 2.1; cada caja verdadera se usa una sola vez.','se emparejó de forma voraz según 2.1; cada caja verdadera se usó una sola vez.'),
('Calcula AP de 101 puntos','Se calculó AP de 101 puntos'),
('(por eso se guardan con confianza baja','(por eso se guardaron con confianza baja'),
('Calcula P, R y F1','Se calcularon P, R y F1'),
('Construye la matriz de confusión con fondo: primero empareja dentro de cada clase','Se construyó la matriz de confusión con fondo: primero se emparejó dentro de cada clase'),
('y después empareja sin mirar la clase','y después, sin mirar la clase,'),
('lo restante va a','lo restante fue a'),
('Escribe metricas.json y metricas.md en --salida. Es implementación propia','Los resultados se guardaron en metricas.json y metricas.md (--salida). Es implementación propia'),
('Conjunto de prueba de cada corrida, leído de su metricas.json.','Cifras del conjunto de prueba de cada corrida, leídas de su metricas.json.'),
]
for o,n in R: rep(o,n)
d.save(dst)
