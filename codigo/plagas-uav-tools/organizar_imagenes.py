#!/usr/bin/env python3
"""Organiza, renombra y respalda con trazabilidad las imágenes de un vuelo (actividad A5).

Modo organizar (por omisión COPIA; con ``--mover`` borra el original solo después de
verificar el SHA-256 de la copia):

    datos/crudos/<AAAA>/<AAAA-MM-DD>_<PARCELA>_<VUELO>/<PARCELA>_<AAAAMMDD>_<VUELO>_<nnnn><ext>

- El orden (nnnn) sigue la hora de captura: EXIF ``DateTimeOriginal``; si no existe se
  usa la fecha de modificación del archivo y la columna ``fuente_fecha`` lo indica
  (``exif``, ``exif_par`` = DNG que toma la hora de su JPG hermano, o ``mtime``).
- Un JPG y un DNG con el mismo nombre base (disparo RAW+JPG) reciben el mismo número.
- Se escribe ``manifiesto.csv`` (una fila por archivo con SHA-256 y metadatos) y
  ``metadatos_vuelo.json`` (datos del vuelo, contenido de ``--meta``, conteos, rango de
  horas y caja GPS).
- Es idempotente: si el destino ya tiene un archivo idéntico (mismo SHA-256) se omite;
  si tiene contenido distinto con el mismo nombre es un error, salvo con ``--forzar``.
- Formatos: jpg, jpeg, tif, tiff, png y dng (dng: solo copia y hash, sin leer metadatos).

Modo verificar: ``--verificar DIR_VUELO`` recalcula el SHA-256 de cada archivo listado en
``manifiesto.csv`` y reporta OK, modificado o faltante (sirve también para revisar una
copia de respaldo). Código de salida 0 solo si todo está OK.

Ejemplos:
    python3 organizar_imagenes.py --origen /media/SD/DCIM/100MEDIA --destino ~/posdoc \\
        --parcela P01 --vuelo V01 --cultivo maiz --etapa V6 --meta vuelo_P01_V01.json
    python3 organizar_imagenes.py --verificar ~/posdoc/datos/crudos/2026/2026-11-21_P01_V01
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from plagas_uav import EXTENSIONES_CAPTURA, __version__
from plagas_uav.cli import activar_espanol
from plagas_uav.archivos import aviso, escribir_csv, escribir_json, leer_csv, leer_json, listar_imagenes
from plagas_uav.exif import MetadatosCaptura, leer_metadatos
from plagas_uav.hashes import sha256_archivo

CAMPOS_MANIFIESTO = [
    "archivo_nuevo",
    "archivo_original",
    "sha256",
    "fecha_hora",
    "fuente_fecha",
    "lat",
    "lon",
    "alt_gps_m",
    "alt_relativa_m",
    "camara",
    "focal_mm",
    "exposicion_s",
    "iso",
    "ancho_px",
    "alto_px",
    "parcela",
    "vuelo",
    "cultivo",
    "etapa",
    "gimbal_pitch_deg",  # columna adicional al final (XMP de DJI)
]
#: Campos estándar de ``--meta`` (siempre presentes en metadatos_vuelo.json, ``null`` si faltan).
CAMPOS_META = ["clima", "piloto", "dron", "altura_agl_plan_m", "traslape", "velocidad", "notas"]
ARCHIVOS_CONTROL = {"manifiesto.csv", "metadatos_vuelo.json"}
PATRON_ID = re.compile(r"^[A-Za-z0-9-]+$")


class ErrorOrganizacion(RuntimeError):
    """Error que detiene la organización sin copiar nada (o sin continuar)."""


@dataclass
class Captura:
    """Un archivo de origen con sus metadatos y su destino planeado."""

    origen: Path
    rel_origen: str
    meta: MetadatosCaptura
    fecha: dt.datetime
    fuente_fecha: str
    sha256: str = ""
    numero: int = 0
    destino: Optional[Path] = None
    accion: str = ""

    @property
    def clave_grupo(self) -> Tuple[str, str]:
        """(carpeta relativa, nombre base en minúsculas): agrupa pares RAW+JPG."""
        rel = Path(self.rel_origen)
        return (rel.parent.as_posix(), rel.stem.lower())


# --------------------------------------------------------------------------- planeación


def _fecha_mtime(ruta: Path) -> dt.datetime:
    return dt.datetime.fromtimestamp(ruta.stat().st_mtime).replace(microsecond=0)


def _clave_subseg(meta: MetadatosCaptura) -> float:
    if not meta.subsegundos:
        return 0.0
    digitos = re.sub(r"\D", "", meta.subsegundos)
    return float(f"0.{digitos}") if digitos else 0.0


def leer_capturas(origen: Path, excluir: Optional[Path] = None) -> List[Captura]:
    """Lista los archivos de ``origen`` y lee sus metadatos y fecha de captura."""
    rutas = listar_imagenes(origen, EXTENSIONES_CAPTURA, recursivo=True)
    if excluir is not None:
        excluir = excluir.absolute()
        rutas = [r for r in rutas if excluir not in r.absolute().parents]
    capturas: List[Captura] = []
    for ruta in rutas:
        es_dng = ruta.suffix.lower() == ".dng"
        meta = MetadatosCaptura() if es_dng else leer_metadatos(ruta)
        if meta.error:
            aviso(f"metadatos ilegibles en {ruta.name}: {meta.error}")
        if meta.fecha_hora is not None:
            fecha, fuente = meta.fecha_hora, "exif"
        else:
            fecha, fuente = _fecha_mtime(ruta), "mtime"
        capturas.append(Captura(ruta, ruta.relative_to(origen).as_posix(), meta, fecha, fuente))
    # Un DNG sin EXIF toma la hora de su JPG/TIFF hermano (mismo nombre base y carpeta).
    por_grupo: Dict[Tuple[str, str], List[Captura]] = {}
    for c in capturas:
        por_grupo.setdefault(c.clave_grupo, []).append(c)
    for miembros in por_grupo.values():
        con_exif = [m for m in miembros if m.fuente_fecha == "exif"]
        if con_exif:
            referencia = min(con_exif, key=lambda m: (m.fecha, _clave_subseg(m.meta)))
            for m in miembros:
                if m.fuente_fecha == "mtime":
                    m.fecha, m.fuente_fecha = referencia.fecha, "exif_par"
    return capturas


def fecha_del_vuelo(capturas: Sequence[Captura], fecha_arg: Optional[str]) -> Tuple[dt.date, str]:
    """Fecha del vuelo: ``--fecha``, o la hora EXIF más temprana, o la fecha de modificación."""
    if fecha_arg:
        try:
            return dt.date.fromisoformat(fecha_arg), "argumento --fecha"
        except ValueError as e:
            raise ErrorOrganizacion(f"--fecha debe tener formato AAAA-MM-DD: {fecha_arg}") from e
    con_exif = [c.fecha for c in capturas if c.fuente_fecha in ("exif", "exif_par")]
    if con_exif:
        dias = sorted({f.date() for f in con_exif})
        if (dias[-1] - dias[0]).days > 1:
            aviso(f"las fechas EXIF abarcan del {dias[0]} al {dias[-1]}: ¿son varios vuelos o el reloj de la cámara está mal?")
        return min(con_exif).date(), "exif"
    aviso("ninguna imagen tiene fecha EXIF: la fecha del vuelo se toma de la fecha de modificación (use --fecha si no es correcta)")
    return min(c.fecha for c in capturas).date(), "mtime"


def planear(
    capturas: List[Captura], carpeta_vuelo: Path, prefijo: str, forzar: bool
) -> List[str]:
    """Asigna número y destino a cada captura, calcula SHA-256 y detecta conflictos.

    Returns:
        Lista de conflictos (archivo destino existente con contenido distinto) si no se usa ``--forzar``.
    """
    grupos: Dict[Tuple[str, str], List[Captura]] = {}
    for c in capturas:
        grupos.setdefault(c.clave_grupo, []).append(c)
    orden = sorted(
        grupos.values(),
        key=lambda g: min((m.fecha, _clave_subseg(m.meta), m.rel_origen) for m in g),
    )
    ancho = max(4, len(str(len(orden))))
    conflictos: List[str] = []
    usados: Dict[str, str] = {}
    for numero, miembros in enumerate(orden, start=1):
        for c in miembros:
            c.numero = numero
            nombre = f"{prefijo}_{numero:0{ancho}d}{c.origen.suffix.lower()}"
            if nombre in usados:
                raise ErrorOrganizacion(
                    f"Dos archivos de origen producirían el mismo nombre {nombre}: {usados[nombre]} y {c.rel_origen}"
                )
            usados[nombre] = c.rel_origen
            c.destino = carpeta_vuelo / nombre
            c.sha256 = sha256_archivo(c.origen)
            if c.destino.exists():
                if sha256_archivo(c.destino) == c.sha256:
                    c.accion = "omitir_identico"
                elif forzar:
                    c.accion = "sobrescribir"
                else:
                    c.accion = "conflicto"
                    conflictos.append(f"{c.destino.name} (origen {c.rel_origen}) ya existe con contenido distinto")
            else:
                c.accion = "copiar"
    return conflictos


# --------------------------------------------------------------------------- ejecución


def copiar_verificado(origen: Path, destino: Path, sha_esperado: str) -> None:
    """Copia a un temporal en la carpeta destino, verifica SHA-256 y renombra de forma atómica."""
    temporal = destino.with_name(f".{destino.name}.tmp-{os.getpid()}")
    try:
        shutil.copy2(origen, temporal)
        sha_copia = sha256_archivo(temporal)
        if sha_copia != sha_esperado:
            raise ErrorOrganizacion(
                f"El SHA-256 de la copia no coincide con el original: {origen} (origen {sha_esperado[:12]}…, copia {sha_copia[:12]}…)"
            )
        os.replace(temporal, destino)
    finally:
        if temporal.exists():
            temporal.unlink()


def _redondear(x: Optional[float], nd: int) -> Optional[float]:
    return None if x is None else round(x, nd)


def fila_manifiesto(c: Captura, args: argparse.Namespace) -> Dict[str, Any]:
    """Fila de ``manifiesto.csv`` para una captura."""
    m = c.meta
    return {
        "archivo_nuevo": c.destino.name if c.destino else "",
        "archivo_original": c.rel_origen,
        "sha256": c.sha256,
        "fecha_hora": c.fecha.isoformat(timespec="seconds"),
        "fuente_fecha": c.fuente_fecha,
        "lat": _redondear(m.lat, 8),
        "lon": _redondear(m.lon, 8),
        "alt_gps_m": _redondear(m.alt_gps_m, 3),
        "alt_relativa_m": m.alt_relativa_m,
        "camara": m.camara,
        "focal_mm": _redondear(m.focal_mm, 3),
        "exposicion_s": m.exposicion_s,
        "iso": m.iso,
        "ancho_px": m.ancho_px,
        "alto_px": m.alto_px,
        "parcela": args.parcela,
        "vuelo": args.vuelo,
        "cultivo": args.cultivo,
        "etapa": args.etapa,
        "gimbal_pitch_deg": m.gimbal_pitch_deg,
    }


def leer_meta_extra(ruta: Optional[str]) -> Dict[str, Any]:
    """Lee ``--meta``: los campos estándar van al nivel superior y el resto a ``otros``."""
    salida: Dict[str, Any] = {k: None for k in CAMPOS_META}
    salida["otros"] = {}
    if not ruta:
        return salida
    try:
        contenido = leer_json(ruta)
    except (OSError, ValueError) as e:
        raise ErrorOrganizacion(f"No se pudo leer --meta {ruta}: {e}") from e
    if not isinstance(contenido, dict):
        raise ErrorOrganizacion("--meta debe contener un objeto JSON (llaves {...})")
    for k, v in contenido.items():
        if k in CAMPOS_META:
            salida[k] = v
        else:
            salida["otros"][k] = v
    if salida["otros"]:
        aviso(f"campos no estándar en --meta guardados en 'otros': {', '.join(sorted(salida['otros']))}")
    return salida


def metadatos_vuelo(
    capturas: Sequence[Captura],
    args: argparse.Namespace,
    fecha: dt.date,
    fuente_fecha: str,
    carpeta_vuelo: Path,
    meta_extra: Dict[str, Any],
) -> Dict[str, Any]:
    """Contenido de ``metadatos_vuelo.json``."""
    fechas = sorted(c.fecha for c in capturas)
    lats = [c.meta.lat for c in capturas if c.meta.lat is not None]
    lons = [c.meta.lon for c in capturas if c.meta.lon is not None]
    alts = [c.meta.alt_relativa_m for c in capturas if c.meta.alt_relativa_m is not None]
    por_ext: Dict[str, int] = {}
    for c in capturas:
        ext = c.origen.suffix.lower()
        por_ext[ext] = por_ext.get(ext, 0) + 1
    fuentes: Dict[str, int] = {}
    for c in capturas:
        fuentes[c.fuente_fecha] = fuentes.get(c.fuente_fecha, 0) + 1
    datos: Dict[str, Any] = {
        "herramienta": "organizar_imagenes.py",
        "version": __version__,
        "generado": dt.datetime.now().isoformat(timespec="seconds"),
        "parcela": args.parcela,
        "vuelo": args.vuelo,
        "cultivo": args.cultivo,
        "etapa": args.etapa,
        "fecha_vuelo": fecha.isoformat(),
        "fuente_fecha_vuelo": fuente_fecha,
        "modo": "mover" if args.mover else "copiar",
        "origen": str(Path(args.origen).resolve()),
        "carpeta_vuelo": str(carpeta_vuelo.resolve()),
    }
    datos.update(meta_extra)
    datos.update(
        {
            "n_archivos": len(capturas),
            "n_disparos": len({c.numero for c in capturas}),
            "por_extension": por_ext,
            "fuente_fecha_conteo": fuentes,
            "n_con_gps": sum(1 for c in capturas if c.meta.lat is not None and c.meta.lon is not None),
            "rango_tiempo": {
                "inicio": fechas[0].isoformat(timespec="seconds"),
                "fin": fechas[-1].isoformat(timespec="seconds"),
                "duracion_s": (fechas[-1] - fechas[0]).total_seconds(),
            }
            if fechas
            else None,
            "caja_gps": {"lat_min": min(lats), "lat_max": max(lats), "lon_min": min(lons), "lon_max": max(lons)}
            if lats and lons
            else None,
            "alt_relativa_m": {"min": min(alts), "max": max(alts), "mediana": statistics.median(alts)} if alts else None,
            "camaras": sorted({c.meta.camara for c in capturas if c.meta.camara}),
        }
    )
    return datos


def organizar(args: argparse.Namespace) -> int:
    """Modo organizar. Devuelve el código de salida."""
    for nombre in ("origen", "destino", "parcela", "vuelo", "cultivo", "etapa"):
        if not getattr(args, nombre):
            raise ErrorOrganizacion(f"Falta --{nombre} (obligatorio si no se usa --verificar)")
    for nombre in ("parcela", "vuelo"):
        valor = getattr(args, nombre)
        if not PATRON_ID.match(valor):
            raise ErrorOrganizacion(f"--{nombre} solo admite letras, números y guion (sin '_' ni espacios): {valor!r}")
    if not re.match(r"^P\d{2,}$", args.parcela) or not re.match(r"^V\d{2,}$", args.vuelo):
        aviso("se recomienda la convención P01, P02... para parcela y V01, V02... para vuelo")
    origen = Path(args.origen)
    if not origen.is_dir():
        raise ErrorOrganizacion(f"No existe la carpeta de origen: {origen}")
    destino = Path(args.destino).expanduser()
    base_datos = destino if destino.name == "datos" else destino / "datos"
    meta_extra = leer_meta_extra(args.meta)

    capturas = leer_capturas(origen, excluir=base_datos)
    if not capturas:
        raise ErrorOrganizacion(f"No hay imágenes ({', '.join(EXTENSIONES_CAPTURA)}) en {origen}")
    fecha, fuente_fecha = fecha_del_vuelo(capturas, args.fecha)
    carpeta_vuelo = base_datos / "crudos" / f"{fecha:%Y}" / f"{fecha.isoformat()}_{args.parcela}_{args.vuelo}"
    prefijo = f"{args.parcela}_{fecha:%Y%m%d}_{args.vuelo}"
    conflictos = planear(capturas, carpeta_vuelo, prefijo, args.forzar)
    if conflictos:
        print("ERROR: hay archivos en el destino con el mismo nombre y contenido distinto (no se copió nada):", file=sys.stderr)
        for c in conflictos[:50]:
            print(f"  - {c}", file=sys.stderr)
        if len(conflictos) > 50:
            print(f"  ... y {len(conflictos) - 50} más", file=sys.stderr)
        print("Use --forzar para sobrescribirlos (o revise si es otro vuelo).", file=sys.stderr)
        return 2
    sin_exif = sum(1 for c in capturas if c.fuente_fecha == "mtime")
    if sin_exif:
        aviso(f"{sin_exif} archivo(s) sin fecha EXIF: se ordenaron por fecha de modificación (fuente_fecha = mtime)")
    if args.simular:
        print(f"Simulación: {len(capturas)} archivo(s) -> {carpeta_vuelo}")
        for c in sorted(capturas, key=lambda x: x.destino.name if x.destino else ""):
            print(f"  {c.rel_origen} -> {c.destino.name if c.destino else '?'} [{c.accion}; {c.fuente_fecha}]")
        return 0

    carpeta_vuelo.mkdir(parents=True, exist_ok=True)
    conteo = {"copiar": 0, "omitir_identico": 0, "sobrescribir": 0}
    ordenadas = sorted(capturas, key=lambda x: x.destino.name if x.destino else "")
    for c in ordenadas:
        assert c.destino is not None
        if c.accion in ("copiar", "sobrescribir"):
            copiar_verificado(c.origen, c.destino, c.sha256)
        conteo[c.accion] += 1
    escribir_csv(carpeta_vuelo / "manifiesto.csv", [fila_manifiesto(c, args) for c in ordenadas], CAMPOS_MANIFIESTO)
    escribir_json(
        carpeta_vuelo / "metadatos_vuelo.json",
        metadatos_vuelo(capturas, args, fecha, fuente_fecha, carpeta_vuelo, meta_extra),
    )
    if args.mover:
        # Solo al final: todas las copias ya se verificaron y el manifiesto está escrito.
        for c in ordenadas:
            c.origen.unlink()
    print(
        f"Vuelo organizado en {carpeta_vuelo}\n"
        f"  copiados: {conteo['copiar']}, omitidos por ser idénticos: {conteo['omitir_identico']}, "
        f"sobrescritos: {conteo['sobrescribir']}{' (originales borrados: --mover)' if args.mover else ''}\n"
        f"  manifiesto.csv y metadatos_vuelo.json escritos."
    )
    return 0


# --------------------------------------------------------------------------- verificación


def verificar(dir_vuelo: Path, reporte: Optional[str] = None) -> int:
    """Recalcula SHA-256 contra ``manifiesto.csv``. Devuelve 0 si todo está OK, 1 si no."""
    manifiesto = dir_vuelo / "manifiesto.csv"
    if not manifiesto.exists():
        raise ErrorOrganizacion(f"No existe {manifiesto}")
    filas = leer_csv(manifiesto)
    resultados = []
    for f in filas:
        ruta = dir_vuelo / f["archivo_nuevo"]
        if not ruta.exists():
            estado = "faltante"
        elif sha256_archivo(ruta) != f["sha256"]:
            estado = "modificado"
        else:
            estado = "OK"
        resultados.append({"archivo": f["archivo_nuevo"], "estado": estado, "sha256_manifiesto": f["sha256"]})
    registrados = {f["archivo_nuevo"] for f in filas}
    extras = sorted(
        p.name
        for p in dir_vuelo.iterdir()
        if p.is_file() and p.name not in registrados and p.name not in ARCHIVOS_CONTROL and not p.name.startswith(".")
    )
    conteo = {e: sum(1 for r in resultados if r["estado"] == e) for e in ("OK", "modificado", "faltante")}
    print(f"Verificación de {dir_vuelo}")
    print(f"  OK: {conteo['OK']}  modificados: {conteo['modificado']}  faltantes: {conteo['faltante']}  "
          f"no registrados en el manifiesto: {len(extras)}")
    for r in resultados:
        if r["estado"] != "OK":
            print(f"  {r['estado'].upper()}: {r['archivo']}")
    for e in extras:
        print(f"  NO REGISTRADO: {e}")
    if reporte:
        escribir_csv(
            reporte,
            resultados + [{"archivo": e, "estado": "no_registrado", "sha256_manifiesto": ""} for e in extras],
            ["archivo", "estado", "sha256_manifiesto"],
        )
    return 0 if conteo["modificado"] == 0 and conteo["faltante"] == 0 else 1


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    activar_espanol()
    p = argparse.ArgumentParser(
        description="Organiza, renombra y respalda las imágenes de un vuelo con manifiesto SHA-256 (actividad A5).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Ejemplos:\n"
            "  python3 organizar_imagenes.py --origen /media/SD/DCIM/100MEDIA --destino ~/posdoc \\\n"
            "      --parcela P01 --vuelo V01 --cultivo maiz --etapa V6 --meta vuelo.json\n"
            "  python3 organizar_imagenes.py --verificar ~/posdoc/datos/crudos/2026/2026-11-21_P01_V01"
        ),
    )
    p.add_argument("--origen", help="carpeta con las imágenes del vuelo (p. ej. la tarjeta SD); se recorre recursivamente")
    p.add_argument(
        "--destino",
        help="raíz de datos del proyecto: se escribe en <destino>/datos/crudos/... (si <destino> ya se llama 'datos', dentro de él)",
    )
    p.add_argument("--parcela", help="identificador de parcela, p. ej. P01")
    p.add_argument("--vuelo", help="identificador de vuelo dentro del día, p. ej. V01")
    p.add_argument("--cultivo", help="cultivo, p. ej. maiz")
    p.add_argument("--etapa", help="etapa fenológica, p. ej. V6")
    p.add_argument("--fecha", help="fecha del vuelo AAAA-MM-DD (sustituye la tomada de EXIF; útil si el reloj de la cámara está mal)")
    p.add_argument("--mover", action="store_true", help="borra cada original después de verificar su copia (por omisión se copia)")
    p.add_argument("--meta", help="JSON con datos del vuelo: clima, piloto, dron, altura_agl_plan_m, traslape, velocidad, notas")
    p.add_argument("--forzar", action="store_true", help="sobrescribe archivos del destino que tengan el mismo nombre y contenido distinto")
    p.add_argument("--simular", action="store_true", help="muestra el plan (nombres nuevos) sin copiar nada")
    p.add_argument("--verificar", metavar="DIR_VUELO", help="modo verificación: compara la carpeta del vuelo contra su manifiesto.csv")
    p.add_argument("--reporte", help="con --verificar: CSV donde se escribe el resultado por archivo")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    args = construir_parser().parse_args(argv)
    try:
        if args.verificar:
            return verificar(Path(args.verificar), args.reporte)
        return organizar(args)
    except ErrorOrganizacion as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
