"""Agente creador de contenido: escribe la pieza completa para redes y la guarda en la biblioteca.

Frontera con contenidos: el creador ESCRIBE (caption, variante, hashtags, guion por slide o escena y brief
visual en texto para la diseñadora gráfica); contenidos PLANIFICA (qué se publica y cuándo). El creador
no publica ni programa: propone `guardar_pieza`, y la pieza queda en la biblioteca hasta que contenidos
la programe.
"""
from __future__ import annotations

import re

from ..contracts import Operacion
from ..text import norm, tiene
from .base import AgenteBase, EntradaAgente
from .contenidos import HASHTAGS, pilar_de

FORMATO_POR_PILAR = {"proyectos": "carrusel", "tips": "reel", "proceso": "historia", "materiales": "foto"}
CTA = "Si estás pensando en renovar un ambiente, escribime por mensaje y lo vemos juntos."


def formato_pedido(t: str) -> str | None:
    for clave, formato in (("carrusel", "carrusel"), ("reel", "reel"), ("video", "reel"), ("historia", "historia"),
                           ("stories", "historia"), ("foto", "foto")):
        if tiene(t, clave):
            return formato
    return None


FORMATOS_RE = r"(?:guion|textos?|caption|copy|brief|post|posteo|carrusel|reel|video|historia|foto|pieza)"


def tema_pedido(texto: str) -> str | None:
    m = re.search(r"\bsobre\s+(.+?)(?:[.?!]|$)", texto, re.I) or \
        re.search(rf"\b(?:de|del)\s+(?!(?:un|una|el|la)\s+{FORMATOS_RE}\b){FORMATOS_RE}?\s*(?:de\s+)?(.+?)(?:[.?!]|$)", texto, re.I)
    if not m:
        return None
    tema = re.sub(r"^(?:la|el|los|las|un|una)\s+", "", m.group(1).strip(), flags=re.I)
    tema = re.sub(r"\s+para\s+(?:instagram|facebook|tiktok|redes).*$", "", tema, flags=re.I)
    return tema[:150] or None


def guion_de(formato: str, tema: str, obra: dict | None) -> list[dict]:
    lugar = obra["nombre"].split("—")[0].strip() if obra else tema
    if formato == "carrusel":
        pasos = [(f"{lugar}: así quedó", "Portada: la mejor foto del resultado, encuadre amplio y luz natural."),
                 ("El punto de partida", "Foto del antes o plano del espacio original."),
                 ("La idea", "Moodboard o detalle de materiales elegidos."),
                 ("El cambio clave", "Antes y después lado a lado del cambio más fuerte."),
                 ("Los detalles", "Primer plano de texturas: madera, lino, cerámica."),
                 ("¿Lo charlamos?", "Cierre con el logo sobre fondo arena y la invitación a escribir.")]
    elif formato == "reel":
        pasos = [(f"{tema.capitalize()}", "0-3 s: gancho, plano del resultado y texto grande en pantalla."),
                 ("El error más común", "3-10 s: ejemplo de lo que no conviene hacer."),
                 ("Cómo lo resolvemos", "10-22 s: el paso a paso con planos cortos del proceso."),
                 ("Guardalo para después", "22-30 s: resultado final y cierre con la invitación a escribir.")]
    elif formato == "historia":
        pasos = [(f"Hoy: {tema}", "Cuadro 1: foto del proceso con sticker de ubicación del estudio."),
                 ("¿Qué elegirías?", "Cuadro 2: dos opciones de material con sticker de encuesta."),
                 ("Así quedó", "Cuadro 3: resultado y sticker de pregunta para recibir consultas.")]
    else:
        return []
    return [{"orden": i, "texto_en_pantalla": t, "indicacion": ind} for i, (t, ind) in enumerate(pasos, 1)]


def caption_de(pilar: str, tema: str, obra: dict | None) -> tuple[str, str]:
    if obra:
        lugar = obra["nombre"].split("—")[0].strip()
        texto = (f"{lugar} ✨ Te cuento cómo lo pensamos: buscamos un espacio cálido y funcional, con materiales "
                 f"nobles y mucha luz natural. {obra.get('notas') or ''} Deslizá para ver el antes y el después. "
                 f"{CTA}")
        variante = f"{lugar}: del plano a un hogar cálido. Deslizá y contame cuál es tu foto favorita."
    elif pilar == "tips":
        texto = (f"Tip de interiorismo: {tema} 💡 Es de las consultas que más me hacen, así que te dejo los pasos "
                 f"que uso en cada proyecto. Guardalo para cuando lo necesites. {CTA}")
        variante = f"{tema.capitalize()}: te lo explico en 30 segundos. Guardalo para después."
    elif pilar == "materiales":
        texto = (f"Materiales que amo: {tema}. Aporta calidez, envejece con nobleza y combina con casi todo. "
                 f"¿Lo sumarías a tu casa? {CTA}")
        variante = f"{tema.capitalize()}: calidez que dura. ¿Lo sumarías?"
    else:
        texto = (f"Detrás de escena: {tema}. Así arranca cada proyecto, eligiendo con calma cada detalle. {CTA}")
        variante = f"Detrás de escena: {tema}."
    return re.sub(r"\s{2,}", " ", texto).strip(), variante


class AgenteCreador(AgenteBase):
    nombre = "creador"
    frontera = ("Tu dominio es ESCRIBIR piezas para redes del estudio: el caption completo, una variante más "
                "corta, los hashtags, el guion (slide por slide en un carrusel, escena por escena con tiempos en un "
                "reel, cuadro por cuadro en una historia) y un brief visual en TEXTO para la diseñadora gráfica. "
                "No generás imágenes, no programás ni publicás: eso lo hace el agente de contenidos. "
                "Antes de escribir consultá `pilares_contenido`, `estilo_visual` y, si la pieza es sobre una obra, "
                "`obras_publicables`: solo podés mostrar obras con permiso del cliente. Mirá `piezas_guardadas` "
                "para no repetir un tema reciente. Cerrá siempre proponiendo `guardar_pieza` con la pieza completa "
                "(va a la aprobación de la diseñadora). No inventes datos de la obra ni prometas precios o fechas. "
                "Reglas de la pieza: un carrusel lleva de 5 a 8 slides; un reel, de 4 a 6 escenas con sus segundos "
                "(0-3 s, 3-10 s...); una historia, de 3 a 5 cuadros. En redes NO firmes (la cuenta ya es del "
                "estudio) y usá un emoji como máximo en todo el caption. El brief visual nombra la paleta con sus "
                "colores, qué fotos o tomas hacen falta y el formato (1080x1350 en carrusel y foto, 1080x1920 en "
                "reel e historia).")

    def marca_breve(self) -> str:
        # el estilo visual va siempre en las instrucciones: el brief tiene que usar la paleta real de la marca
        return f"{self.deps.marca.body}\n\nESTILO VISUAL:\n{self.deps.marca.reference('estilo_visual.md')}"

    def local(self, e: EntradaAgente):
        t = norm(e.texto)
        if tiene(t, "que piezas", "piezas guardadas", "biblioteca", "que tengo escrito"):
            ps = self.tool("piezas_guardadas", limite=10).get("piezas", [])
            filas = [f"- {p['titulo']} ({p['estado']})" for p in ps]
            return self.resultado("Piezas en la biblioteca:\n" + ("\n".join(filas) or "- todavía no hay ninguna"))
        pilares = self.tool("pilares_contenido").get("pilares") or ["proyectos", "tips"]
        estilo = self.tool("estilo_visual").get("estilo", "")
        obras = self.tool("obras_publicables").get("obras", [])
        self.tool("piezas_guardadas", limite=5)

        obra = next((o for o in obras if any(f" {p} " in t for p in norm(o["nombre"]).split()
                                             if len(p) > 3 and p not in ("casa", "obra", "oficinas"))), None)
        pilar = "proyectos" if obra else pilar_de(t)
        if pilar not in pilares and pilares:
            pilar = pilares[0] if pilar == "proyectos" and not obra else pilar
        if pilar == "proyectos" and not obra:
            pilar = "tips"
        formato = formato_pedido(t) or FORMATO_POR_PILAR.get(pilar, "carrusel")
        tema = (obra["nombre"] if obra else None) or tema_pedido(e.texto) or "cómo pensar un ambiente cálido"
        texto, variante = caption_de(pilar, tema, obra)
        paleta = next((l.split(":", 1)[1].strip() for l in estilo.splitlines() if "Paleta" in l), "arena y terracota")
        brief = (f"{formato.capitalize()} para Instagram sobre {tema}. Paleta: {paleta}. Luz natural, encuadres "
                 "amplios y sin filtros saturados. Títulos en serif y textos en sans, como en las piezas del estudio.")
        args = {"red": "instagram", "formato": formato, "pilar": pilar, "tema": tema,
                "titulo": f"{formato.capitalize()} · {tema}"[:120], "texto": texto, "variante": variante,
                "hashtags": HASHTAGS, "guion": guion_de(formato, tema, obra), "brief_visual": brief,
                "obra_id": obra["id"] if obra else None}
        op = Operacion(tool="guardar_pieza", args=args, descripcion=f"Guardar la pieza «{args['titulo']}» en la biblioteca")
        accion = self.proponer(e, f"Pieza nueva: {args['titulo']}", [op],
                               "Escrita con el tono de la marca; no se publica: queda en la biblioteca para programarla.")
        guion = "\n".join(f"{b['orden']}. {b['texto_en_pantalla']} — {b['indicacion']}" for b in args["guion"])
        return self.resultado(f"Te escribí un {formato} sobre {tema}.\n\n{texto}\n\n"
                              + (f"Guion:\n{guion}\n\n" if guion else "")
                              + "Revisalo y, si te gusta, aprobalo para guardarlo en la biblioteca.", accion)
