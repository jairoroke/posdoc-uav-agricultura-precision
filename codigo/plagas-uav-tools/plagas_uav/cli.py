"""Textos de ``argparse`` en español (uso, opciones, ayuda y mensajes de error).

``argparse`` obtiene sus textos con ``gettext`` al momento de construir el parser y de
reportar errores; aquí se sustituyen esas funciones por una tabla de traducciones. Los
textos que no estén en la tabla se muestran en su idioma original.
"""

from __future__ import annotations

import argparse
from typing import Dict, Tuple

TRADUCCIONES: Dict[str, str] = {
    "usage: ": "uso: ",
    "options": "opciones",
    "optional arguments": "opciones",
    "positional arguments": "argumentos posicionales",
    "show this help message and exit": "muestra esta ayuda y termina",
    "%(prog)s: error: %(message)s\n": "%(prog)s: error: %(message)s\n",
    "%(prog)s: warning: %(message)s\n": "%(prog)s: advertencia: %(message)s\n",
    "the following arguments are required: %s": "faltan argumentos obligatorios: %s",
    "unrecognized arguments: %s": "argumentos no reconocidos: %s",
    "argument %(argument_name)s: %(message)s": "argumento %(argument_name)s: %(message)s",
    "invalid choice: %(value)r (choose from %(choices)s)": "opción inválida: %(value)r (elija entre %(choices)s)",
    "invalid %(type)s value: %(value)r": "valor inválido para %(type)s: %(value)r",
    "expected one argument": "se esperaba un valor",
    "expected at least one argument": "se esperaba al menos un valor",
    "expected at most one argument": "se esperaba a lo más un valor",
    "not allowed with argument %s": "no se permite junto con el argumento %s",
    "one of the arguments %s is required": "se requiere uno de los argumentos %s",
    "ambiguous option: %(option)s could match %(matches)s": "opción ambigua: %(option)s puede ser %(matches)s",
    "ignored explicit argument %r": "se ignoró el argumento explícito %r",
    " (default: %(default)s)": " (por omisión: %(default)s)",
    "%(heading)s:": "%(heading)s:",
}

TRADUCCIONES_PLURAL: Dict[Tuple[str, str], Tuple[str, str]] = {
    ("expected %s argument", "expected %s arguments"): ("se esperaba %s valor", "se esperaban %s valores"),
}


def _traducir(texto: str) -> str:
    return TRADUCCIONES.get(texto, texto)


def _traducir_plural(singular: str, plural: str, n: int) -> str:
    destino = TRADUCCIONES_PLURAL.get((singular, plural), (singular, plural))
    return destino[0] if n == 1 else destino[1]


def activar_espanol() -> None:
    """Hace que ``argparse`` muestre sus textos en español en este proceso."""
    argparse._ = _traducir  # type: ignore[attr-defined]
    argparse.ngettext = _traducir_plural  # type: ignore[attr-defined]
