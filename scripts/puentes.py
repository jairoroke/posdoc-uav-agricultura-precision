import copy,sys
from docx import Document
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
d=Document(sys.argv[1]); body=d.element.body
def txt(e): return ''.join(t.text or '' for t in e.iter(W+'t'))
CAP=' Por el límite de 2 MB del envío y para que la evidencia sea breve, por ahora solo se incluye lo más importante de cada reporte; los documentos completos están disponibles si se solicitan.'
notas={p:None for p in []}
tmpl=None
for p in body.iter(W+'p'):
    if txt(p).startswith('Nota'): tmpl=p;break
def mk(label,text):
    np_=copy.deepcopy(tmpl)
    for r in np_.findall(W+'r'): np_.remove(r)
    P=Paragraph(np_,None)
    for s,b in ((label,True),(text,False)):
        if not s: continue
        r=P.add_run(s); r.italic=True; r.bold=b; r.font.size=Pt(8.5); r.font.color.rgb=RGBColor(0x59,0x59,0x59)
    return np_
def settext(p,label,text):
    rs=p.findall(W+'r')
    for r in rs[1:]: p.remove(r)
    P=Paragraph(p,None); P.runs[0].text=label; P.runs[0].bold=True
    r=P.add_run(text); r.italic=True; r.font.size=Pt(8.5); r.font.color.rgb=RGBColor(0x59,0x59,0x59)
def para_starting(s):
    for p in body.iter(W+'p'):
        if txt(p).startswith(s): return p
    raise SystemExit('no '+s)
def after_frame(key):
    kids=list(body)
    for i,e in enumerate(kids):
        if e.tag==W+'tbl' and key in txt(e):
            j=i+1
            while kids[j].tag!=W+'p' or 'CDA-IPN' not in txt(kids[j]): j+=1
            return kids[j]
    raise SystemExit('noframe '+key)
NC='Contenido no incluido '
# --- notas
settext(para_starting('Nota sobre este extracto'),'Nota sobre este extracto: ','del informe original (11 págs.) se incluyen las págs. 1, 4, 5, 7 y 9, que muestran el equipo, el software instalado y los resultados de las pruebas. Al inicio de cada hoja se resume lo que no se incluyó, para que la lectura sea continua.'+CAP)
settext(para_starting('Nota: extracto de la pág. 3 de 11'),'Nota: ','extracto de la pág. 3 de 11 del protocolo. '+'Antes de esta hoja (págs. 1 y 2): 1. Objetivo y alcance, y 2. Marco normativo y permisos (NOM-107-SCT3-2019 y AFAC, consentimiento libre, previo e informado del productor y de la autoridad comunitaria, y privacidad). Después (págs. 4 a 11): 3.3 y 3.4, plantillas de evaluación y justificación de cada parcela; 4. Parámetros de vuelo (fórmulas, valores calculados, configuración y ruta); 5. Verdad de campo simultánea al vuelo (muestreo, escala de severidad, marcadores y hoja de campo); 6. Procedimiento operativo; 7. Calendario, criterios de aceptación del vuelo piloto y riesgos, y 8. Referencias.'+CAP)
settext(para_starting('Nota: extracto de la pág. 2 de 3'),'Nota: ','extracto de la pág. 2 de 3 del anexo. Antes de esta hoja: 1. Qué cambia (se compraron las cámaras MAPIR Survey3N, RGB, y Survey3W, rojo, verde e infrarrojo cercano, y el anexo recalcula la matriz de vuelos V01–V07 con los datos del fabricante). Después: 5. Lo que falta para cerrar el recálculo (confirmar el GSD real con un marcador de 30 cm, el dron que carga las cámaras y la decisión JPG o RAW+JPG). La propuesta que resultó fue F1 con la Survey3N a 18 m y F2 con la Survey3W a 30 m.'+CAP)
settext(para_starting('Nota: extracto de la pág. 2 de 10'),'Nota: ','extracto de la pág. 2 de 10 del manual. Antes de esta hoja: 1. Objetivo, alcance y estado. Después (págs. 3 a 10, secciones 4 a 12): metadatos, respaldo 3-2-1, verificación SHA-256, versionado, trazabilidad, roles y acceso, privacidad, curación (A8) y referencias. La aplicación de estas reglas al vuelo piloto está en las págs. 11 a 13 de esta evidencia.'+CAP)
settext(para_starting('Nota: extracto de las págs. 2 y 4 de 8'),'Nota: ','extracto de las págs. 2 y 4 de 8 de la guía. Antes de esta hoja: 1. Propósito, alcance y roles. Después de la pág. 4: 4. Reglas de etiquetado; 5. Flujo de trabajo y control de calidad (A7), con lote piloto de 100 imágenes con doble etiquetado, revisión experta de 5 % por un agrónomo y métricas de consistencia; y 6. Anexos.'+CAP)
settext(para_starting('Nota: extracto de las págs. 1 y 6 a 9'),'Nota: ','extracto de las págs. 1 y 6 a 9 de 12 del reporte. Al inicio de la pág. 6 y al final se resume lo que no se incluyó.'+CAP)
# --- puentes A1
after_frame('pág. 4 de 11').addnext(mk(NC+'(págs. 2 y 3 del original): ','2. Relación con el proyecto, que ubica la actividad en la metodología del proyecto (entrenamiento de modelos, fase 3, e implementación a bordo del UAV con ROS 2, fase 4) y marca los pasos ya probados en simulación: el plan de vuelo en serpentín a 10 m con 60 % de traslape y la comunicación de ROS 2 con PX4 por MAVROS. Sigue la sección 3. Equipo de cómputo utilizado (Ubuntu 24.04.5 LTS), cuyos datos principales están en esta tabla.'))
after_frame('pág. 7 de 11').addnext(mk(NC+'(pág. 6 del original): ','los pasos finales de la instalación (MAVROS y GeographicLib, PX4 SITL v1.15.4, espacio de trabajo con colcon, mundo de la parcela y modelo del dron); 6. Problemas encontrados y cómo se resolvieron, con ocho problemas resueltos, entre ellos la red inicial del contenedor, la incompatibilidad de pytest 9.2 con Jazzy, el atasco de Gazebo con 2293 plantas y la altura de 12.64 m de la primera corrida, corregida a 10 m; y 7.1 Pruebas del código: el paquete mision_levantamiento compiló sin errores y aprobó sus 10 pruebas unitarias.'))
after_frame('pág. 9 de 11').addnext(mk(NC+'(pág. 8 del original): ','las figuras 4 y 5 de la corrida 7, con la ruta planeada frente a la trayectoria simulada del Tarot F450, y la altura y el error horizontal al setpoint durante el vuelo.'))
para_starting('Figura 6.').addnext(mk(NC+'(págs. 10 y 11 del original): ','la figura 7 (planta alta 2 en Gazebo con PID, sin y con filtro), 8. Pendientes para completar la actividad, 9. Conclusión y 10. Evidencias (resultados de las corridas, figuras y paquete de scripts). Todas las pruebas de este informe son en simulación (PX4 SITL).'))
# --- A6
after_frame('pág. 4 de 8').addnext(mk(NC+'(pág. 3 del original): ','2.3 Qué no se etiqueta y el inicio de 3. Ejemplos visuales estandarizados, con la tabla 4, que asigna los síntomas a los niveles leve, moderado y severo.'))
# --- A9
after_frame('pág. 6 de 12').addnext(mk(NC+'(págs. 2 a 5 del original): ','el resto de 2. Métricas y fórmulas (TP, FP y FN con IoU ≥ 0.5; precisión, recall y F1; AP de 101 puntos, mAP y matriz de confusión con fondo; métricas de teselas; κ ponderado para la severidad, y MAE y R² de incidencia por parcela); 3. Interpretación de la meta «al menos 90 % de precisión», con una definición operativa propuesta al asesor; 4. Protocolo de evaluación (particiones sin fuga, conjunto de prueba fijo y tres semillas), y 5.1 Datos públicos y brecha de dominio: KaraAgro tiene 16 552 imágenes tomadas a mano; de 3 de sus archivos se sortearon 900, que forman el subconjunto ka-v0.1 de la tabla 2b.'))
para_starting('Tres semillas dan').addnext(mk(NC+'(págs. 10 a 12 del original): ','el resto de 7. Limitaciones (cómputo limitado en CPU, muestra pequeña de KaraAgro, teselas centradas en el síntoma y daño de bordes difusos), 8. Reproducibilidad (guiones y comandos de cada corrida) y 9. Referencias.'))
d.save(sys.argv[2])
print('ok')
