#!/usr/bin/env python3
"""Limpieza y curación del dataset con documentación de criterios (actividad A8).

Pasos:

1. Filtro de calidad: nitidez (varianza del Laplaciano) y exposición. Usa ``--calidad``
   (salida de calidad_captura.py) o calcula las métricas si no se da; los umbrales
   de esta ejecución se aplican sobre esas métricas.
2. Etiquetas (si se da ``--etiquetas``): se excluyen imágenes sin archivo de etiqueta
   (salvo ``--sin-etiqueta-es-fondo``) y con etiquetas inválidas; se aplica ``--fusionar``.
3. Casi-duplicados: pHash de 64 bits; entre imágenes a distancia de Hamming <= ``--hamming``
   se conserva la más nítida (agrupamiento voraz por nitidez descendente).
4. División train/val/test POR GRUPOS (vuelo o parcela) para que ningún grupo aparezca
   en dos particiones. Grupos: ``--grupo-regex`` sobre el nombre del archivo, o
   ``--manifiesto`` (organizar_imagenes.py), o la convención de nombres del proyecto
   ``<PARCELA>_<AAAAMMDD>_<VUELO>_<nnnn>``. Con menos de 3 grupos se divide por imagen
   con una advertencia visible (riesgo de fuga de información).

Salida en ``<salida>/<version>/``: ``images/{train,val,test}``, ``labels/{train,val,test}``,
``data.yaml`` (formato YOLO, nombres después de la fusión), ``clases.txt`` (los mismos nombres,
para evaluar_detector.py), ``curacion.csv`` (decisión y motivo por imagen) y
``criterios_curacion.md`` (documentación de criterios aplicados).

Ejemplo:
    python3 curar_dataset.py --imagenes datos/crudos/2026 --etiquetas datos/etiquetas/yolo \\
        --calidad reportes/calidad/calidad.csv --clases clases.txt --salida datos/curados \\
        --split 70 15 15 --semilla 42 --hamming 6 --fusionar "0,1,2:0 3:1" --version v1.0
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from plagas_uav import EXTENSIONES_IMAGEN, __version__
from plagas_uav.cli import activar_espanol
from plagas_uav.archivos import a_flotante, aviso, aviso_fuerte, escribir_csv, leer_csv, listar_imagenes
from plagas_uav.calidad import UmbralesCalidad, banderas_calidad, medir_calidad, nombres_banderas
from plagas_uav.hashes import distancias_hamming, phash_entero
from plagas_uav.particion import PARTICIONES, dividir_por_grupos, dividir_por_imagen
from plagas_uav.reportes import ahora_iso, tabla_markdown
from plagas_uav.yolo import (
    Caja,
    ErrorFormatoYOLO,
    Fusion,
    escribir_archivo_yolo,
    leer_archivo_yolo,
    leer_clases,
    parsear_fusion,
    problemas_caja,
)

PATRON_CONVENCION = re.compile(r"^(?P<parcela>[A-Za-z0-9-]+)_(?P<fecha>\d{8})_(?P<vuelo>[A-Za-z0-9-]+)_\d{3,}")
ORDEN_MOTIVOS = (
    "ilegible",
    "borrosa",
    "subexpuesta",
    "sobreexpuesta",
    "sin_etiqueta",
    "etiqueta_invalida",
    "casi_duplicado",
)
DESCRIPCION_MOTIVOS = {
    "ilegible": "No se pudo leer la imagen",
    "borrosa": "Nitidez menor al umbral",
    "subexpuesta": "Subexpuesta (brillo bajo o demasiados píxeles oscuros)",
    "sobreexpuesta": "Sobreexpuesta (brillo alto o demasiados píxeles saturados)",
    "sin_etiqueta": "Sin archivo de etiqueta",
    "etiqueta_invalida": "Etiqueta inválida (formato, clase o coordenadas)",
    "casi_duplicado": "Casi-duplicado de una imagen más nítida",
}
CAMPOS_CURACION = [
    "archivo",
    "ruta_origen",
    "grupo",
    "fuente_grupo",
    "ancho_px",
    "alto_px",
    "nitidez_lapvar",
    "brillo_medio",
    "pct_oscuro",
    "pct_saturado",
    "fuente_calidad",
    "phash",
    "decision",
    "motivo",
    "detalle",
    "duplicado_de",
    "distancia_hamming",
    "particion",
    "n_cajas",
]


FUENTES_GRUPO = {
    "regex": "--grupo-regex",
    "manifiesto": "manifiesto.csv",
    "convencion": "convención de nombres <PARCELA>_<AAAAMMDD>_<VUELO>_<nnnn>",
    "sin_grupo": "sin grupo reconocible (cada imagen es su propio grupo)",
}


class ErrorCuracion(RuntimeError):
    """Error que impide generar la versión del dataset."""


@dataclass
class Registro:
    """Estado de una imagen a lo largo de la curación."""

    ruta: Path
    rel: str
    grupo: str = ""
    fuente_grupo: str = ""
    metricas: Dict[str, Any] = field(default_factory=dict)
    fuente_calidad: str = ""
    phash: Optional[int] = None
    motivos: List[str] = field(default_factory=list)
    detalle: str = ""
    duplicado_de: str = ""
    distancia: Optional[int] = None
    particion: str = ""
    cajas: List[Caja] = field(default_factory=list)
    tiene_etiqueta: bool = False

    @property
    def nombre(self) -> str:
        """Nombre del archivo (único en el dataset)."""
        return self.ruta.name

    @property
    def incluida(self) -> bool:
        """Verdadero si ningún criterio la excluyó."""
        return not self.motivos


# --------------------------------------------------------------------------- calidad


def _indice_calidad(ruta_csv: Optional[str]) -> Tuple[Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]:
    """Índices de calidad.csv por ruta relativa y por nombre de archivo."""
    if not ruta_csv:
        return {}, {}
    filas = leer_csv(ruta_csv)
    por_rel = {f["archivo"]: f for f in filas if f.get("archivo")}
    por_nombre: Dict[str, Dict[str, str]] = {}
    repetidos = set()
    for f in filas:
        nombre = Path(f.get("archivo", "")).name
        if nombre in por_nombre:
            repetidos.add(nombre)
        por_nombre[nombre] = f
    for nombre in repetidos:
        del por_nombre[nombre]
    return por_rel, por_nombre


def aplicar_calidad(
    registros: Sequence[Registro], args: argparse.Namespace, umbrales: UmbralesCalidad
) -> None:
    """Obtiene métricas (del CSV o calculadas) y marca borrosas, subexpuestas y sobreexpuestas."""
    por_rel, por_nombre = _indice_calidad(args.calidad)
    calculadas = 0
    for r in registros:
        fila = por_rel.get(r.rel) or por_nombre.get(r.nombre)
        metricas = None
        if fila and not (fila.get("error") or "").strip():
            valores = {k: a_flotante(fila.get(k)) for k in ("nitidez_lapvar", "brillo_medio", "pct_oscuro", "pct_saturado")}
            if all(v is not None for v in valores.values()):
                metricas = dict(valores)
                for k in ("ancho_px", "alto_px", "lado_analisis_px"):
                    v = a_flotante(fila.get(k))
                    metricas[k] = int(v) if v is not None else None
                r.fuente_calidad = "calidad.csv"
        if metricas is None:
            try:
                metricas = medir_calidad(r.ruta, args.lado_max, umbrales)
            except Exception as e:  # noqa: BLE001
                r.motivos.append("ilegible")
                r.detalle = f"{type(e).__name__}: {e}"
                continue
            r.fuente_calidad = "calculada"
            calculadas += 1
        r.metricas = metricas
        r.motivos.extend(nombres_banderas(banderas_calidad(metricas, umbrales)))
    if args.calidad and calculadas:
        aviso(f"{calculadas} imagen(es) no estaban en {args.calidad}: sus métricas se calcularon ahora")


# --------------------------------------------------------------------------- etiquetas


def aplicar_etiquetas(
    registros: Sequence[Registro], dir_etiquetas: Path, n_clases: int,
    fusion: Optional[Fusion], sin_etiqueta_es_fondo: bool,
) -> None:
    """Lee, valida y (si aplica) fusiona las etiquetas YOLO de cada imagen."""
    for r in registros:
        candidatos = [dir_etiquetas / Path(r.rel).with_suffix(".txt"), dir_etiquetas / f"{r.ruta.stem}.txt"]
        ruta = next((c for c in candidatos if c.exists()), None)
        if ruta is None:
            if sin_etiqueta_es_fondo:
                r.cajas, r.tiene_etiqueta = [], False
            else:
                r.motivos.append("sin_etiqueta")
            continue
        r.tiene_etiqueta = True
        try:
            cajas = leer_archivo_yolo(ruta, con_confianza=False)
        except ErrorFormatoYOLO as e:
            r.motivos.append("etiqueta_invalida")
            r.detalle = str(e)
            continue
        problemas = [p for c in cajas for p in problemas_caja(c, n_clases)]
        if problemas:
            r.motivos.append("etiqueta_invalida")
            r.detalle = f"{ruta.name}: {problemas[0]}" + (f" (+{len(problemas) - 1})" if len(problemas) > 1 else "")
            continue
        r.cajas = fusion.aplicar(cajas) if fusion else list(cajas)


# --------------------------------------------------------------------------- casi-duplicados


def quitar_casi_duplicados(registros: Sequence[Registro], umbral_hamming: int) -> int:
    """Marca casi-duplicados entre las imágenes aún incluidas y conserva la más nítida.

    Algoritmo voraz: se recorren las imágenes por nitidez descendente (desempate por
    nombre); una imagen se descarta si su pHash está a <= ``umbral_hamming`` bits de
    alguna imagen ya conservada. Así la conservada es la más nítida de su grupo y no
    hay encadenamiento (A~B y B~C no implica descartar C por A).

    Returns:
        Número de imágenes marcadas como casi-duplicado.
    """
    candidatos = [r for r in registros if r.incluida]
    for r in candidatos:
        try:
            r.phash = phash_entero(r.ruta)
        except Exception as e:  # noqa: BLE001
            r.motivos.append("ilegible")
            r.detalle = f"pHash: {type(e).__name__}: {e}"
    candidatos = [r for r in candidatos if r.incluida]
    candidatos.sort(key=lambda r: (-(r.metricas.get("nitidez_lapvar") or 0.0), r.nombre))
    conservados: List[Registro] = []
    hashes: List[int] = []
    marcados = 0
    for r in candidatos:
        d = distancias_hamming(r.phash or 0, hashes)
        if d.size and int(d.min()) <= umbral_hamming:
            j = int(d.argmin())
            r.motivos.append("casi_duplicado")
            r.duplicado_de = conservados[j].nombre
            r.distancia = int(d[j])
            marcados += 1
        else:
            conservados.append(r)
            hashes.append(r.phash or 0)
    return marcados


# --------------------------------------------------------------------------- grupos y partición


def _grupo_convencion(stem: str, grupo_por: str) -> Optional[str]:
    m = PATRON_CONVENCION.match(stem)
    if not m:
        return None
    return m.group("parcela") if grupo_por == "parcela" else f"{m.group('parcela')}_{m.group('fecha')}_{m.group('vuelo')}"


def _indice_manifiestos(rutas: Optional[Sequence[str]], grupo_por: str) -> Dict[str, str]:
    """archivo_nuevo -> grupo, a partir de uno o varios manifiesto.csv."""
    indice: Dict[str, str] = {}
    for ruta in rutas or []:
        for f in leer_csv(ruta):
            nombre = f.get("archivo_nuevo")
            if not nombre:
                continue
            if grupo_por == "parcela" and f.get("parcela"):
                indice[nombre] = f["parcela"]
                continue
            grupo = _grupo_convencion(Path(nombre).stem, grupo_por)
            if grupo is None:
                fecha = (f.get("fecha_hora") or "")[:10].replace("-", "")
                grupo = f"{f.get('parcela', '')}_{fecha}_{f.get('vuelo', '')}"
            indice[nombre] = grupo
    return indice


def asignar_grupos(registros: Sequence[Registro], args: argparse.Namespace) -> Dict[str, int]:
    """Asigna el grupo de cada imagen y devuelve cuántas imágenes obtuvo cada fuente de grupo."""
    regex = re.compile(args.grupo_regex) if args.grupo_regex else None
    manifiesto = _indice_manifiestos(args.manifiesto, args.grupo_por)
    fuentes: Dict[str, int] = {}
    for r in registros:
        stem = r.ruta.stem
        grupo, fuente = None, ""
        if regex is not None:
            m = regex.search(stem)
            if m:
                grupo = m.group(1) if m.groups() else m.group(0)
                fuente = "regex"
        elif r.nombre in manifiesto:
            grupo, fuente = manifiesto[r.nombre], "manifiesto"
        if grupo is None and regex is None:
            grupo = _grupo_convencion(stem, args.grupo_por)
            fuente = "convencion" if grupo else ""
        if grupo is None:
            grupo, fuente = f"imagen:{stem}", "sin_grupo"
        r.grupo, r.fuente_grupo = grupo, fuente
        fuentes[fuente] = fuentes.get(fuente, 0) + 1
    return fuentes


# --------------------------------------------------------------------------- escritura


def _yaml(texto: str) -> str:
    """Cadena YAML entre comillas dobles (JSON es YAML válido)."""
    return json.dumps(texto, ensure_ascii=False)


def escribir_data_yaml(ruta: Path, raiz: Path, presentes: Sequence[str], nombres: Sequence[str]) -> None:
    """Escribe ``data.yaml`` compatible con Ultralytics YOLO."""
    lineas = [
        f"# Generado por curar_dataset.py {__version__} el {ahora_iso()}",
        "# Si mueve la carpeta, actualice 'path'.",
        f"path: {_yaml(str(raiz.resolve()))}",
    ]
    lineas += [f"{p}: images/{p}" for p in PARTICIONES if p in presentes]
    lineas += [f"nc: {len(nombres)}", "names:"]
    lineas += [f"  {i}: {_yaml(n)}" for i, n in enumerate(nombres)]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def colocar_imagen(origen: Path, destino: Path, enlace: bool) -> bool:
    """Copia la imagen o crea un enlace simbólico. Devuelve ``False`` si el enlace falló y se copió."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    if enlace:
        try:
            destino.symlink_to(origen.resolve())
            return True
        except OSError:
            shutil.copy2(origen, destino)
            return False
    shutil.copy2(origen, destino)
    return True


def fila_curacion(r: Registro) -> Dict[str, Any]:
    """Fila de ``curacion.csv``."""
    m = r.metricas
    return {
        "archivo": r.nombre,
        "ruta_origen": r.rel,
        "grupo": r.grupo,
        "fuente_grupo": r.fuente_grupo,
        "ancho_px": m.get("ancho_px"),
        "alto_px": m.get("alto_px"),
        "nitidez_lapvar": None if m.get("nitidez_lapvar") is None else round(m["nitidez_lapvar"], 2),
        "brillo_medio": None if m.get("brillo_medio") is None else round(m["brillo_medio"], 2),
        "pct_oscuro": None if m.get("pct_oscuro") is None else round(m["pct_oscuro"], 3),
        "pct_saturado": None if m.get("pct_saturado") is None else round(m["pct_saturado"], 3),
        "fuente_calidad": r.fuente_calidad,
        "phash": None if r.phash is None else f"{r.phash:016x}",
        "decision": "incluida" if r.incluida else "excluida",
        "motivo": "ok" if r.incluida else ";".join(r.motivos),
        "detalle": r.detalle,
        "duplicado_de": r.duplicado_de,
        "distancia_hamming": r.distancia,
        "particion": r.particion,
        "n_cajas": len(r.cajas) if r.incluida else None,
    }


def documento_criterios(
    registros: Sequence[Registro],
    args: argparse.Namespace,
    umbrales: UmbralesCalidad,
    nombres_clases: Sequence[str],
    nombres_originales: Sequence[str],
    fusion: Optional[Fusion],
    modo_particion: str,
    fuentes_grupo: Dict[str, int],
    advertencias: Sequence[str],
    dir_version: Path,
    argv: Sequence[str],
) -> str:
    """Contenido de ``criterios_curacion.md`` (entregable A8: documentación de criterios aplicados)."""
    incluidas = [r for r in registros if r.incluida]
    n_total = len(registros)
    L: List[str] = [
        f"# Criterios de curación del dataset {args.version}",
        "",
        f"- Fecha de generación: {ahora_iso()}",
        f"- Herramienta: curar_dataset.py, versión {__version__} (paquete plagas-uav-tools)",
        f"- Versión del dataset: {args.version}",
        f"- Semilla aleatoria: {args.semilla}",
        f"- Comando: `curar_dataset.py {shlex.join(list(argv))}`",
        "",
        "Este documento es la documentación de criterios aplicados de la actividad A8 (limpieza y curación de datos). "
        "Todas las cifras se calcularon en esta ejecución.",
        "",
        "## 1. Entradas",
        "",
        tabla_markdown(
            ["Entrada", "Valor"],
            [
                ["Imágenes", str(Path(args.imagenes).resolve())],
                ["Etiquetas YOLO", str(Path(args.etiquetas).resolve()) if args.etiquetas else "sin etiquetas (solo imágenes)"],
                ["Métricas de calidad", args.calidad or "calculadas en esta ejecución"],
                ["Manifiestos", ", ".join(args.manifiesto) if args.manifiesto else "ninguno"],
                ["Archivo de clases", f"{args.clases} ({', '.join(f'{i}: {n}' for i, n in enumerate(nombres_originales))})"],
                ["Fusión de clases", "; ".join(fusion.describir(nombres_originales)) if fusion else "sin fusión"],
            ],
        ),
        "",
        "## 2. Criterios aplicados",
        "",
        tabla_markdown(
            ["Criterio", "Valor"],
            [
                ["Nitidez mínima (varianza del Laplaciano)", f"{umbrales.nitidez_min:g} ({_texto_escala(registros, args.lado_max)})"],
                ["Brillo medio permitido (0-255)", f"{umbrales.brillo_min:g} a {umbrales.brillo_max:g}"],
                [f"% máximo de píxeles oscuros (<= {umbrales.nivel_oscuro})", f"{umbrales.pct_oscuro_max:g} %"],
                [f"% máximo de píxeles saturados (>= {umbrales.nivel_saturado})", f"{umbrales.pct_saturado_max:g} %"],
                ["Casi-duplicados", f"pHash de 64 bits (imagehash.phash), distancia de Hamming <= {args.hamming}"],
                ["Regla de conservación", "se conserva la imagen más nítida; agrupamiento voraz por nitidez descendente (sin encadenamiento)"],
                [
                    "Imágenes sin archivo de etiqueta",
                    ("no aplica (sin etiquetas)" if not args.etiquetas else ("se incluyen como fondo (sin objetos)" if args.sin_etiqueta_es_fondo else "se excluyen")),
                ],
                ["Etiquetas inválidas", "se excluyen (formato, clase fuera de rango o caja fuera de la imagen)"],
                ["Método de partición", modo_particion],
                ["Porcentajes objetivo train/val/test", " / ".join(f"{p:g}" for p in args.split)],
            ],
        ),
        "",
        "Nota: el valor de nitidez depende de la escala de análisis y de la cámara; el umbral debe calibrarse con calidad_captura.py.",
        "",
        "## 3. Resultado del filtrado",
        "",
    ]
    filas_motivo = []
    for motivo in ORDEN_MOTIVOS:
        n = sum(1 for r in registros if motivo in r.motivos)
        filas_motivo.append([DESCRIPCION_MOTIVOS[motivo], motivo, n])
    L += [
        tabla_markdown(["Motivo de exclusión", "Código", "Imágenes"], filas_motivo),
        "",
        "Una imagen puede tener más de un motivo (p. ej. borrosa y subexpuesta); por eso la suma puede exceder el total de excluidas.",
        "",
        tabla_markdown(
            ["Concepto", "Imágenes"],
            [["Encontradas", n_total], ["Excluidas", n_total - len(incluidas)], ["Incluidas en el dataset", len(incluidas)]],
        ),
        "",
        "## 4. Partición",
        "",
    ]
    total_incl = max(len(incluidas), 1)
    filas_p = []
    for i, p in enumerate(PARTICIONES):
        rs = [r for r in incluidas if r.particion == p]
        con_etq = bool(args.etiquetas)
        filas_p.append(
            [p, len(rs), f"{100.0 * len(rs) / total_incl:.1f} %", f"{args.split[i]:g} %", len({r.grupo for r in rs}),
             sum(1 for r in rs if not r.cajas) if con_etq else None, sum(len(r.cajas) for r in rs) if con_etq else None]
        )
    L += [
        tabla_markdown(["Partición", "Imágenes", "% real", "% objetivo", "Grupos", "Imágenes sin cajas", "Cajas"], filas_p),
        "",
        "Origen de los grupos: " + "; ".join(f"{FUENTES_GRUPO.get(k, k)}: {v} imágenes" for k, v in sorted(fuentes_grupo.items())) + ".",
        "",
    ]
    grupos_por_particion: Dict[str, List[str]] = {p: sorted({r.grupo for r in incluidas if r.particion == p}) for p in PARTICIONES}
    for p in PARTICIONES:
        gs = grupos_por_particion[p]
        muestra = ", ".join(gs[:30]) + (f" ... (+{len(gs) - 30})" if len(gs) > 30 else "")
        L.append(f"- Grupos en {p}: {muestra or 'ninguno'}")
    compartidos = verificar_fuga(incluidas)
    L += ["", "Verificación de fuga entre particiones: " + (
        "ningún grupo aparece en más de una partición." if not compartidos
        else f"{len(compartidos)} grupo(s) aparecen en más de una partición (división por imagen): {', '.join(sorted(compartidos)[:10])}."
    ), ""]
    L += ["## 5. Cajas por clase y partición (después de la fusión)", ""]
    if args.etiquetas:
        filas_c = []
        for c, nombre in enumerate(nombres_clases):
            por_p = [sum(1 for r in incluidas if r.particion == p for b in r.cajas if b.clase == c) for p in PARTICIONES]
            filas_c.append([f"{c}: {nombre}"] + por_p + [sum(por_p)])
        L += [tabla_markdown(["Clase", "train", "val", "test", "Total"], filas_c), ""]
    else:
        L += ["Sin etiquetas: no hay cajas que contar.", ""]
    L += ["## 6. Advertencias", ""]
    L += [f"- {a}" for a in advertencias] or ["- Ninguna."]
    L += [
        "",
        "## 7. Archivos generados",
        "",
        f"- `{dir_version.name}/images/{{train,val,test}}/` ({'enlaces simbólicos' if args.enlaces else 'copias'} de las imágenes incluidas)",
        f"- `{dir_version.name}/labels/{{train,val,test}}/` (etiquetas YOLO de 5 columnas; archivo vacío = imagen sin objetos)"
        if args.etiquetas else "- Sin carpeta labels/ (no se dieron etiquetas).",
        f"- `{dir_version.name}/data.yaml`, `{dir_version.name}/clases.txt` (nombres después de la fusión, para evaluar_detector.py), "
        f"`{dir_version.name}/curacion.csv` (decisión y motivo por imagen) y este documento.",
        "",
    ]
    return "\n".join(L)


def _texto_escala(registros: Sequence[Registro], lado_max: int) -> str:
    """Describe la escala con que se midió la nitidez (calculada aquí o leída de calidad.csv)."""
    partes = []
    if any(r.fuente_calidad == "calculada" for r in registros):
        partes.append("calculada aquí " + (f"con lado mayor de {lado_max} px" if lado_max > 0 else "sin redimensionar"))
    lados = sorted({r.metricas.get("lado_analisis_px") for r in registros
                    if r.fuente_calidad == "calidad.csv" and r.metricas.get("lado_analisis_px")})
    if any(r.fuente_calidad == "calidad.csv" for r in registros):
        partes.append("leída de calidad.csv" + (f" (lado de análisis: {', '.join(str(x) for x in lados)} px)" if lados else ""))
    return "; ".join(partes) or "sin mediciones"


def verificar_fuga(incluidas: Sequence[Registro]) -> List[str]:
    """Grupos que aparecen en más de una partición (debe ser lista vacía con división por grupos)."""
    particiones: Dict[str, set] = {}
    for r in incluidas:
        particiones.setdefault(r.grupo, set()).add(r.particion)
    return [g for g, ps in particiones.items() if len(ps) > 1]


# --------------------------------------------------------------------------- principal


def curar(args: argparse.Namespace, argv: Sequence[str]) -> int:
    """Ejecuta la curación completa. Devuelve el código de salida."""
    if abs(sum(args.split) - 100.0) > 0.01 or any(p < 0 for p in args.split):
        raise ErrorCuracion(f"--split debe sumar 100 y no tener negativos; se recibió {args.split}")
    if args.split[0] <= 0 or args.split[1] <= 0:
        raise ErrorCuracion("--split necesita porcentaje mayor que 0 para train y val")
    raiz = Path(args.imagenes)
    if not raiz.is_dir():
        raise ErrorCuracion(f"No existe la carpeta de imágenes: {raiz}")
    nombres_originales = leer_clases(args.clases)
    fusion = parsear_fusion(args.fusionar, nombres_originales) if args.fusionar else None
    nombres_clases = list(fusion.nombres) if fusion else list(nombres_originales)
    umbrales = UmbralesCalidad(
        nitidez_min=args.umbral_nitidez, brillo_min=args.brillo_min, brillo_max=args.brillo_max,
        pct_oscuro_max=args.pct_oscuro_max, pct_saturado_max=args.pct_saturado_max,
        nivel_oscuro=args.nivel_oscuro, nivel_saturado=args.nivel_saturado,
    )
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", args.version) or ".." in args.version:
        raise ErrorCuracion(f"--version debe ser un nombre de carpeta simple (p. ej. v1.0): {args.version!r}")
    dir_salida = Path(args.salida)
    dir_version = dir_salida / args.version
    raiz_abs = raiz.absolute()
    if raiz_abs == dir_version.absolute() or dir_version.absolute() in raiz_abs.parents:
        raise ErrorCuracion(f"La carpeta de salida {dir_version} contiene las imágenes de entrada: elija otra --salida")
    if dir_version.exists() and any(dir_version.iterdir()):
        if not args.forzar:
            raise ErrorCuracion(f"{dir_version} ya existe y no está vacía: use otra --version o --forzar para reemplazarla")
        shutil.rmtree(dir_version)

    # Se excluye la carpeta de salida si está dentro de --imagenes (sin resolver enlaces simbólicos).
    salida_abs = dir_salida.absolute()
    rutas = [p for p in listar_imagenes(raiz, EXTENSIONES_IMAGEN) if salida_abs not in p.absolute().parents]
    if not rutas:
        raise ErrorCuracion(f"No hay imágenes ({', '.join(EXTENSIONES_IMAGEN)}) en {raiz}")
    vistos: Dict[str, str] = {}
    for p in rutas:
        rel = p.relative_to(raiz).as_posix()
        if p.name in vistos:
            raise ErrorCuracion(f"Nombre de archivo repetido en subcarpetas distintas: {vistos[p.name]} y {rel} (renombre con organizar_imagenes.py)")
        vistos[p.name] = rel
    registros = [Registro(ruta=p, rel=p.relative_to(raiz).as_posix()) for p in rutas]
    advertencias: List[str] = []

    print(f"Calidad de {len(registros)} imágenes...", file=sys.stderr)
    aplicar_calidad(registros, args, umbrales)
    if args.etiquetas:
        dir_etq = Path(args.etiquetas)
        if not dir_etq.is_dir():
            raise ErrorCuracion(f"No existe la carpeta de etiquetas: {dir_etq}")
        aplicar_etiquetas(registros, dir_etq, len(nombres_originales), fusion, args.sin_etiqueta_es_fondo)
    print("Casi-duplicados (pHash)...", file=sys.stderr)
    quitar_casi_duplicados(registros, args.hamming)

    fuentes = asignar_grupos(registros, args)
    incluidas = [r for r in registros if r.incluida]
    if not incluidas:
        dir_version.mkdir(parents=True, exist_ok=True)
        escribir_csv(dir_version / "curacion.csv", [fila_curacion(r) for r in sorted(registros, key=lambda r: r.nombre)], CAMPOS_CURACION)
        raise ErrorCuracion(f"Ninguna imagen pasó los filtros: revise los umbrales y los motivos en {dir_version / 'curacion.csv'}")
    sin_grupo = sum(1 for r in incluidas if r.fuente_grupo == "sin_grupo")
    if sin_grupo:
        advertencias.append(f"{sin_grupo} imagen(es) sin grupo reconocible: cada una se trató como su propio grupo.")
        aviso(advertencias[-1])
    tamanos: Dict[str, int] = {}
    for r in incluidas:
        tamanos[r.grupo] = tamanos.get(r.grupo, 0) + 1
    n_grupos_reales = len({r.grupo for r in incluidas if r.fuente_grupo != "sin_grupo"})
    if len(tamanos) >= 3 and n_grupos_reales >= 3:
        asignacion = dividir_por_grupos(tamanos, args.split, args.semilla)
        for r in incluidas:
            r.particion = asignacion[r.grupo]
        modo = f"por grupos ({len(tamanos)} grupos; ningún grupo se reparte entre particiones)"
    else:
        mensaje = (
            f"solo hay {n_grupos_reales} grupo(s) (vuelo/parcela) reconocibles entre las imágenes incluidas: "
            "se dividió POR IMAGEN. Imágenes del mismo vuelo pueden quedar en train y en test (fuga de "
            "información): las métricas de validación y prueba pueden ser optimistas."
        )
        aviso_fuerte(mensaje)
        advertencias.append("DIVISIÓN POR IMAGEN: " + mensaje)
        asignacion = dividir_por_imagen([r.nombre for r in incluidas], args.split, args.semilla)
        for r in incluidas:
            r.particion = asignacion[r.nombre]
        modo = "por imagen (respaldo: menos de 3 grupos reconocibles)"
    if args.etiquetas and args.sin_etiqueta_es_fondo:
        n_fondo = sum(1 for r in incluidas if not r.tiene_etiqueta)
        if n_fondo:
            advertencias.append(f"{n_fondo} imagen(es) sin archivo de etiqueta se incluyeron como fondo (--sin-etiqueta-es-fondo).")

    # escritura
    dir_version.mkdir(parents=True, exist_ok=True)
    fallos_enlace = 0
    presentes = sorted({r.particion for r in incluidas}, key=PARTICIONES.index)
    for p in presentes:
        (dir_version / "images" / p).mkdir(parents=True, exist_ok=True)
        if args.etiquetas:
            (dir_version / "labels" / p).mkdir(parents=True, exist_ok=True)
    for r in incluidas:
        if not colocar_imagen(r.ruta, dir_version / "images" / r.particion / r.nombre, args.enlaces):
            fallos_enlace += 1
        if args.etiquetas:
            escribir_archivo_yolo(dir_version / "labels" / r.particion / f"{r.ruta.stem}.txt", r.cajas)
    if fallos_enlace:
        advertencias.append(f"No se pudieron crear {fallos_enlace} enlaces simbólicos; se copiaron las imágenes.")
    escribir_data_yaml(dir_version / "data.yaml", dir_version, presentes, nombres_clases)
    (dir_version / "clases.txt").write_text("\n".join(nombres_clases) + "\n", encoding="utf-8")
    escribir_csv(dir_version / "curacion.csv", [fila_curacion(r) for r in sorted(registros, key=lambda r: r.nombre)], CAMPOS_CURACION)
    doc = documento_criterios(
        registros, args, umbrales, nombres_clases, nombres_originales, fusion, modo, fuentes, advertencias, dir_version, argv
    )
    (dir_version / "criterios_curacion.md").write_text(doc, encoding="utf-8")
    conteo = {p: sum(1 for r in incluidas if r.particion == p) for p in PARTICIONES}
    print(
        f"Dataset {args.version}: {len(incluidas)} de {len(registros)} imágenes incluidas "
        f"(train {conteo['train']}, val {conteo['val']}, test {conteo['test']}). Salida en {dir_version}"
    )
    return 0


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    activar_espanol()
    p = argparse.ArgumentParser(
        description="Limpieza y curación del dataset: calidad, casi-duplicados, división por grupos y fusión de clases (actividad A8).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Ejemplo:\n"
            "  python3 curar_dataset.py --imagenes datos/crudos/2026 --etiquetas datos/etiquetas/yolo \\\n"
            "      --clases clases.txt --salida datos/curados --fusionar \"0,1,2:0 3:1\" --version v1.0"
        ),
    )
    p.add_argument("--imagenes", required=True, help="carpeta de imágenes (se recorre recursivamente; los nombres deben ser únicos)")
    p.add_argument("--etiquetas", help="carpeta con etiquetas YOLO (.txt con el mismo nombre que la imagen)")
    p.add_argument("--calidad", help="calidad.csv de calidad_captura.py (si falta, las métricas se calculan)")
    p.add_argument("--manifiesto", nargs="+", help="uno o varios manifiesto.csv de organizar_imagenes.py (para los grupos)")
    p.add_argument("--grupo-regex", help="expresión regular sobre el nombre sin extensión; el grupo es la 1.ª captura o la coincidencia")
    p.add_argument("--grupo-por", choices=("vuelo", "parcela"), default="vuelo",
                   help="con manifiesto o convención de nombres: agrupar por vuelo (parcela+fecha+vuelo) o por parcela (más estricto)")
    p.add_argument("--clases", required=True, help="archivo de clases (un nombre por renglón, en orden de id)")
    p.add_argument("--salida", required=True, help="carpeta raíz de salida; se crea <salida>/<version>/")
    p.add_argument("--split", nargs=3, type=float, default=[70.0, 15.0, 15.0], metavar=("TRAIN", "VAL", "TEST"),
                   help="porcentajes de imágenes para train, val y test (70 15 15)")
    p.add_argument("--semilla", type=int, default=42, help="semilla aleatoria de la partición (42)")
    p.add_argument("--hamming", type=int, default=6, help="distancia de Hamming máxima de pHash para casi-duplicados (6)")
    p.add_argument("--fusionar", help='fusión de clases, p. ej. "0,1,2:0 3:1" (nombre opcional: "0,1,2:0=dano_cogollero 3:1")')
    p.add_argument("--enlaces", action="store_true", help="crear enlaces simbólicos a las imágenes en lugar de copiarlas")
    p.add_argument("--version", default="v1.0", help="nombre de la versión del dataset (v1.0)")
    p.add_argument("--forzar", action="store_true", help="reemplazar <salida>/<version> si ya existe")
    p.add_argument("--sin-etiqueta-es-fondo", action="store_true",
                   help="incluir imágenes sin archivo de etiqueta como fondo (por omisión se excluyen)")
    p.add_argument("--umbral-nitidez", type=float, default=100.0, help="varianza del Laplaciano mínima (100)")
    p.add_argument("--lado-max", type=int, default=1024, help="lado mayor para medir nitidez si se calcula aquí (1024)")
    p.add_argument("--brillo-min", type=float, default=50.0, help="brillo medio mínimo (50)")
    p.add_argument("--brillo-max", type=float, default=205.0, help="brillo medio máximo (205)")
    p.add_argument("--pct-oscuro-max", type=float, default=20.0, help="%% máximo de píxeles oscuros (20)")
    p.add_argument("--pct-saturado-max", type=float, default=20.0, help="%% máximo de píxeles saturados (20)")
    p.add_argument("--nivel-oscuro", type=int, default=5, help="nivel de gris oscuro, <= (5)")
    p.add_argument("--nivel-saturado", type=int, default=250, help="nivel de gris saturado, >= (250)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    argv = list(sys.argv[1:] if argv is None else argv)
    args = construir_parser().parse_args(argv)
    try:
        return curar(args, argv)
    except (ErrorCuracion, ValueError, FileNotFoundError, re.error) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
