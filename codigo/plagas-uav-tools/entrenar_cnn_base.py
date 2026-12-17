#!/usr/bin/env python3
"""Línea base de clasificación de teselas con CNN: sano / dano_cogollero / otro_dano (actividad A10).

Datos (``--datos``), en una de dos formas:

1. Con particiones ya hechas (recomendado; p. ej. salidas de curar_dataset.py recortadas
   en teselas)::

       datos/train/<clase>/*.png   datos/val/<clase>/*.png   datos/test/<clase>/*.png

2. Una sola carpeta con subcarpetas por clase; se divide con ``--split`` y ``--semilla``
   (estratificado por clase) o por grupos con ``--grupo-regex`` (evita que teselas de la
   misma imagen o vuelo queden en particiones distintas).

Modelos de torchvision: ``resnet18``, ``mobilenet_v3_small`` o ``efficientnet_b0``. Con
``--preentrenado`` se usan pesos de ImageNet (requiere internet la primera vez; pensado
para el equipo del CDA); sin él, la inicialización es aleatoria. Con ``--pesos-locales``
se usa en su lugar la versión equivalente de la biblioteca timm (``resnet18``,
``mobilenetv3_small_100`` o ``efficientnet_b0``) con pesos de ImageNet leídos de un archivo
local, para equipos sin acceso al servidor de pesos de torchvision.

Aumentos para teselas aéreas nadir: volteos horizontal y vertical, rotaciones de 90° y
variación leve de color. Pérdida: entropía cruzada ponderada por clase; optimizador AdamW;
tasa de aprendizaje con calendario coseno; detención temprana por F1 macro de validación.

Salidas en ``--salida``: ``historial.csv``, ``curvas.png``, ``mejor_modelo.pt``,
``metricas.json``, ``matriz_confusion.png`` y ``resumen.md``.

Ejemplo:
    python3 entrenar_cnn_base.py --datos teselas_v1.0 --modelo resnet18 --epocas 30 --lote 32 \\
        --preentrenado --dispositivo auto --salida resultados/cnn_resnet18
"""

from __future__ import annotations

import argparse
import random
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from plagas_uav import EXTENSIONES_IMAGEN, __version__
from plagas_uav.cli import activar_espanol
from plagas_uav import graficas as gr
from plagas_uav.archivos import aviso, aviso_fuerte, escribir_csv, escribir_json, listar_imagenes
from plagas_uav.metricas import exactitud, f1_macro, matriz_confusion, prf_desde_matriz
from plagas_uav.particion import PARTICIONES, dividir_estratificado, dividir_por_grupos
from plagas_uav.reportes import ahora_iso, fmt, tabla_markdown
from plagas_uav.yolo import leer_clases

try:
    import torch
    import torchvision
    from torch import nn
except ImportError:  # pragma: no cover - se informa en main()
    torch = None  # type: ignore[assignment]

MODELOS = ("resnet18", "mobilenet_v3_small", "efficientnet_b0")
NOMBRES_MODELO = {"resnet18": "ResNet-18", "mobilenet_v3_small": "MobileNetV3-Small", "efficientnet_b0": "EfficientNet-B0"}
PESOS_IMAGENET = {
    "resnet18": "ResNet18_Weights",
    "mobilenet_v3_small": "MobileNet_V3_Small_Weights",
    "efficientnet_b0": "EfficientNet_B0_Weights",
}
NOMBRES_TIMM = {"resnet18": "resnet18", "mobilenet_v3_small": "mobilenetv3_small_100", "efficientnet_b0": "efficientnet_b0"}
MEDIA_IMAGENET = (0.485, 0.456, 0.406)
DESV_IMAGENET = (0.229, 0.224, 0.225)
Muestra = Tuple[Path, int]


class ErrorEntrenamiento(RuntimeError):
    """Error de datos o configuración que impide entrenar."""


# --------------------------------------------------------------------------- datos


@dataclass
class Datos:
    """Muestras por partición, clases y cómo se obtuvo la división."""

    raiz: Path
    clases: List[str]
    particiones: Dict[str, List[Muestra]]
    modo: str
    advertencias: List[str] = field(default_factory=list)

    def conteos(self) -> Dict[str, Dict[str, int]]:
        """Número de imágenes por partición y clase."""
        return {
            p: {c: sum(1 for _, y in self.particiones.get(p, []) if y == i) for i, c in enumerate(self.clases)}
            for p in PARTICIONES
        }


def _subcarpetas(carpeta: Path) -> List[str]:
    return sorted(p.name for p in carpeta.iterdir() if p.is_dir() and not p.name.startswith("."))


def _muestras(carpeta: Path, clases: Sequence[str]) -> List[Muestra]:
    salida: List[Muestra] = []
    for i, c in enumerate(clases):
        d = carpeta / c
        if d.is_dir():
            salida += [(p, i) for p in listar_imagenes(d, EXTENSIONES_IMAGEN, recursivo=True)]
    return salida


def preparar_datos(args: argparse.Namespace) -> Datos:
    """Descubre las imágenes, arma las particiones y aplica ``--limite-por-clase``."""
    raiz = Path(args.datos)
    if not raiz.is_dir():
        raise ErrorEntrenamiento(f"No existe la carpeta de datos: {raiz}")
    clases_arg = leer_clases(args.clases) if args.clases else None
    advertencias: List[str] = []
    if (raiz / "train").is_dir():
        if not (raiz / "val").is_dir():
            raise ErrorEntrenamiento(f"Existe {raiz / 'train'} pero falta {raiz / 'val'}")
        clases = clases_arg or _subcarpetas(raiz / "train")
        particiones = {p: _muestras(raiz / p, clases) for p in PARTICIONES if (raiz / p).is_dir()}
        modo = "subcarpetas train/val/test ya existentes"
    else:
        clases = clases_arg or _subcarpetas(raiz)
        semilla_part = args.semilla if getattr(args, "semilla_particion", None) is None else args.semilla_particion
        todas = {m[0].relative_to(raiz).as_posix(): m for m in _muestras(raiz, clases)}
        asignacion: Optional[Dict[str, str]] = None
        if args.grupo_regex:
            regex = re.compile(args.grupo_regex)
            grupos: Dict[str, str] = {}
            for k, (ruta, _) in todas.items():
                m = regex.search(ruta.stem)
                grupos[k] = (m.group(1) if m.groups() else m.group(0)) if m else f"imagen:{ruta.stem}"
            tamanos = Counter(grupos.values())
            if len(tamanos) >= 3:
                por_grupo = dividir_por_grupos(dict(tamanos), args.split, semilla_part)
                asignacion = {k: por_grupo[g] for k, g in grupos.items()}
                modo = f"división por grupos ({len(tamanos)} grupos, --grupo-regex) con semilla {semilla_part}"
            else:
                mensaje = f"--grupo-regex produjo solo {len(tamanos)} grupo(s): se usa división estratificada por tesela (posible fuga)."
                aviso_fuerte(mensaje)
                advertencias.append(mensaje)
        if asignacion is None:
            asignacion = dividir_estratificado({k: y for k, (_, y) in todas.items()}, args.split, semilla_part)
            modo = f"división aleatoria estratificada por clase con semilla {semilla_part}"
            if not args.grupo_regex:
                advertencias.append(
                    "División aleatoria por tesela: teselas de la misma imagen o vuelo pueden quedar en particiones "
                    "distintas (fuga de información). Para resultados reportables use particiones por grupos."
                )
        particiones = {p: [todas[k] for k in sorted(todas) if asignacion[k] == p] for p in PARTICIONES}
    if not clases:
        raise ErrorEntrenamiento(f"No hay subcarpetas de clase en {raiz}")
    if args.limite_por_clase:
        rng = random.Random(args.semilla)
        for p, muestras in particiones.items():
            por_clase: Dict[int, List[Muestra]] = defaultdict(list)
            for m in muestras:
                por_clase[m[1]].append(m)
            recortadas: List[Muestra] = []
            for y in sorted(por_clase):
                lista = sorted(por_clase[y])
                rng.shuffle(lista)
                recortadas += lista[: args.limite_por_clase]
            particiones[p] = sorted(recortadas)
        advertencias.append(f"Se usó --limite-por-clase {args.limite_por_clase} (máximo por clase en cada partición).")
    datos = Datos(raiz, list(clases), particiones, modo, advertencias)
    for p in PARTICIONES:
        if not datos.particiones.get(p):
            raise ErrorEntrenamiento(f"La partición '{p}' está vacía: se necesitan imágenes en train, val y test")
    sin_train = [c for c, n in datos.conteos()["train"].items() if n == 0]
    if sin_train:
        raise ErrorEntrenamiento(f"Clases sin imágenes de entrenamiento: {', '.join(sin_train)}")
    return datos


class Rotacion90:
    """Rota el tensor (C, H, W) un múltiplo aleatorio de 90° (en tomas nadir no hay orientación preferente)."""

    def __call__(self, x: "torch.Tensor") -> "torch.Tensor":
        k = int(torch.randint(0, 4, (1,)).item())
        return torch.rot90(x, k, dims=(1, 2)) if k else x


def transformaciones(tam: int, entrenamiento: bool) -> Any:
    """Transformaciones de torchvision: aumentos solo en entrenamiento; normalización de ImageNet."""
    from torchvision import transforms as T

    pasos: List[Any] = [T.Resize((tam, tam))]
    if entrenamiento:
        pasos += [T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.ColorJitter(0.1, 0.1, 0.1, 0.02)]
    pasos.append(T.ToTensor())
    if entrenamiento:
        pasos.append(Rotacion90())
    pasos.append(T.Normalize(MEDIA_IMAGENET, DESV_IMAGENET))
    return T.Compose(pasos)


class DatasetTeselas:
    """Conjunto de datos de teselas (compatible con ``torch.utils.data.DataLoader``)."""

    def __init__(self, muestras: Sequence[Muestra], transformacion: Any) -> None:
        self.muestras = list(muestras)
        self.transformacion = transformacion

    def __len__(self) -> int:
        return len(self.muestras)

    def __getitem__(self, i: int) -> Tuple[Any, int]:
        from PIL import Image

        ruta, y = self.muestras[i]
        with Image.open(ruta) as im:
            img = im.convert("RGB")
        return self.transformacion(img), y


# --------------------------------------------------------------------------- modelo y entrenamiento


def construir_modelo(nombre: str, n_clases: int, preentrenado: bool, pesos_locales: Optional[str] = None) -> "nn.Module":
    """Construye el modelo y reemplaza la última capa por ``n_clases`` salidas.

    Sin ``pesos_locales`` usa torchvision (pesos de ImageNet si ``preentrenado``). Con
    ``pesos_locales`` usa el modelo equivalente de timm y carga ese archivo de pesos de
    ImageNet; la capa de clasificación se reinicia con ``n_clases`` salidas.

    Raises:
        ErrorEntrenamiento: si se pidieron pesos de ImageNet y no se pudieron obtener.
    """
    if nombre not in MODELOS:
        raise ErrorEntrenamiento(f"Modelo no soportado: {nombre}")
    if pesos_locales:
        try:
            import timm  # noqa: PLC0415
        except ImportError as e:
            raise ErrorEntrenamiento("--pesos-locales requiere la biblioteca timm (pip install timm)") from e
        if not Path(pesos_locales).is_file():
            raise ErrorEntrenamiento(f"No existe el archivo de pesos: {pesos_locales}")
        try:
            return timm.create_model(NOMBRES_TIMM[nombre], pretrained=True, num_classes=n_clases,
                                     pretrained_cfg_overlay={"file": str(pesos_locales)})
        except Exception as e:  # noqa: BLE001
            raise ErrorEntrenamiento(f"No se pudieron cargar los pesos locales {pesos_locales}: {type(e).__name__}: {e}") from e
    constructor = getattr(torchvision.models, nombre)
    pesos = getattr(torchvision.models, PESOS_IMAGENET[nombre]).DEFAULT if preentrenado else None
    try:
        modelo = constructor(weights=pesos)
    except Exception as e:  # noqa: BLE001
        if preentrenado:
            raise ErrorEntrenamiento(
                "No se pudieron obtener los pesos de ImageNet (se descargan de internet la primera vez y quedan en "
                f"~/.cache/torch/hub/checkpoints). Ejecute con red o sin --preentrenado. Detalle: {type(e).__name__}: {e}"
            ) from e
        raise
    if nombre == "resnet18":
        modelo.fc = nn.Linear(modelo.fc.in_features, n_clases)
    else:
        modelo.classifier[-1] = nn.Linear(modelo.classifier[-1].in_features, n_clases)
    return modelo


def pesos_por_clase(conteos: Sequence[int]) -> List[float]:
    """Pesos inversamente proporcionales a la frecuencia: w_c = N / (K · n_c)."""
    total, k = float(sum(conteos)), len(conteos)
    return [total / (k * n) if n > 0 else 0.0 for n in conteos]


def elegir_dispositivo(opcion: str) -> str:
    """Resuelve ``auto`` | ``cpu`` | ``cuda``."""
    disponible = bool(torch.cuda.is_available())
    if opcion == "cuda" and not disponible:
        raise ErrorEntrenamiento("Se pidió --dispositivo cuda pero PyTorch no ve ninguna GPU CUDA")
    if opcion == "auto":
        return "cuda" if disponible else "cpu"
    return opcion


def fijar_semillas(semilla: int) -> None:
    """Semillas de Python, NumPy y PyTorch."""
    random.seed(semilla)
    np.random.seed(semilla)
    torch.manual_seed(semilla)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(semilla)


def correr_epoca(
    modelo: "nn.Module", cargador: Any, criterio: Any, dispositivo: str, n_clases: int, optimizador: Any = None
) -> Dict[str, Any]:
    """Una pasada por el cargador; entrena si se da ``optimizador``. Devuelve pérdida, exactitud y F1 macro."""
    entrenar = optimizador is not None
    modelo.train(entrenar)
    perdida_total, n = 0.0, 0
    y_true: List[int] = []
    y_pred: List[int] = []
    with torch.set_grad_enabled(entrenar):
        for x, y in cargador:
            x, y = x.to(dispositivo), y.to(dispositivo)
            salida = modelo(x)
            perdida = criterio(salida, y)
            if entrenar:
                optimizador.zero_grad()
                perdida.backward()
                optimizador.step()
            perdida_total += float(perdida.item()) * len(y)
            n += len(y)
            y_true += y.tolist()
            y_pred += salida.argmax(dim=1).tolist()
    m = matriz_confusion(y_true, y_pred, n_clases)
    return {"perdida": perdida_total / max(n, 1), "exactitud": exactitud(m), "f1_macro": f1_macro(m), "matriz": m}


def cargador(muestras: Sequence[Muestra], tam: int, lote: int, entrenamiento: bool, semilla: int, trabajadores: int) -> Any:
    """``DataLoader`` con barajado reproducible (solo entrenamiento)."""
    from torch.utils.data import DataLoader

    generador = torch.Generator()
    generador.manual_seed(semilla)
    ds = DatasetTeselas(muestras, transformaciones(tam, entrenamiento))
    # Un último lote de 1 imagen rompe BatchNorm en modo entrenamiento: se descarta solo en ese caso.
    descartar = entrenamiento and len(ds) > lote and len(ds) % lote == 1
    return DataLoader(ds, batch_size=lote, shuffle=entrenamiento, num_workers=trabajadores,
                      generator=generador, drop_last=descartar)


# --------------------------------------------------------------------------- gráficas


def grafica_curvas(historial: Sequence[Dict[str, Any]], mejor_epoca: int, ruta: Path) -> None:
    """Curvas de aprendizaje: pérdida y F1 macro (entrenamiento y validación) por época."""
    plt = gr.pyplot()
    epocas = [h["epoca"] for h in historial]
    fig, ejes = plt.subplots(1, 2, figsize=(10, 4))
    paneles = (("perdida", "Pérdida (entropía cruzada ponderada)"), ("f1_macro", "F1 macro"))
    for ax, (clave, titulo) in zip(ejes, paneles):
        for i, (parte, etiqueta) in enumerate((("entrenamiento", "Entrenamiento"), ("validacion", "Validación"))):
            ax.plot(
                epocas, [h[f"{clave}_{parte}"] for h in historial], color=gr.SERIES[i], linewidth=2,
                marker="o", markersize=5, markeredgecolor=gr.SUPERFICIE, markeredgewidth=1.5,
                solid_capstyle="round", solid_joinstyle="round", label=etiqueta,
            )
        ax.axvline(mejor_epoca, color=gr.TINTA_TENUE, linewidth=1)
        a_la_derecha = mejor_epoca >= (epocas[0] + epocas[-1]) / 2 and len(epocas) > 1
        ax.annotate(f"mejor época: {mejor_epoca}", xy=(mejor_epoca, 1.0), xycoords=("data", "axes fraction"),
                    xytext=(-4 if a_la_derecha else 4, -4), textcoords="offset points", va="top",
                    ha="right" if a_la_derecha else "left", fontsize=8, color=gr.TINTA_SECUNDARIA)
        ax.set_title(titulo, loc="left")
        ax.set_xlabel("Época")
        ax.set_xticks(epocas if len(epocas) <= 15 else epocas[:: max(1, len(epocas) // 10)])
        if clave == "f1_macro":
            ax.set_ylim(0, 1.02)
        gr.estilizar(ax)
        leyenda = ax.legend(frameon=False, loc="best")
        for texto in leyenda.get_texts():
            texto.set_color(gr.TINTA_SECUNDARIA)
    fig.tight_layout()
    fig.savefig(ruta, dpi=120)
    plt.close(fig)


def grafica_matriz(m: np.ndarray, clases: Sequence[str], ruta: Path) -> None:
    """Matriz de confusión de prueba (conteos) con rampa de un solo tono."""
    plt = gr.pyplot()
    from matplotlib.colors import Normalize, to_hex

    mapa = gr.mapa_secuencial()
    norma = Normalize(vmin=0, vmax=max(1, int(m.max())))
    lado = max(4.0, 1.2 * len(clases) + 2)
    fig, ax = plt.subplots(figsize=(lado + 1, lado))
    imagen = ax.imshow(m, cmap=mapa, norm=norma)
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            fondo = to_hex(mapa(norma(m[i, j])))
            ax.text(j, i, str(int(m[i, j])), ha="center", va="center", fontsize=11, color=gr.color_texto_sobre(fondo))
    ax.set_xticks(range(len(clases)))
    ax.set_yticks(range(len(clases)))
    ax.set_xticklabels(clases, rotation=20, ha="right")
    ax.set_yticklabels(clases)
    ax.set_xlabel("Predicción")
    ax.set_ylabel("Verdad")
    ax.set_title("Matriz de confusión (prueba)", loc="left")
    gr.estilizar(ax, rejilla_y=False)
    barra = fig.colorbar(imagen, ax=ax, fraction=0.046, pad=0.04)
    barra.ax.tick_params(colors=gr.TINTA_SECUNDARIA, labelcolor=gr.TINTA_SECUNDARIA)
    barra.outline.set_edgecolor(gr.EJE)
    barra.set_label("Imágenes", color=gr.TINTA_SECUNDARIA)
    fig.tight_layout()
    fig.savefig(ruta, dpi=120)
    plt.close(fig)


# --------------------------------------------------------------------------- reporte


def resumen_markdown(info: Dict[str, Any]) -> str:
    """Contenido de ``resumen.md``."""
    d, mo, e, pr = info["datos"], info["modelo"], info["entrenamiento"], info["prueba"]
    L: List[str] = []
    if info.get("nota"):
        L += [f"**{info['nota']}**", ""]
    L += [
        f"# Resumen del entrenamiento CNN base ({NOMBRES_MODELO[mo['nombre']]})",
        "",
        f"- Fecha: {info['fecha']}; herramienta: entrenar_cnn_base.py, versión {__version__}",
        "",
        "## Datos",
        "",
        f"- Carpeta: `{d['raiz']}`",
        f"- División: {d['modo']}",
        f"- Clases (id: nombre): {', '.join(f'{i}: {c}' for i, c in enumerate(d['clases']))}",
        "",
        tabla_markdown(
            ["Partición"] + d["clases"] + ["Total"],
            [[p] + [d["conteos"][p][c] for c in d["clases"]] + [sum(d["conteos"][p].values())] for p in PARTICIONES],
        ),
        "",
        "## Modelo y entrenamiento",
        "",
        tabla_markdown(
            ["Concepto", "Valor"],
            [
                ["Modelo", f"{NOMBRES_MODELO[mo['nombre']]} ({mo['parametros']:,} parámetros)".replace(",", " ")],
                ["Pesos iniciales", (f"ImageNet (timm, {mo['pesos_locales']})" if mo.get("pesos_locales") else "ImageNet (preentrenado)" if mo["preentrenado"] else "aleatorios (sin preentrenar)")],
                ["Tamaño de entrada", f"{mo['tam']}×{mo['tam']} px"],
                ["Dispositivo", e["dispositivo"]],
                ["Épocas (solicitadas / ejecutadas)", f"{e['epocas_solicitadas']} / {e['epocas_ejecutadas']}"],
                ["Mejor época (F1 macro de validación)", f"{e['mejor_epoca']} (F1 macro val = {fmt(e['f1_macro_val_mejor'])})"],
                ["Detención temprana", f"sí (paciencia {e['paciencia']})" if e["detenido_temprano"] else f"no (paciencia {e['paciencia']})"],
                ["Lote / tasa de aprendizaje / decaimiento de pesos", f"{e['lote']} / {e['lr']:g} / {e['peso_decaimiento']:g}"],
                ["Optimizador y calendario", "AdamW con calendario coseno"],
                ["Pérdida", "entropía cruzada ponderada por clase (w_c = N / (K·n_c)): "
                 + ", ".join(f"{c}={w:.3f}" for c, w in zip(d["clases"], e["pesos_clase"]))],
                ["Aumentos", "volteo horizontal y vertical, rotación de 90°, variación leve de color"],
                ["Semilla", e["semilla"]],
                ["Tiempo de entrenamiento", f"{e['segundos']:.1f} s"],
            ],
        ),
        "",
        "## Métricas de prueba (modelo de la mejor época)",
        "",
        f"- Exactitud: {fmt(pr['exactitud'])}",
        f"- F1 macro: {fmt(pr['f1_macro'])}",
        "",
        tabla_markdown(
            ["Clase", "Precisión", "Recall", "F1", "Soporte"],
            [[f["clase"], f["precision"], f["recall"], f["f1"], f["soporte"]] for f in pr["por_clase"]],
        ),
        "",
        "Matriz de confusión de prueba (filas: verdad; columnas: predicción):",
        "",
        tabla_markdown(["Verdad \\ Predicción"] + d["clases"], [[c] + fila for c, fila in zip(d["clases"], pr["matriz_confusion"])]),
        "",
        "## Archivos",
        "",
        "- `historial.csv` (pérdida, exactitud y F1 macro por época), `curvas.png`, `mejor_modelo.pt`, "
        "`metricas.json`, `matriz_confusion.png`.",
        "",
        "## Advertencias y limitaciones",
        "",
    ]
    L += [f"- {a}" for a in d["advertencias"]]
    L += [
        "- Resultado de una sola corrida con una sola partición y una semilla; la variación entre semillas no está medida.",
        "- La exactitud depende del balance de clases del conjunto de prueba; comparar modelos con el F1 macro.",
        "",
    ]
    return "\n".join(L)


# --------------------------------------------------------------------------- principal


def entrenar(args: argparse.Namespace) -> int:
    """Flujo completo de entrenamiento y evaluación."""
    fijar_semillas(args.semilla)
    dispositivo = elegir_dispositivo(args.dispositivo)
    datos = preparar_datos(args)
    for a in datos.advertencias:
        aviso(a)
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    n_clases = len(datos.clases)
    conteos = datos.conteos()
    carg_train = cargador(datos.particiones["train"], args.tam, args.lote, True, args.semilla, args.trabajadores)
    carg_val = cargador(datos.particiones["val"], args.tam, args.lote, False, args.semilla, args.trabajadores)
    carg_test = cargador(datos.particiones["test"], args.tam, args.lote, False, args.semilla, args.trabajadores)

    modelo = construir_modelo(args.modelo, n_clases, args.preentrenado, args.pesos_locales).to(dispositivo)
    pesos = pesos_por_clase([conteos["train"][c] for c in datos.clases])
    criterio = nn.CrossEntropyLoss(weight=torch.tensor(pesos, dtype=torch.float32, device=dispositivo))
    optimizador = torch.optim.AdamW(modelo.parameters(), lr=args.lr, weight_decay=args.peso_decaimiento)
    calendario = torch.optim.lr_scheduler.CosineAnnealingLR(optimizador, T_max=max(1, args.epocas))

    historial: List[Dict[str, Any]] = []
    mejor_f1, mejor_epoca, sin_mejora, detenido = -1.0, 0, 0, False
    ruta_modelo = salida / "mejor_modelo.pt"
    inicio = time.perf_counter()
    for epoca in range(1, args.epocas + 1):
        t0 = time.perf_counter()
        lr = optimizador.param_groups[0]["lr"]
        tr = correr_epoca(modelo, carg_train, criterio, dispositivo, n_clases, optimizador)
        va = correr_epoca(modelo, carg_val, criterio, dispositivo, n_clases)
        calendario.step()
        fila = {
            "epoca": epoca,
            "perdida_entrenamiento": tr["perdida"],
            "exactitud_entrenamiento": tr["exactitud"],
            "f1_macro_entrenamiento": tr["f1_macro"],
            "perdida_validacion": va["perdida"],
            "exactitud_validacion": va["exactitud"],
            "f1_macro_validacion": va["f1_macro"],
            "lr": lr,
            "segundos": time.perf_counter() - t0,
        }
        historial.append(fila)
        escribir_csv(salida / "historial.csv", historial, list(fila.keys()))
        print(
            f"Época {epoca}/{args.epocas}: pérdida {tr['perdida']:.4f}/{va['perdida']:.4f}, "
            f"F1 macro {tr['f1_macro']:.4f}/{va['f1_macro']:.4f} (entrenamiento/validación)",
            file=sys.stderr,
        )
        if va["f1_macro"] > mejor_f1 + 1e-12:
            mejor_f1, mejor_epoca, sin_mejora = va["f1_macro"], epoca, 0
            torch.save(
                {
                    "modelo": args.modelo,
                    "clases": datos.clases,
                    "tam": args.tam,
                    "preentrenado": args.preentrenado,
                    "pesos_locales": Path(args.pesos_locales).name if args.pesos_locales else None,
                    "biblioteca": "timm" if args.pesos_locales else "torchvision",
                    "normalizacion": {"media": MEDIA_IMAGENET, "desv": DESV_IMAGENET},
                    "epoca": epoca,
                    "f1_macro_validacion": va["f1_macro"],
                    "version_herramienta": __version__,
                    "estado": modelo.state_dict(),
                },
                ruta_modelo,
            )
        else:
            sin_mejora += 1
            if args.paciencia and sin_mejora >= args.paciencia:
                detenido = True
                print(f"Detención temprana: {sin_mejora} épocas sin mejorar el F1 macro de validación", file=sys.stderr)
                break
    segundos = time.perf_counter() - inicio

    punto = torch.load(ruta_modelo, map_location=dispositivo)
    modelo.load_state_dict(punto["estado"])
    te = correr_epoca(modelo, carg_test, criterio, dispositivo, n_clases)
    prf = prf_desde_matriz(te["matriz"], datos.clases)
    grafica_curvas(
        [{"epoca": h["epoca"], "perdida_entrenamiento": h["perdida_entrenamiento"], "perdida_validacion": h["perdida_validacion"],
          "f1_macro_entrenamiento": h["f1_macro_entrenamiento"], "f1_macro_validacion": h["f1_macro_validacion"]} for h in historial],
        mejor_epoca,
        salida / "curvas.png",
    )
    grafica_matriz(te["matriz"], datos.clases, salida / "matriz_confusion.png")
    info: Dict[str, Any] = {
        "herramienta": "entrenar_cnn_base.py",
        "version": __version__,
        "fecha": ahora_iso(),
        "nota": args.nota,
        "datos": {
            "raiz": str(datos.raiz.resolve()),
            "modo": datos.modo,
            "clases": datos.clases,
            "conteos": conteos,
            "advertencias": datos.advertencias,
        },
        "modelo": {
            "nombre": args.modelo,
            "preentrenado": args.preentrenado,
            "pesos_locales": Path(args.pesos_locales).name if args.pesos_locales else None,
            "biblioteca": "timm" if args.pesos_locales else "torchvision",
            "tam": args.tam,
            "parametros": int(sum(p.numel() for p in modelo.parameters())),
        },
        "entrenamiento": {
            "epocas_solicitadas": args.epocas,
            "epocas_ejecutadas": len(historial),
            "mejor_epoca": mejor_epoca,
            "f1_macro_val_mejor": mejor_f1,
            "detenido_temprano": detenido,
            "paciencia": args.paciencia,
            "lote": args.lote,
            "lr": args.lr,
            "peso_decaimiento": args.peso_decaimiento,
            "semilla": args.semilla,
            "semilla_particion": args.semilla if getattr(args, "semilla_particion", None) is None else args.semilla_particion,
            "dispositivo": dispositivo,
            "pesos_clase": pesos,
            "segundos": segundos,
            "torch": torch.__version__,
            "torchvision": torchvision.__version__,
        },
        "prueba": {
            "exactitud": te["exactitud"],
            "f1_macro": te["f1_macro"],
            "perdida": te["perdida"],
            "por_clase": prf,
            "matriz_confusion": te["matriz"].tolist(),
        },
    }
    escribir_json(salida / "metricas.json", info)
    (salida / "resumen.md").write_text(resumen_markdown(info), encoding="utf-8")
    print(
        f"Prueba: exactitud {te['exactitud']:.4f}, F1 macro {te['f1_macro']:.4f} "
        f"(mejor época {mejor_epoca} de {len(historial)}). Salida en {salida}"
    )
    return 0


def construir_parser() -> argparse.ArgumentParser:
    """Argumentos de línea de comandos."""
    activar_espanol()
    p = argparse.ArgumentParser(
        description="Entrena una CNN base (ResNet-18, MobileNetV3-Small o EfficientNet-B0) para clasificar teselas (actividad A10).",
        epilog="Ejemplo: python3 entrenar_cnn_base.py --datos teselas --modelo resnet18 --epocas 30 --salida resultados/cnn",
    )
    p.add_argument("--datos", required=True, help="carpeta con train/ val/ test/ (cada una con carpetas por clase) o con carpetas por clase")
    p.add_argument("--salida", required=True, help="carpeta de resultados")
    p.add_argument("--modelo", choices=MODELOS, default="resnet18", help="arquitectura (resnet18)")
    p.add_argument("--epocas", type=int, default=30, help="número máximo de épocas (30)")
    p.add_argument("--lote", type=int, default=32, help="tamaño de lote (32)")
    p.add_argument("--tam", type=int, default=224, help="lado de la imagen de entrada en px (224)")
    p.add_argument("--lr", type=float, default=1e-3, help="tasa de aprendizaje inicial de AdamW (0.001)")
    p.add_argument("--peso-decaimiento", type=float, default=0.01, help="decaimiento de pesos de AdamW (0.01)")
    p.add_argument("--preentrenado", action="store_true", help="usar pesos de ImageNet (requiere internet la primera vez)")
    p.add_argument("--pesos-locales", help="archivo .pth de pesos de ImageNet de timm para el modelo equivalente de timm (sin internet)")
    p.add_argument("--dispositivo", choices=("auto", "cpu", "cuda"), default="auto", help="auto, cpu o cuda (auto)")
    p.add_argument("--limite-por-clase", type=int, default=0, help="máximo de imágenes por clase en cada partición (0 = sin límite)")
    p.add_argument("--paciencia", type=int, default=10, help="épocas sin mejorar el F1 macro de validación antes de detener (10; 0 = nunca)")
    p.add_argument("--semilla", type=int, default=42, help="semilla aleatoria (42)")
    p.add_argument("--semilla-particion", type=int, default=None,
                   help="semilla solo para dividir train/val/test (por omisión, la de --semilla); "
                        "fíjela para repetir el entrenamiento con otras semillas sobre la misma partición")
    p.add_argument("--split", nargs=3, type=float, default=[70.0, 15.0, 15.0], metavar=("TRAIN", "VAL", "TEST"),
                   help="porcentajes si --datos no trae train/val/test (70 15 15)")
    p.add_argument("--grupo-regex", help="agrupar teselas por nombre para dividir sin fuga (p. ej. '^(.+)_t\\d+$')")
    p.add_argument("--clases", help="archivo con el orden de las clases (p. ej. clases_teselas.txt); por omisión, orden alfabético")
    p.add_argument("--trabajadores", type=int, default=0, help="procesos de carga de datos del DataLoader (0)")
    p.add_argument("--nota", help="texto que se escribe como primer renglón de resumen.md (p. ej. 'prueba de humo')")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Punto de entrada."""
    args = construir_parser().parse_args(argv)
    if torch is None:
        print("ERROR: se necesitan PyTorch y torchvision (pip install torch torchvision)", file=sys.stderr)
        return 2
    if abs(sum(args.split) - 100.0) > 0.01 or min(args.split) <= 0:
        print("ERROR: --split debe sumar 100 con los tres porcentajes mayores que 0", file=sys.stderr)
        return 2
    if args.epocas < 1 or args.lote < 1 or args.tam < 16:
        print("ERROR: --epocas y --lote deben ser >= 1 y --tam >= 16", file=sys.stderr)
        return 2
    if args.pesos_locales and args.preentrenado:
        print("ERROR: use --preentrenado (torchvision) o --pesos-locales (timm), no ambos", file=sys.stderr)
        return 2
    try:
        return entrenar(args)
    except (ErrorEntrenamiento, ValueError, FileNotFoundError, re.error) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
