#!/usr/bin/env python3
"""Trace ejecutivo: scrapea UN sitio público y estima sus envíos y facturación.

No busca leads y no escribe en ningún Sheet. Archivo generado: no lo edites a mano.
"""

from __future__ import annotations

import argparse

import csv

import gzip

import importlib.util

import json

import logging

import os

import random

import re

import statistics

import subprocess

import sys

import threading

import time

import unicodedata

import urllib.error

import urllib.parse

import urllib.request

from collections import Counter

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from datetime import datetime, timezone

from functools import lru_cache

from html import unescape

from pathlib import Path

from types import SimpleNamespace

from datetime import datetime

SCRIPT_DIR = Path(__file__).resolve().parent

MXN_POR_USD = 20.0

HEADER = [
    "Razon social_nombre_comercial", "Dominio", "Ecommerce", "Categoria", "Correo",
    "Correos_adicionales", "Telefono_Whatsapp", "Telefonos_adicionales",
    "Estado", "Direccion_completa", "Facebook", "Instagram", "Tiktok",
    "Url", "Señales_ecommerce", "Dork_utilizado", "SEO_título",
    "Snippet", "Fecha_scrap", "Paqueterias", "Tipo_servicio",
    "Dias_de_entrega", "Precio_envio", "Usa_integrador",
    "Tecnologias", "Analalitica_pixeles", "Pasarelas_pago",
    "Sitemap_productos", "Productos_muestra", "Precio_promedio_mxn",
    "Precio_mediano_mxn", "Pct_en_stock", "Reseñas_total_muestra",
    "Productos_destacados", "Envio_gratis_desde_mxn", "Estructura_json_ventas",
    "Moneda", "Productos_total", "Nivel_chrome_mx", "Seguidores_instagram", "Seguidores_facebook",
    "Seguidores_tiktok", "Quejas_clientes", "Notas_scrap", "Puntaje_skydropx", "Envia_productos",
    "Categoria_producto", "Canal_venta", "Pais_operacion",
]

TLD_PAIS = {".es": "España", ".ar": "Argentina", ".cl": "Chile", ".pe": "Perú", ".ec": "Ecuador", ".uy": "Uruguay",
            ".ve": "Venezuela", ".gt": "Guatemala", ".br": "Brasil", ".com.co": "Colombia", ".pa": "Panamá",
            ".cr": "Costa Rica", ".do": "República Dominicana", ".bo": "Bolivia", ".py": "Paraguay", ".hn": "Honduras",
            ".sv": "El Salvador", ".ni": "Nicaragua", ".us": "Estados Unidos", ".pt": "Portugal", ".fr": "Francia",
            ".it": "Italia", ".de": "Alemania", ".uk": "Reino Unido", ".ca": "Canadá", ".cn": "China", ".hk": "Hong Kong"}

SKYDROPX_SIGNALS = [
    (("envios", "envio"), 3),
    (("envios a todo mexico", "envio a todo mexico", "a toda la republica", "envios nacionales",
      "a todo el pais", "cobertura nacional"), 3),
    (("estafeta", "dhl", "fedex", "redpack", "paquetexpress", "99 minutos"), 3),
    (("guia de rastreo", "numero de guia", "rastrea tu pedido", "rastrear pedido"), 3),
    (("tienda en linea", "tienda online"), 3),
    (("agregar al carrito", "anadir al carrito"), 3),
    (("carrito",), 2),
    (("checkout",), 2),
    (("shopify",), 2),
    (("woocommerce",), 2),
    (("tienda nube", "tiendanube"), 2),
    (("prestashop", "magento", "vtex"), 2),
    (("mayoreo",), 2),
    (("compra en linea", "comprar ahora", "compra ahora"), 2),
    (("entrega a domicilio",), 2),
    (("centro de distribucion", "sucursales"), 2),
    (("distribuidor",), 1),
    (("whatsapp",), 1),
    (("cotiza",), 1),
    (("pedidos", "pedido"), 1),
    (("mercado pago",), 1),
    (("oxxo",), 1),
    (("meses sin intereses",), 1),
]

NICHOS = {
    "ropa": (1, "ropa, boutique, ropa para mujer, vestidos, playeras, ropa para hombre, moda mexicana, blusas, sudaderas, chamarras, moda, pantalones, jeans, camisas, guayaberas, faldas, conjuntos, outfits, prendas, streetwear, ropa vaquera, fashion"),
    "calzado": (1, "calzado, zapatos, tenis, botas, zapatería, sandalias, huaraches, sneakers, zapatos de piel, botas vaqueras, botines, tacones, mocasines, zapatillas, calzado de seguridad, flats, pantuflas"),
    "ropa_deportiva": (1, "ropa deportiva, leggings, activewear, ropa de gym, conjuntos deportivos, tops deportivos, ropa fitness, ropa de yoga, shorts deportivos, ropa de ciclismo, licras, sportswear, gymshark, playeras deportivas, running"),
    "joyeria": (1, "joyería, aretes, collares, anillos, pulseras, bisutería, joyería de plata, plata 925, joyería artesanal, dijes, accesorios de moda, cadenas de oro, chapa de oro, piedras naturales, anillos de compromiso"),
    "belleza": (1, "maquillaje, skincare, cosméticos, cuidado de la piel, cosmética natural, productos de belleza, labiales, protector solar, k-beauty, brochas de maquillaje, belleza, sérum, mascarilla facial, delineador, ácido hialurónico, rubor, cremas faciales"),
    "suplementos": (1, "suplementos alimenticios, proteína, creatina, colágeno, vitaminas, suplementos deportivos, pre entreno, proteína vegana, nutrición deportiva, omega 3, suplementos, whey protein, aminoácidos, multivitamínico, quemador de grasa, probióticos"),
    "deportes": (1, "artículos deportivos, equipo deportivo, guantes de box, tenis deportivos, mancuernas, raquetas de padel, artículos de futbol, tapete de yoga, equipo de natación, pesas, balones, bandas de resistencia, tienda deportiva, padel, kettlebell, rodilleras, deportes"),
    "mascotas": (1, "accesorios para mascotas, alimento para mascotas, ropa para perros, pet shop, juguetes para perros, croquetas, camas para perros, tienda de mascotas, arena para gatos, acuarios, mascotas, perros, gatos, collares para perros, premios para perros"),
    "packaging_empaques": (1, "empaques, cajas de cartón, cajas para envíos, bolsas kraft, material de empaque, cajas personalizadas, sobres acolchados, etiquetas personalizadas, bolsas de papel, empaques biodegradables, embalaje, packaging, plástico burbuja, cinta adhesiva, stretch film"),
    "lenceria": (2, "lencería, pijamas, ropa interior, brasieres, bralette, corsets, fajas colombianas, boxers, batas de dormir, trajes de baño, ropa íntima, bikinis, calcetines, fajas, loungewear"),
    "ropa_tallas_grandes": (2, "tallas grandes, ropa plus size, vestidos tallas grandes, ropa curvy, tallas extra, blusas tallas grandes, plus size, curvy, tallas especiales"),
    "bolsos_accesorios": (2, "bolsas para dama, carteras, bolsas de piel, mochilas, marroquinería, cinturones de piel, tote bag, bolsos, bolsas artesanales, artículos de piel, monederos, crossbody, billeteras, cinturones"),
    "grooming_masculino": (2, "productos para barba, aceite para barba, cuidado masculino, barber shop productos, pomada para cabello, navajas de afeitar, artículos para barbería, kit de barba, grooming, barba, after shave, barbería"),
    "cabello": (2, "extensiones de cabello, pelucas, productos para el cabello, shampoo, tratamiento capilar, keratina, tintes para cabello, cuidado capilar, planchas para cabello, rizos, acondicionador, secadoras de cabello"),
    "unas_pestanas": (2, "productos para uñas, gel para uñas, acrílico para uñas, pestañas postizas, extensiones de pestañas, uñas, esmalte, lámpara para uñas, nail art, press on nails, pestañas, polygel, nail supply"),
    "perfumeria": (2, "perfumes, perfumes árabes, fragancias, perfumería, decants de perfume, perfumes originales, perfumes de nicho, body mist, aromas para el hogar, lociones, colonia para hombre, eau de parfum"),
    "alimentos": (2, "productos gourmet, dulces mexicanos, chocolate artesanal, botanas, salsas artesanales, miel de abeja, snacks saludables, mole, granola, alimentos orgánicos, gourmet, chamoy, especias, mermeladas, productos sin gluten, keto, abarrotes"),
    "cafe_te": (2, "café de especialidad, café en grano, café mexicano, té artesanal, matcha, café de Chiapas, café orgánico, cafeteras, café de Veracruz, infusiones, café molido, cold brew, tostadores de café, tisanas, cafetería"),
    "reposteria": (2, "artículos para repostería, moldes para pastel, insumos para repostería, galletas decoradas, pasteles personalizados, postres a domicilio, fondant, chocolate para repostería, repostería, utensilios de repostería, cupcakes, pastelería, sprinkles"),
    "hogar": (2, "decoración para el hogar, velas aromáticas, artículos para el hogar, muebles, cuadros decorativos, utensilios de cocina, muebles de madera, espejos decorativos, difusores de aromas, organizadores, decoración, home decor, floreros, hogar, vajillas, sartenes, colchones"),
    "tecnologia": (2, "accesorios para celular, fundas para celular, audífonos, gadgets, accesorios para laptop, bocinas bluetooth, cargadores, electrónica, smartwatch, power bank, laptops, computadoras, celulares, tecnología, componentes electrónicos, impresoras 3d, tablets"),
    "gaming": (2, "accesorios gamer, sillas gamer, teclado mecánico, consolas, videojuegos, pc gamer, mouse gamer, audífonos gamer, tarjetas de video, gamer, gaming, nintendo switch, playstation, xbox"),
    "bebe_infantil": (2, "artículos para bebé, ropa de bebé, carriolas, juguetes montessori, pañales de tela, portabebés, regalos para recién nacido, cunas, maternidad, pañaleras, bebé, recién nacido, baberos, lactancia, baby shower"),
    "outdoor_camping": (2, "artículos para acampar, equipo de campismo, casas de campaña, mochilas de senderismo, botas de montaña, equipo de pesca, equipo de escalada, kayak, navajas, sleeping bag, camping, senderismo, hiking, montañismo, pesca, cacería, ropa táctica"),
    "automotriz": (2, "accesorios para auto, refacciones, autopartes, accesorios para camioneta, llantas, audio para auto, productos de detailing, refacciones para moto, cascos para moto, accesorios para moto, rines, motocicletas, luces led para auto, tapetes para auto, car audio, lubricantes"),
    "uniformes": (2, "uniformes, uniformes médicos, uniformes escolares, ropa de trabajo, uniformes industriales, equipo de protección personal, playeras corporativas, filipinas, ropa industrial, chalecos de seguridad, scrubs, overoles, mandiles, guantes industriales"),
    "impresion_merch": (2, "playeras personalizadas, tazas personalizadas, regalos personalizados, artículos promocionales, gorras personalizadas, sublimación, stickers personalizados, serigrafía, termos personalizados, bordados personalizados, llaveros personalizados, merch, dtf, vinil textil, promocionales"),
    "bodas_eventos": (2, "artículos para fiestas, recuerdos para boda, invitaciones de boda, globos, vestidos de novia, decoración para fiestas, mesa de dulces, piñatas, vestidos de xv años, recuerdos para baby shower, bodas, xv años, bautizo, velas para pastel"),
    "artesanias_mexicanas": (2, "artesanías mexicanas, talavera, alebrijes, textiles artesanales, rebozos, arte huichol, barro negro, blusas bordadas, plata de Taxco, cerámica artesanal, artesanías, hecho a mano en México, huipil, sarapes, arte popular, sombreros artesanales"),
    "cajas_suscripcion": (2, "caja de suscripción, cajas de regalo, regalos a domicilio, canastas de regalo, box mensual, desayunos sorpresa, mystery box, regalos corporativos, suscripción mensual, caja sorpresa, gift box, arcones navideños"),
    "ropa_vintage": (3, "ropa vintage, ropa de segunda mano, ropa americana, pacas de ropa, tienda vintage, bazar de ropa, thrift, ropa usada, preloved, moda circular, ropa de paca, retro"),
    "relojes": (3, "relojes, relojes para hombre, relojes para mujer, relojes automáticos, correas para reloj, relojes originales, relojería, reloj inteligente, cronógrafo, relojes casio"),
    "gorras_headwear": (3, "gorras, sombreros, gorras originales, sombreros vaqueros, texanas, gorras new era, snapback, sombreros de palma, boinas, beanies, tejanas, bucket hat"),
    "lentes_optica": (3, "lentes de sol, óptica en línea, armazones, lentes de contacto, lentes graduados, lentes polarizados, gafas de sol, lentes deportivos, lentes oftálmicos, óptica, goggles"),
    "salud_natural": (3, "productos naturales, tienda naturista, aceites esenciales, herbolaria, productos orgánicos, plantas medicinales, remedios naturales, homeopatía, aromaterapia, moringa, naturista, cúrcuma, propóleo"),
    "salud_medico": (3, "equipo médico, material de curación, sillas de ruedas, productos ortopédicos, farmacia en línea, instrumental médico, medias de compresión, material dental, oxímetro, artículos médicos, ortopedia, farmacia, insumos médicos, depósito dental, dermatológicos"),
    "charcuteria": (3, "quesos artesanales, charcutería, cortes de carne, canastas gourmet, embutidos, carnes a domicilio, jamón serrano, tabla de quesos, quesos, cecina, machaca, mariscos a domicilio"),
    "licores": (3, "mezcal artesanal, tequila, vinos, cerveza artesanal, vinos y licores, mezcal, vino mexicano, sotol, licores artesanales, tienda de vinos, raicilla, coctelería, whisky, destilados, vinoteca"),
    "textiles_hogar": (3, "cobijas, sábanas, edredones, cortinas, toallas, tapetes, blancos para el hogar, cojines, alfombras, manteles, colchas, fundas de almohada, almohadas, ropa de cama, persianas"),
    "iluminacion": (3, "lámparas, iluminación led, lámparas decorativas, letreros neón, focos led, luminarias, lámparas de techo, tiras led, lámparas solares, candiles, reflectores led, iluminación"),
    "limpieza_hogar": (3, "productos de limpieza, jabones artesanales, limpieza ecológica, productos biodegradables, detergente, jabón natural, desinfectantes, artículos de limpieza, zero waste, aromatizantes, químicos de limpieza, jarcería, shampoo sólido"),
    "plantas": (3, "plantas de interior, suculentas, vivero en línea, macetas, semillas, flores a domicilio, jardinería, cactus, sustrato para plantas, arreglos florales, plantas, florería, fertilizantes, bonsái, hidroponia, rosas preservadas, orquídeas"),
    "fotografia": (3, "equipo fotográfico, cámaras fotográficas, accesorios para cámara, lentes para cámara, iluminación para fotografía, drones, trípodes, cámaras instantáneas, aros de luz, rollos fotográficos, fotografía, cámaras de acción, gimbal"),
    "juguetes": (3, "juguetes, juguetes didácticos, figuras de colección, juegos de mesa, peluches, funko pop, rompecabezas, hot wheels, lego, juguetes de madera, jugueterías, coleccionables, muñecas, cartas pokemon, modelos a escala"),
    "moda_infantil": (3, "ropa para niños, ropa para niña, ropa infantil, vestidos para niña, zapatos para niños, pijamas para niños, boutique infantil, calzado infantil, disfraces para niños, moda infantil, ropones, moños para niña"),
    "papeleria_arte": (3, "papelería creativa, material para manualidades, stickers, agendas, libretas, estambres, washi tape, pinturas acrílicas, scrapbook, material de arte, planners, papelería bonita, manualidades, plumones, acuarelas, resina epóxica, kawaii, mercería, telas, hilos, bordado, crochet"),
    "libros": (3, "librería en línea, libros, libros usados, libros infantiles, cómics, novelas, editorial independiente, libros de texto, libros cristianos, libros de tarot, librería, editorial, novela gráfica"),
    "musica": (3, "instrumentos musicales, guitarras, vinilos, discos de vinil, equipo de audio, micrófonos, cuerdas para guitarra, teclados musicales, equipo para dj, accesorios para guitarra, baterías musicales, amplificadores, tienda de música, acordeones"),
    "anime_manga": (3, "artículos de anime, figuras de anime, manga, ropa de anime, cosplay, sanrio, peluches de anime, tienda otaku, mangas en español, kpop, anime, otaku, álbumes kpop, hello kitty, photocards"),
    "bicicletas": (3, "bicicletas, accesorios para bicicleta, refacciones para bicicleta, bicicletas de montaña, scooter eléctrico, bicicletas eléctricas, patinetas, cascos para ciclismo, bicicletas de ruta, patines, ciclismo, skateboard, longboard, patín eléctrico"),
    "accesorios_viaje": (3, "maletas, mochilas de viaje, equipaje, accesorios de viaje, maletas de mano, organizadores de maleta, termos, almohada de viaje, backpacks, portapasaporte, petacas"),
    "ferreteria": (3, "herramientas, ferretería en línea, herramienta eléctrica, material eléctrico, taladros, herramientas para soldar, plomería, tornillería, cerraduras, pinturas e impermeabilizantes, ferretería, soldadura, bombas de agua, paneles solares, compresores, impermeabilizante"),
    "papeleria_corporativa": (3, "artículos de oficina, papelería en línea, útiles escolares, material didáctico, mochilas escolares, tóner y cartuchos, papelería mayoreo, sillas de oficina, hojas blancas, sellos de goma, papelería, muebles de oficina, mobiliario escolar, pizarrones"),
    "erotismo": (3, "sex shop, juguetes para adultos, lencería erótica, lubricantes íntimos, bienestar sexual, sexshop en línea, juguetes sexuales, vibradores, condones, disfraces sexys, sex toys"),
    "cbd_cristales": (4, "cristales y cuarzos, cuarzos, aceite de cbd, cbd, inciensos, palo santo, gomitas cbd, amatista, vaporizadores, smoke shop, selenita, chakras, minerales de colección, bongs"),
    "disfraces": (4, "disfraces, disfraces de halloween, máscaras, pelucas para disfraz, disfraces para adultos, accesorios para disfraces, maquillaje de halloween, trajes típicos, halloween, día de muertos, catrina, botargas"),
    "articulos_religiosos": (4, "artículos religiosos, rosarios, imágenes religiosas, velas rituales, tienda esotérica, cartas de tarot, amuletos, medallas religiosas, esculturas religiosas, veladoras, escapularios, biblias, santería, esotérico, crucifijos"),
    "tattoo_piercing": (4, "insumos para tatuaje, piercings, máquinas para tatuar, tintas para tatuaje, joyería para piercing, agujas para tatuar, tatuajes temporales, tattoo supply, henna, tatuajes, piercing, expansores"),
}

ALIAS_NICHO = {
    "salud": "suplementos", "adultos": "erotismo", "papeleria": "papeleria_corporativa",
    "merceria": "papeleria_arte", "personalizado": "impresion_merch", "d2c": "cajas_suscripcion",
    "ropa fitness": "ropa_deportiva", "grooming": "grooming_masculino", "bebes": "bebe_infantil",
    "ninos": "moda_infantil", "empaques": "packaging_empaques", "cosmeticos": "belleza",
    "accesorios": "bolsos_accesorios", "vinos": "licores", "artesanias": "artesanias_mexicanas",
    "fiestas": "bodas_eventos", "autos": "automotriz", "muebles": "hogar",
    "suministros profesionales": "uniformes", "camping": "outdoor_camping",
}

def normalize(value: str) -> str:
    d = unicodedata.normalize("NFKD", value or "")
    return "".join(c for c in d if not unicodedata.combining(c)).lower()

def hostname_of(url: str) -> str:
    host = urllib.parse.urlparse(url if "://" in url else f"https://{url}").hostname or ""
    return re.sub(r"^www\.", "", host.lower())

def marca_de(host: str) -> str:
    """todouniformes.com.mx y todouniformes.mx son la misma empresa."""
    return re.sub(r"\.(?:com\.mx|org\.mx|net\.mx|mx|com|net|shop|store|online|co)$", "",
                  re.sub(r"^www\d?\.", "", host))

def score_skydropx(title: str, snippet: str, url: str) -> tuple[int, str]:
    text = normalize(f"{title} {snippet} {url}")
    hits: list[str] = []
    score = 0
    for forms, points in SKYDROPX_SIGNALS:
        # "agregar al carrito" ya incluye "carrito": no sumar dos veces.
        if forms == ("carrito",) and any("al carrito" in h for h in hits):
            continue
        matched = next((f for f in forms if _has_marker(text, f)), None)
        if matched:
            hits.append(matched)
            score += points
    return score, ", ".join(hits)

def terminos(nicho: str) -> list[str]:
    return [t.strip() for t in NICHOS[nicho][1].split(",")]

def _termino_re(termino: str) -> re.Pattern:
    """Término como palabra completa, en singular o plural: 'vestidos' halla 'vestido'."""
    palabras = [re.escape(re.sub(r"(?:es|s)$", "", p)) + r"(?:e|es|s)?" if len(p) > 4 else re.escape(p)
                for p in normalize(termino).split()]
    return re.compile(r"(?<![a-z0-9])" + r"\s+".join(palabras) + r"(?![a-z0-9])")

def resolver_nicho(category: str) -> str:
    """Nicho de NICHOS para lo que escriba el usuario; '' si no está en el catálogo."""
    cat = " ".join(normalize(category).replace("_", " ").split())
    if not cat:
        return ""
    for nicho in NICHOS:
        if cat == nicho.replace("_", " "):
            return nicho
    if cat in ALIAS_NICHO:
        return ALIAS_NICHO[cat]
    return next((n for n in NICHOS for t in terminos(n) if _termino_re(t).fullmatch(cat)), "")

def inferir_nicho(titulo: str, cuerpo: str = "", host: str = "") -> str:
    """Nicho con más menciones (hasta 3 por término). El título y el dominio pesan el triple
    y una frase el doble que una palabra suelta; con un solo indicio débil devuelve ''."""
    titulo, cuerpo = normalize(titulo), normalize(cuerpo)
    marca = re.sub(r"[^a-z]", "", normalize(host.split(".")[0]))
    puntos = {}
    for nicho in NICHOS:
        total = menciones = 0
        for t in terminos(nicho):
            veces = len(_termino_re(t).findall(cuerpo))
            menciones += veces
            peso = 2 if " " in t else 1
            pegado = re.sub(r"[^a-z]", "", normalize(t)).rstrip("s")
            if _termino_re(t).search(titulo) or (len(pegado) >= 5 and pegado in marca):
                total += 3 * peso
            else:
                total += peso * min(veces, 3)
        puntos[nicho] = (total, menciones)
    mejor = max(puntos, key=puntos.get)  # en empate gana el de mayor prioridad
    return mejor if puntos[mejor][0] >= 2 else ""

CATEGORIA_POR_NICHO = {
    **dict.fromkeys(("ropa", "calzado", "ropa_deportiva", "lenceria", "ropa_tallas_grandes", "bolsos_accesorios",
                     "ropa_vintage", "gorras_headwear", "uniformes", "moda_infantil"), "Ropa, Bolsas y Calzado"),
    **dict.fromkeys(("joyeria", "relojes"), "Joyas y Relojes"),
    **dict.fromkeys(("belleza", "grooming_masculino", "cabello", "unas_pestanas", "perfumeria", "tattoo_piercing"),
                    "Belleza y Cuidado Personal"),
    **dict.fromkeys(("suplementos", "salud_natural", "salud_medico", "lentes_optica"), "Salud y Equipamiento Médico"),
    **dict.fromkeys(("deportes", "outdoor_camping", "bicicletas"), "Deportes y Fitness"),
    **dict.fromkeys(("alimentos", "cafe_te", "licores"), "Alimentos y Bebidas"),
    **dict.fromkeys(("hogar", "textiles_hogar", "iluminacion", "limpieza_hogar", "plantas", "reposteria"),
                    "Hogar, Muebles y Jardín"),
    **dict.fromkeys(("bodas_eventos", "disfraces"), "Recuerdos, cotillón y fiestas"),
    **dict.fromkeys(("juguetes", "anime_manga"), "Juegos y Juguetes"),
    **dict.fromkeys(("papeleria_arte", "papeleria_corporativa"), "Arte, Papelería y Mercería"),
    **dict.fromkeys(("articulos_religiosos", "cbd_cristales"), "Elementos religiosos y ceremoniales"),
    "mascotas": "Animales y Mascotas", "packaging_empaques": "Industrias y Oficinas",
    "charcuteria": "Alimentos perecederos", "tecnologia": "Electrónica, Audio y Video",
    "gaming": "Consolas y Videojuegos", "bebe_infantil": "Bebés", "automotriz": "Accesorios para Vehículos",
    "impresion_merch": "Publicidad / Imprenta / Litografía", "artesanias_mexicanas": "Artesanías y Manualidades",
    "cajas_suscripcion": "Otras Categorías", "fotografia": "Cámaras y Accesorios",
    "libros": "Libros, Revistas y Comics", "musica": "Instrumentos Musicales",
    "accesorios_viaje": "Maletas y bolsos de viaje", "ferreteria": "Ferretería", "erotismo": "Adultos",
}

CATEGORIA_POR_PALABRAS = [(c, re.compile(r"(?<![a-z])(?:" + r + ")")) for c, r in (
    ("Agro", r"agricola|agroquimic|fertilizante|semillas para siembra|ganader|riego por goteo|forraje|tractor"),
    ("Antigüedades y Colecciones", r"antiguedades|numismatic|monedas antiguas|filatel|articulos de coleccion"),
    ("Celulares y Telefonía", r"celulares|smartphone|iphone|fundas? para (?:celular|iphone)|telefonia"),
    ("Computación", r"computadoras?|laptops?|impresoras?|monitores|tarjetas? de video|discos? duros?|memorias? ram|toner"),
    ("Electrodomésticos", r"electrodomestic|refrigerador|lavadoras?|licuadoras?|microondas|freidoras? de aire|aires? acondicionado"),
    ("Herramientas y Construcción", r"materiales? de construccion|cemento|azulejos?|tablaroca|impermeabilizante|varillas?"),
    ("Música, Películas y Series", r"vinilos?|discos? de vinil|blu ?ray|dvds?|peliculas"),
    ("Autos, Motos y Otros", r"venta de (?:autos|motos|motocicletas)|motocicletas (?:nuevas|seminuevas)|cuatrimotos"),
    ("Alimentos perecederos", r"cortes? de carne|mariscos|pescados? fresco|carnes? a domicilio|frutas y verduras|pasteles? a domicilio"),
    ("Animales vivos, muertos o disecados", r"animales vivos|venta de (?:cachorros|aves|peces|reptiles)|taxidermia|disecad"),
    ("Armas, municiones y líquidos corrosivos o sustancias venenosas", r"armas de fuego|municiones|acido muriatico|plaguicidas?"),
    ("Materiales explosivos inflamables o peligrosos", r"pirotecnia|fuegos artificiales|materiales? peligrosos"),
)]

def categoria_producto(nicho: str, titulo: str, cuerpo: str = "") -> str:
    """Categoría de HubSpot: la del nicho, salvo que el título o el texto digan una más precisa.
    Las palabras en el título pesan el triple; '' si no hay indicio (Muse o el ejecutivo la eligen)."""
    titulo, cuerpo = normalize(titulo), normalize(cuerpo)
    puntos = {c: 3 * len(r.findall(titulo)) + min(len(r.findall(cuerpo)), 3) for c, r in CATEGORIA_POR_PALABRAS}
    mejor = max(puntos, key=puntos.get)
    del_nicho = CATEGORIA_POR_NICHO.get(nicho, "")
    # Una restringida o una más precisa gana al nicho si tiene al menos tantos indicios como él.
    if puntos[mejor] >= 3 or (puntos[mejor] >= 2 and not del_nicho):
        return mejor
    return del_nicho

MX_STATES = [
    "Aguascalientes", "Baja California Sur", "Baja California", "Campeche",
    "Chiapas", "Chihuahua", "Ciudad de México", "CDMX", "Coahuila", "Colima",
    "Durango", "Estado de México", "Guanajuato", "Guerrero", "Hidalgo",
    "Jalisco", "Michoacán", "Morelos", "Nayarit", "Nuevo León", "Oaxaca",
    "Puebla", "Querétaro", "Quintana Roo", "San Luis Potosí", "Sinaloa",
    "Sonora", "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán",
    "Zacatecas",
]

BLOCK_TITLES = ("access restricted", "access denied", "just a moment",
                "attention required", "un momento", "captcha")

def _python_con(modulo: str) -> str:
    """Intérprete que tiene `modulo`: el actual o el venv de Muse; '' si ninguno."""
    if importlib.util.find_spec(modulo):
        return sys.executable
    venv_python = Path.home() / "workspace/lead-dorks/.venv-playwright/bin/python"
    return str(venv_python) if venv_python.exists() else ""

NAVEGADORES = threading.BoundedSemaphore(2)

def _run_fetch_code(modulo: str, code: str, url: str, timeout: int) -> str:
    python = _python_con(modulo)
    if not python:
        return ""
    try:
        with NAVEGADORES:
                out = subprocess.run([python, "-c", code, url], capture_output=True,
                                 text=True, encoding="utf-8", errors="ignore", timeout=timeout,
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return out.stdout if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""

def _fetch_html_scrapling(url: str) -> str:
    """Fetch con Scrapling (Fetcher): TLS de navegador real, menos bloqueos."""
    try:
        from scrapling.fetchers import Fetcher
    except ImportError:
        return _run_fetch_code(
            "scrapling",
            "import sys\n"
            "from scrapling.fetchers import Fetcher\n"
            "page = Fetcher.get(sys.argv[1], timeout=30, follow_redirects=True)\n"
            "print(page.html_content if page.status < 400 else '')\n", url, 90)
    logging.getLogger("scrapling").setLevel(logging.CRITICAL)
    try:
        page = Fetcher.get(url, timeout=30, follow_redirects=True)
        return (page.html_content or "") if page.status < 400 else ""
    except Exception:
        return ""

def _fetch_html_playwright(url: str) -> str:
    """Respaldo con navegador real cuando la home no responde al fetch simple.

    Va en otro proceso: el backend de Google ya tiene abierto un Playwright
    síncrono y no se puede abrir otro dentro del mismo.
    """
    return _run_fetch_code(
        "playwright",
        "import os,sys\n"
        "from playwright.sync_api import sync_playwright\n"
        "with sync_playwright() as pw:\n"
        " b=pw.chromium.launch(headless=True)\n"
        " kw={'locale':'es-MX'}\n"
        " p=os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')\n"
        " kw.update({'proxy':{'server':p}} if p else {})\n"
        " c=b.new_context(**kw); pg=c.new_page()\n"
        " r=pg.goto(sys.argv[1],wait_until='domcontentloaded',timeout=45000)\n"
        " pg.wait_for_timeout(2500)\n"
        " print(pg.content() if r and r.status < 400 else '')\n", url, 120)

def _fetch_raw(url: str, limit: int = 20_000_000) -> SimpleNamespace:
    """GET de cualquier tipo (HTML, JSON, XML, texto). status 0 = sin respuesta."""
    resp = SimpleNamespace(status=0, url=url, text="", headers={}, ctype="", error="")
    for intento in range(2):
        try:
            # quote: hay sitemaps y enlaces con acentos sin codificar
            req = urllib.request.Request(urllib.parse.quote(url, safe="%/:=&?~#+!$,;'@()*[]"), headers={
                "User-Agent": "Mozilla/5.0 (compatible; AgenteFenix/1.0; leads publicos)",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "es-MX,es;q=0.9",
            })
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read(limit)
                if raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                resp.status, resp.url, resp.headers = r.status, r.geturl(), r.headers
                resp.ctype = r.headers.get_content_type()
                resp.text = raw.decode(r.headers.get_content_charset() or "utf-8", errors="ignore")
                return resp
        except urllib.error.HTTPError as exc:
            resp.status, resp.url, resp.headers = exc.code, exc.geturl() or url, exc.headers
            resp.error = f"HTTP {exc.code}"
            if exc.code not in (429, 500, 502, 503, 504):
                return resp
        except Exception as exc:  # DNS, TLS, timeout, respuesta cortada
            resp.error = str(getattr(exc, "reason", exc)) or type(exc).__name__
        if not intento:
            time.sleep(4 if resp.status == 429 else 1)
    return resp

def _title_of(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S | re.I)
    return " ".join(unescape(m.group(1)).split()) if m else ""

def _is_block_page(html: str) -> bool:
    title = normalize(_title_of(html))
    return any(title.startswith(b) for b in BLOCK_TITLES)

def _fetch_page(url: str, resp: SimpleNamespace | None = None) -> str:
    """HTML de una página; Scrapling solo si el fetch simple no la obtuvo."""
    resp = resp or _fetch_raw(url)
    if resp.status in (404, 410):
        return ""
    if resp.status == 200:
        if "html" not in resp.ctype:
            return ""
        if resp.text.strip() and not _is_block_page(resp.text):
            return resp.text
    html = _fetch_html_scrapling(url)
    return "" if _is_block_page(html) else html

def _fetch_text(url: str) -> str:
    """Texto crudo de robots.txt, sitemaps y endpoints JSON."""
    resp = _fetch_raw(url)
    if resp.status == 200 and not _is_block_page(resp.text):
        return resp.text
    if resp.status in (404, 410):
        return ""
    return _fetch_html_scrapling(url)

def _fetch_json(url: str):
    text = _fetch_text(url)
    # Scrapling envuelve el JSON en <html><body>...</body></html>
    if text.lstrip().startswith("<"):
        m = re.search(r"[\[{].*[\]}]", text, re.S)
        text = unescape(m.group(0)) if m else ""
    try:
        return json.loads(text)
    except ValueError:
        return None

def html_text(html: str, sep: str = " ") -> str:
    """Texto visible; `sep` separa bloques (párrafos, celdas, renglones)."""
    text = re.sub(r"(?is)<(script|style|template)\b.*?</\1\s*>|<!--.*?-->", " ", html or "")
    text = re.sub(r"(?i)</?(?:p|div|li|ul|ol|tr|td|th|h[1-6]|br|section|footer|header|details|summary)\b[^>]*>",
                  sep, text)
    text = " ".join(unicodedata.normalize("NFC", unescape(re.sub(r"<[^>]+>", " ", text))).split())
    return re.sub(r"\|(?: \|)+", "|", text)

def iter_jsonld(html: str):
    """Todos los objetos JSON-LD de la página, también los anidados (@graph)."""
    pendientes = []
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>",
                            html or "", re.S | re.I):
        try:
            pendientes.append(json.loads(block.strip(), strict=False))
        except ValueError:
            continue
    while pendientes:
        item = pendientes.pop(0)
        if isinstance(item, list):
            pendientes += item
        elif isinstance(item, dict):
            yield item
            pendientes += [v for v in item.values() if isinstance(v, (dict, list))]

def _is_type(item: dict, *tipos: str) -> bool:
    t = item.get("@type")
    return any(x in tipos for x in (t if isinstance(t, list) else [t]))

def _num(value) -> float | None:
    """'1,299.00' -> 1299.0; '1028,2' (Sheets en español) -> 1028.2; None si no es número."""
    texto = re.sub(r"^(\d+),(\d{1,2})$", r"\1.\2", str(value).replace("$", "").strip())
    try:
        return float(texto.replace(",", ""))
    except ValueError:
        return None

def _entero(n: float) -> float | int:
    return int(n) if n == int(n) else n

def _clean_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("521") and len(digits) == 13:
        digits = "52" + digits[3:]
    if len(digits) == 10:
        digits = "52" + digits
    return "+" + digits if len(digits) == 12 and digits.startswith("52") else ""

ECOMMERCE_SIGNATURES = [
    ("Shopify", ("cdn.shopify.com", "shopify.theme", "myshopify.com",
                 "shopify-section", "powered by shopify")),
    ("VTEX", ("vtexassets.com", "vteximg.com", "vtexcommercestable")),
    ("WooCommerce", ("wp-content/plugins/woocommerce", "woocommerce",
                     "wc-ajax", "powered by woocommerce")),
    ("PrestaShop", ("prestashop", "powered by prestashop")),
    ("Tiendanube", ("tiendanube", "nuvemshop", "dcdn.mitiendanube.com")),
    ("Wix", ("static.wixstatic.com", "wix.com", "x-wix", "wixsite")),
    ("Magento", ("magento", "mage/cookies", "static/version")),
    ("Squarespace", ("squarespace", "static1.squarespace.com")),
    ("Webflow", ("webflow", "assets.website-files.com")),
    ("WordPress", ("wp-content", "wp-includes", "wordpress")),
]

PLATAFORMAS_TIENDA = ("Shopify", "VTEX", "WooCommerce", "PrestaShop", "Tiendanube", "Magento")

SENALES_CARRITO = re.compile(
    r"agregar al carrito|a[nñ]adir al carrito|agregar a la bolsa|a[nñ]adir a la bolsa|add to cart"
    r"|comprar ahora|\"@type\"\s*:\s*\"product\"|og:type\"\s+content=\"product"
    r"|href=\"[^\"]*/(?:cart|carrito|checkout)\b|wixstores|ecwid|jumpseller")

_EXCEPCION_ENVIO = (r"(?! ?(?:internacional|al extranjero|fuera de(?:l pais| mexico)|a otros paises|a eua|a usa"
                    r"|a estados unidos|los (?:sabados|domingos|fines)|en (?:fines|dias|sabado|domingo)|sabados|domingos"
                    r"|a (?:apartados|p\.? ?o\.?|po box|zonas|algunas|ciertas)|de (?:alimentos|liquidos|perecederos)"
                    r"|el mismo dia|express|gratis|hasta|despues|antes|sin|con))")

NO_ENVIA_RE = re.compile(
    r"(?:no (?:hacemos|realizamos|contamos con|ofrecemos|tenemos) envios|no enviamos)" + _EXCEPCION_ENVIO)

SOLO_EN_TIENDA_RE = re.compile(
    r"no hacemos entregas a domicilio|solo (?:venta|ventas|entrega|entregas) en (?:tienda|sucursal|mostrador)"
    r"|(?:solo|unicamente) (?:para )?recoger en (?:tienda|sucursal)")

NUNCA_ENVIA_RE = re.compile(
    r"\b(?:rastreo de (?:paquetes|guias|envios)|rastrear (?:paquete|guia)|hosting|hospedaje web"
    # Paqueterías, couriers y directorios: son competencia o listados, no tiendas que envían.
    r"|courier|paqueteria y mensajeria|mensajeria y paqueteria|servicio de (?:paqueteria|mensajeria)"
    r"|empresa de paqueteria|agencia aduanal|operador logistico|casillero|directorio (?:de empresas|empresarial|comercial)"
    r"|hotel|hostal|periodico|diario de noticias|casino|apuestas|escorts?|boletos de autobus|autobuses"
    r"|renta de (?:autos|carros|camionetas)|car rental|recibos? (?:de luz|cfe))\b")

SERVICIO_RE = re.compile(
    r"\b(?:hospital|clinica|consultorio|laboratorio clinico|analisis clinicos|restaurante|escuela|universidad"
    r"|inmobiliaria|bienes raices|agencia de viajes|seguros de (?:auto|vida|gastos)|gasolinera|gas lp"
    r"|estacionamiento|parque|zoologico|fisioterapia|contaduria|despacho|abogados|noticias|ginecolog\w*"
    r"|dentista|dental|spa|diario|restaurantero|estacionamientos|gaseras?|laboratorios? (?:medicos?|clinicos?)"
    r"|diagnostico medico|requisitos para)\b")

DOMINIO_NO_ENVIA_RE = re.compile(r"rastre|host(?:ing|gator|inger)|hotel|escort|autobus|periodico|noticia|recibos?cfe")

SENALES_ENVIO_RE = re.compile(
    r"envios? (?:a (?:toda la republica|todo (?:el pais|mexico)|domicilio|todos los estados)|gratis|nacional(?:es)?"
    r"|express|asegurados?)|costo de envio|enviamos (?:a|tu|su)|hacemos envios|realizamos envios"
    r"|politicas? de envios?|tiempo de entrega|numero de guia|guia de rastreo|rastrea tu pedido|paqueteria"
    r"|politicas? de devoluci|cambios y devoluciones|devoluciones y reembolsos")

POLITICAS_RE = re.compile(r"href=\"[^\"]*(?:envio|shipping|devolucion|refund|returns?-policy)")

COLUMNAS_ENVIO = ("Precio_envio", "Envio_gratis_desde_mxn")

COLUMNAS_ENVIO_DEBILES = ("Paqueterias", "Dias_de_entrega", "Tipo_servicio")

CATALOGO_REAL = 10

def _competidores_re() -> re.Pattern:
    marcas = {re.sub(r"[^a-z0-9]", "", normalize(x)) for firmas in (*CARRIER_SIGNATURES.values(), *INTEGRATOR_SIGNATURES.values())
              for x in firmas}
    marcas |= {"enviaya", "envialoya", "enviofacil", "libertyexpress", "cylex", "informacionestafeta", "dhlmx"}
    marcas -= {"jt", "correosdemexico", "sepomex", "mercadoenvios", "enviosdemercadolibre"}  # demasiado genéricas
    return re.compile("|".join(sorted((m for m in marcas if len(m) >= 4), key=len, reverse=True)))

def clasificar_envio(identidad: str, cuerpo: str, datos: dict, carrito: bool | None = None,
                     politicas: bool = False, dominio: str = "") -> tuple[str, str]:
    """("Sí" | "No" | "Sin confirmar", motivo). Solo "No" se descarta y borra, así que exige evidencia fuerte;
    lo dudoso queda "Sin confirmar" para que Muse lo revise con el navegador.

    `identidad`: nombre, título y descripción; `cuerpo`: texto de sus páginas; `datos`: columnas de Fénix;
    `carrito`: Fénix vio carrito, catálogo o plataforma de tienda (None = no se sabe); `politicas`: tiene
    sección de envíos o devoluciones."""
    identidad, cuerpo = normalize(identidad), normalize(cuerpo)
    publica = [c for c in COLUMNAS_ENVIO if str(datos.get(c) or "").strip()]
    debiles = [c for c in COLUMNAS_ENVIO_DEBILES if str(datos.get(c) or "").strip()]
    catalogo = max(_num(datos.get("Productos_total")) or 0, _num(datos.get("Productos_muestra")) or 0) >= CATALOGO_REAL
    lista = lambda cols: ", ".join(c.replace("_", " ").lower() for c in cols)
    if m := SOLO_EN_TIENDA_RE.search(cuerpo):
        return "No", f"su sitio dice «{m.group(0)}»"
    if m := NO_ENVIA_RE.search(cuerpo):
        envio = publica or SENALES_ENVIO_RE.search(NO_ENVIA_RE.sub(" ", cuerpo))  # "no hacemos envios" no es señal
        if not (carrito or catalogo or envio):
            return "No", f"su sitio dice «{m.group(0)}»"
        if not envio:  # tienda que además dice no enviar: puede ser solo venta en sucursal, que lo vea Muse
            return "Sin confirmar", f"tiene tienda pero su sitio dice «{m.group(0)}»"
        # si publica envíos, la frase era una excepción que el filtro no conocía: sigue la revisión normal
    marca = re.sub(r"[^a-z]", "", normalize(marca_de(hostname_of(dominio)) if dominio else ""))
    if marca and (c := COMPETIDOR_DOMINIO_RE.search(marca)):
        return "No", f"su dominio es de {c.group(0)}: paquetería, competidor de Skydropx o directorio, no un cliente"
    m = NUNCA_ENVIA_RE.search(identidad)
    if m or (marca and DOMINIO_NO_ENVIA_RE.search(marca)):
        que = f"es {m.group(0)}" if m else f"su dominio {dominio} es de rastreo, hosting, hotel, noticias u otro servicio"
        if publica and carrito:  # "Hotel Chocolat" con tienda y tarifas: que lo vea Muse antes de borrarlo
            return "Sin confirmar", f"{que}, pero tiene tienda y publica {lista(publica)}"
        return "No", f"{que}: no vende productos con envío"
    if publica:
        return "Sí", "publica " + lista(publica)
    if m := SENALES_ENVIO_RE.search(cuerpo):
        return "Sí", f"menciona «{m.group(0)}»"
    if m := SERVICIO_RE.search(identidad):
        if catalogo:  # pieldeleon.mx tenía guardado otro nombre; un laboratorio vende estudios como "productos"
            return "Sin confirmar", f"parece {m.group(0)} pero tiene catálogo"
        return "No", f"parece {m.group(0)} y no menciona envíos"
    if debiles and (carrito or catalogo):
        return "Sí", "tiene tienda y publica " + lista(debiles)
    if politicas:
        return "Sí", "tiene sección de envíos o devoluciones"
    if carrito or catalogo:
        return "Sí", "tiene carrito de compra o catálogo en línea"
    # Sin carrito visible no basta para borrar: hay tiendas que lo cargan con JavaScript (anfora.com.mx).
    return "Sin confirmar", "no se vio carrito, catálogo ni envíos: Muse debe revisarlo con el navegador"

CANALES_HUBSPOT = (
    "Amazon", "Bigcommerce", "E-commerce desconocido", "Ecwid", "Falabella", "Jumpseller", "Kometia", "Linio",
    "Magento", "Mercado Libre", "Mercado Shops", "Opencast", "PrestaShop", "Redes sociales", "Rocket", "Shopify",
    "spinCommerce", "Squarespace", "Tienda física", "Tiendanube", "Vtex", "WhatsApp", "Wix", "Woocommerce",
    "WordPress", "Otros (no esta en la lista)",
)

CANAL_POR_PLATAFORMA = {  # lo que guarda Ecommerce (detect_ecommerce) -> opción de HubSpot
    "shopify": "Shopify", "vtex": "Vtex", "woocommerce": "Woocommerce", "prestashop": "PrestaShop",
    "tiendanube": "Tiendanube", "wix": "Wix", "magento": "Magento", "squarespace": "Squarespace",
    "webflow": "Otros (no esta en la lista)", "wordpress": "WordPress", "ecwid": "Ecwid",
    "jumpseller": "Jumpseller", "bigcommerce": "Bigcommerce",
}

CANAL_EN_PAGINA = [(c, re.compile(r)) for c, r in (  # sobre el HTML en minúsculas
    ("Ecwid", r"app\.ecwid\.com|ecwid\.com/script"), ("Jumpseller", r"jumpseller\.(?:com|mx)"),
    ("Bigcommerce", r"cdn\d*\.bigcommerce\.com"), ("Mercado Shops", r"mercadoshops\.com"),
    ("Mercado Libre", r"href=[\"'][^\"']*mercadoli[bv]re\.com(?:\.mx)?/(?!ayuda|privacidad)"),
    ("Amazon", r"href=[\"'][^\"']*(?:amazon\.com(?:\.mx)?/(?:stores|shops|s\?|sp\?|-/es/stores)|amzn\.to/)"),
    ("Linio", r"href=[\"'][^\"']*linio\.com"),
    # el botón de chat de WhatsApp (Seedgrow, Joinchat…) arma el enlace con JavaScript: se ve por su script
    ("WhatsApp", r"wa\.me/|api\.whatsapp\.com/send|whatsapp://send|wa\.link/|joinchat"
                 r"|whatsapp[-_](?:init|frontend|widget|button|chat)"),
)]

TIENDA_FISICA_RE = re.compile(  # sobre el texto normalizado
    r"nuestras (?:sucursales|tiendas fisicas)|tiendas? fisicas?|visitanos en (?:nuestra|la) tienda"
    r"|horario(?:s)? de (?:la )?tienda|ubica tu tienda|encuentra tu tienda|localiza tu sucursal")

_PLATAFORMAS_CANAL = set(CANAL_POR_PLATAFORMA.values()) | {"Mercado Shops", "Rocket", "spinCommerce", "Kometia", "Opencast"}

def unir_canales(*valores) -> str:
    """Une canales sin repetir, solo con opciones de HubSpot; lo viejo ('Tienda en línea', 'Solo redes') se descarta."""
    validos = {normalize(c): c for c in CANALES_HUBSPOT}
    partes = [normalize(x).strip() for v in valores for x in re.split(r"[,;]", str(v or ""))]
    lista = list(dict.fromkeys(validos[x] for x in partes if x in validos))
    if _PLATAFORMAS_CANAL & set(lista):  # ya se sabe la plataforma: "desconocido" sobra
        lista = [c for c in lista if c != "E-commerce desconocido"]
    return ", ".join(lista)

def canales_venta(plataforma: str = "", html: str = "", texto: str = "", redes: bool = False, tienda: bool = False) -> str:
    """Dónde vende: su plataforma, marketplaces enlazados, redes, WhatsApp y tienda física."""
    plataforma, low = normalize(plataforma), (html or "").lower()
    canales = [c for k, c in CANAL_POR_PLATAFORMA.items() if k in plataforma]
    canales += [c for c, r in CANAL_EN_PAGINA if r.search(low)]
    if tienda:
        canales.append("E-commerce desconocido")  # unir_canales lo quita si ya hay plataforma
    if redes:
        canales.append("Redes sociales")
    if TIENDA_FISICA_RE.search(normalize(texto)):
        canales.append("Tienda física")
    return unir_canales(*canales)

def detect_ecommerce(html: str) -> str:
    low = (html or "").lower()
    for name, signatures in ECOMMERCE_SIGNATURES:
        if any(sig in low for sig in signatures):
            return name
    return "Custom"

PLACEHOLDER_EMAIL_MARKERS = (
    "example", "ejemplo", "user@", "usuario@", "@email.com", "test@", "sentry", "wixpress", "shopify",
    ".png", ".jpg", ".gif", "@2x", "domain", "tu-email", "su-email",
    "your-email", "youremail", "correo@correo", "email@email",
    "nombre@empresa", "usuario@dominio", "yourstore", "company.com",
    "tutienda", "tu-tienda", "tucorreo", "tu_correo", "micorreo", "example.com", "ejemplo.com",
)

PLACEHOLDER_EMAIL_DOMAINS = {"empresa.com", "correo.com", "website.com", "tuempresa.com", "suempresa.com", "mystore.com"}

CORREOS_GRATIS = {"gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "yahoo.com.mx", "mail.com", "live.com"}

USUARIOS_PLANTILLA = {"correo", "email", "mail", "usuario", "nombre", "tucorreo", "tu-correo", "tu_correo"}

def is_placeholder_email(email: str) -> bool:
    """True si el correo es de plantilla/ejemplo y no un contacto real."""
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return True
    usuario, _, dominio = email.rpartition("@")
    return (dominio in PLACEHOLDER_EMAIL_DOMAINS  # exacto: empresa.com.mx sí pasa
            or "johndoe" in usuario or "johdoe" in usuario or "loremipsum" in usuario
            or (usuario in USUARIOS_PLANTILLA and dominio in CORREOS_GRATIS)  # email@gmail.com, correo@mail.com
            or usuario.startswith(("tu-correo", "tucorreo", "tu_correo"))
            # xxxxxxx@hhhhh.com, xxxx@pinupsecret.mx: una sola letra repetida
            or any(re.fullmatch(r"(.)\1{3,}", parte) for parte in (usuario, dominio.split(".")[0]))
            or any(marker in email for marker in PLACEHOLDER_EMAIL_MARKERS))

PARKED_MARKERS = (
    "domain for sale", "this domain is for sale", "buy this domain",
    "dominio en venta", "comprar este dominio", "dominio disponible",
    "hugedomains", "afternic", "sedo.com", "dan.com", "godaddy.com/domainsearch",
    "parked domain", "dominio estacionado", "coming soon", "sitio en construccion",
    "página en construcción", "pagina en construccion",
)

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")

EMAIL_TLDS = {"com", "mx", "net", "org", "info", "shop", "store", "co",
              "io", "gob", "edu", "biz", "online", "site", "me"}

def valid_email(email: str) -> bool:
    """Correo real de contacto, no nombre de imagen ni identificador."""
    email = (email or "").strip().lower().strip(".")
    if is_placeholder_email(email) or not EMAIL_RE.match(email):
        return False
    local, _, host = email.partition("@")
    tld = host.rsplit(".", 1)[-1]
    if tld not in EMAIL_TLDS:
        return False  # .webp/.png/.jpg/.gif/.svg/.css/.js no son correos
    if re.search(r"\d+x\d+", email) or "crop" in email or "@2x" in email \
            or "@3x" in email:
        return False  # dimensiones de imagen: 450x577_crop_center@3x
    if re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", local):
        return False  # UUID
    if len(local) > 32 or local.count("-") > 3 or local.count("_") > 3:
        return False
    if sum(c.isdigit() for c in local) > len(local) // 2:
        return False  # más dígitos que letras: identificador, no correo
    if local in ("noreply", "no-reply", "donotreply", "do-not-reply",
                 "postmaster", "webmaster", "root", "null"):  # admin@ sí: hay tiendas que solo publican ese
        return False
    if any(x in host for x in ("cdn", "cloudfront", "amazonaws", "google",
                               "facebook", "instagram", "sentry", "wix",
                               "shopify", "wordpress", "gravatar")):
        return False
    if len(local) < 2 or local.startswith(".") or ".." in email:
        return False
    return True

def unir_telefonos(*listas) -> list[str]:
    """Teléfonos en formato +52 sin repetir, en el orden recibido (el primero es el principal).

    Dos números son el mismo si coinciden sus últimos 7 dígitos: "667 324 7348" = "+526673247348", y
    "+526773247348" (lada mal leída de "66773247348") también se toma como el mismo y se queda el primero."""
    vistos, salida = set(), []
    for lista in listas:
        for crudo in ([lista] if isinstance(lista, str) else lista):
            for parte in str(crudo or "").split(","):
                tel = _clean_phone(parte)
                if valid_phone(tel) and tel[-7:] not in vistos:
                    vistos.add(tel[-7:]); salida.append(tel)
    return salida

def valid_phone(phone: str) -> bool:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) != 12 or not digits.startswith("52"):
        return False
    national = digits[2:]
    if national[0] in "01" or len(set(national)) <= 2:
        return False
    if national in ("1234567890", "0123456789", "5555555555",
                    "5551234567", "8001234567") or "1234567" in national:
        return False
    return True

DOMAIN_WORDS = (
    "boutique", "artesanal", "sportswear", "footwear", "accesorios",
    "mexico", "store", "shop", "tienda", "ropa", "moda", "shoes",
    "online", "oficial", "mx",
)

def name_from_domain(domain: str) -> str:
    """fiagaboutique.com -> Fiaga Boutique; ohmy.com.mx -> Ohmy."""
    stem = re.sub(r"\.(com\.mx|com|mx|net|org|store|shop|me|co)$", "", domain)
    stem = stem.split(".")[0].replace("-", " ").replace("_", " ")
    words = stem.split()
    out = []
    for word in words:
        split_done = False
        for suffix in DOMAIN_WORDS:
            if word.endswith(suffix) and len(word) > len(suffix) + 2:
                out += [word[:-len(suffix)], suffix]
                split_done = True
                break
            if word.startswith(suffix) and len(word) > len(suffix) + 2:
                out += [suffix, word[len(suffix):]]
                split_done = True
                break
        if not split_done:
            out.append(word)
    return " ".join(w.capitalize() for w in out if w)

_CAP = r"[A-ZÁÉÍÓÚÑ0-9&][\wÁÉÍÓÚÜÑáéíóúüñ&.'’-]*"

_NOMBRE = rf"{_CAP}(?:,?\s+(?:(?:de|del|la|las|los|el|y|e)\s+){{0,2}}{_CAP}){{0,7}}"

_SOCIEDAD = (r"(?i:S\.?\s?A\.?\s?P\.?\s?I\.?\s?de\s?C\.?\s?V|S\.?\s?A\.?\s?S|S\.?\s?A\.?\s?de\s?C\.?\s?V"
             r"|S\.?\s?de\s?R\.?\s?L\.?(?:\s?de\s?C\.?\s?V|\s?M\.?\s?I)?)\b\.?")

LEGAL_SOCIEDAD_MX = re.compile(r"\bs\.?\s?a\.?\s?(?:p\.?\s?i\.?\s?)?de\s?c\.?\s?v\b|\bs\.?\s?de\s?r\.?\s?l\.?\s?(?:de\s?c\.?\s?v|m\.?\s?i)\b")

LEGAL_NAME_PATTERNS = [
    rf"((?:{_NOMBRE}),?\s+{_SOCIEDAD})",
    rf"(?i:raz[oó]n social|denominaci[oó]n social|nombre comercial)\s*:\s*({_NOMBRE})",
    rf"({_NOMBRE}),?\s+(?:\([^)]{{1,60}}\),?\s+)?(?i:con domicilio)\b",
    rf"(?i:\bresponsable\b)[^.]{{0,120}}?\b(?:es|son)\s+({_CAP}(?:\s+{_CAP}){{1,4}})",
]

THIRD_PARTY_NAMES = (
    "mercado libre", "mercado pago", "mercadopago", "paypal", "dhl", "fedex", "estafeta",
    "google", "facebook", "meta platforms", "shopify", "banco", "bbva", "kueski", "aplazo",
    "conekta", "stripe", "automattic", "redpack", "paquetexpress", "skydropx", "instituto",
    "privacidad", "terminos", "condiciones", "politica", "inai", "ley federal", "profeco",
)

NOT_A_NAME_START = re.compile(
    r"^(?:el|la|los|las|de|del|y|en|para|con|por|este|esta|nuestr[oa]s?|usted|responsable|"
    r"titular|denominad[oa]|empresa|domicilio|sitio|inicio|contacto|mensaje|asunto|enviar|nombre|"
    r"tel[eé]fono|correo|n[uú]mero)\b", re.I)

NOT_A_NAME_END = re.compile(r"\s+(?:n[uú]mero|tel[eé]fono|domicilio|direcci[oó]n|correo|rfc)\b.*$", re.I)

def extract_legal_name(text: str) -> str:
    """Razón social / nombre comercial desde aviso o política de privacidad."""
    for pattern in LEGAL_NAME_PATTERNS:
        for m in re.finditer(pattern, text):
            name = clean_legal_name(m.group(1))
            while NOT_A_NAME_START.match(name):
                name = NOT_A_NAME_START.sub("", name, count=1).strip(" ,")
            name = NOT_A_NAME_END.sub("", name)
            if 4 <= len(name) <= 90 and name[0].isupper() and not any(
                    t in normalize(name) for t in THIRD_PARTY_NAMES):
                return name
    return ""

PLATFORM_SOCIAL_HANDLES = {
    "shopify", "woocommerce", "wordpress", "wix", "prestashop", "magento",
    "squarespace", "webflow", "tiendanube", "meta", "facebook", "instagram",
    "tiktok", "twitter", "pinterest", "youtube", "linkedin", "x",
}

SOCIAL_NOT_PROFILE = (
    "sharer", "share.php", "plugins", "dialog", "/tr?", "/tr/", "/p/", "/reel", "/explore",
    "/intent", "/share?", "/sharing", "/hashtag", "/embed", "/watch", "/iframe_api",
    "/player", "/pin/", "/2008/", "/legal", "/policies", "/policy", "/about/privacy",
    "/help", "/shareArticle".lower(), "/video/", "/stories/", "/s/player", "/accounts/",
)

SOCIAL_HOSTS = {
    "facebook": r"facebook\.com", "instagram": r"instagram\.com",
    "tiktok": r"tiktok\.com",
}

def clean_social(url: str) -> str:
    """Quita parámetros de rastreo; conserva el id de facebook.com/profile.php."""
    url = unescape(url or "").strip()
    keep = re.search(r"profile\.php\?(?:[^#]*&)?(id=\d+)", url)
    base = re.split(r"[?#]", url)[0].rstrip("/")
    return f"{base}?{keep.group(1)}" if keep else base

def valid_social(url: str, network: str) -> bool:
    """Red social del negocio, no de la plataforma ni un enlace genérico."""
    low = (url or "").strip().lower()
    m = re.match(rf"(?:https?:)?//(?:[a-z-]+\.)?{SOCIAL_HOSTS[network]}/(.+)", low)
    if not m or any(x in low for x in SOCIAL_NOT_PROFILE):
        return False
    handle = re.split(r"[/?#]", m.group(1))[0].lstrip("@")
    if network == "tiktok" and not m.group(1).startswith("@"):
        return False
    if handle == "profile.php":
        return "id=" in low
    return bool(re.search(r"[a-z0-9]", handle)) and handle not in PLATFORM_SOCIAL_HANDLES

def find_social(html: str, network: str) -> str:
    """Enlaces visibles primero; después JSON-LD sameAs y configuración del tema."""
    host = rf"//(?:[a-z-]+\.)?{SOCIAL_HOSTS[network]}/"
    plano = html.replace("\\/", "/")
    for pattern in (rf"href=[\"']\s*((?:https?:)?{host}[^\"']+)",
                    rf"(https?:{host}[^\"'\s<>\\),]+)"):
        for m in re.finditer(pattern, plano, re.I):
            if valid_social(m.group(1), network):
                url = clean_social(m.group(1))
                if network in ("instagram", "tiktok"):  # /cuenta/profilecard -> /cuenta
                    url = re.match(r"((?:https?:)?//[^/]+/[^/]+)", url).group(1)
                return "https:" + url if url.startswith("//") else url
    return ""

def clean_legal_name(name: str) -> str:
    """Quita el título de la página de privacidad que se cuela al inicio."""
    name = " ".join((name or "").split()).strip(" ,\"'")
    prefix = re.compile(
        r"^(?:privacy notice|aviso de privacidad|pol[ií]tica de privacidad|"
        r"privacy policy|terms(?: and conditions)?|t[eé]rminos(?: y condiciones)?)"
        r"[\s:|-]+", re.I)
    while prefix.match(name):
        name = prefix.sub("", name, count=1).strip(" ,\"'")
    return name

def clean_address(address: str) -> str:
    """Corta la cola de texto legal/contacto que se pega a la dirección."""
    address = " ".join((address or "").split()).strip(" ,")
    address = re.sub(r"^(?:(?:y convencional|para o[ií]r y recibir (?:todo tipo de )?notificaciones|es|el|de|"
                     r"en|ubicado|legal|sucursal)\b[\s:,]*)+", "", address, flags=re.I)
    address = re.split(
        r"(?:,?\s+in compliance with\b|\.\s+Este contrato\b|"
        r"\s+Este contrato describe\b|\s+TEL\.?$|[.,]?\s+(?:Tel[eé]fono|Tel\.?|WhatsApp|"
        r"Correo|E-?mail|Horarios?|Abierto|Lunes|conforme|RFC|Copyright|©)\b|[\w.+-]+@|,?\s+(?:es|ser[aá]) (?:el |la )?responsable\b|"
        r",?\s+en adelante\b|,?\s+y portal\b|,?\s+en (?:cumplimiento|t[eé]rminos)\b)",
        address, flags=re.I)[0]
    return address.strip(" ,.:-")

_VIA = (r"(?:Av\.?|Avenida|Calle|C\.|Blvd\.?|Boulevard|Carretera|Carr\.|Calzada|Calz\.|Privada|"
        r"Andador|Prolongaci[oó]n|Prol\.|Perif[eé]rico|Camino|Circuito|Paseo|Plaza)")

_CP = r"(?:C\.?\s?P\.?|C[oó]digo Postal)\s*:?\s*\d{5}"

ADDRESS_PATTERNS = [
    rf"(?i:domicilio|direcci[oó]n)(?i:\s+(?:fiscal|f[ií]sica|comercial|legal|social))?"
    rf"(?i:\s+(?:ubicado|ubicada))?(?i:\s+en)?\s*:?\s+((?i:la )?[^;:|]{{12,180}}?(?i:{_CP})[^;:|.]{{0,50}})",
    rf"\b({_VIA}\s[^;|]{{8,180}}?(?i:{_CP})[^;|.]{{0,50}})",
    # Shopify /policies/contact-information: calle, CP ciudad, estado, México
    r"(?i:direcci[oó]n (?:f[ií]sica|comercial))\s*:\s*([^|;]{12,160}?\b(?:M[eé]xico|MX)\b)",
    rf"(?i:con domicilio)(?i:\s+(?:fiscal|legal))?(?i:\s+ubicado)?(?i:\s+en)\s*:?\s+"
    rf"([^;|]{{15,200}}?)(?=,?\s+(?:es|ser[aá]|y portal|en adelante|en t[eé]rminos|hace|pone)\b)",
    rf"\b({_VIA}\s[^;|]{{5,140}}?\b(?:Col\.?|Colonia|Fracc\.?)\s[^.;|]{{3,80}})",
    rf"([^.;|]{{8,90}}?(?i:{_CP})[^.;|]{{0,60}})",
]

def extract_address(html: str, text: str) -> tuple[str, str, str]:
    """(dirección, ciudad, estado): schema.org o texto con calle y CP."""
    for item in iter_jsonld(html):
        calle = item.get("streetAddress")
        if isinstance(calle, str) and len(calle.strip()) > 5:
            ciudad, region, cp = (str(item.get(k) or "").strip() for k in
                                  ("addressLocality", "addressRegion", "postalCode"))
            partes = [calle.strip(), ciudad, region, f"C.P. {cp}" if cp else ""]
            return clean_address(", ".join(p for p in partes if p)), ciudad, region
    for pattern in ADDRESS_PATTERNS:
        for m in re.finditer(pattern, text):
            addr = clean_address(m.group(1))
            if len(addr) < 15 or not any(c.isdigit() for c in addr) or "$" in addr or any(
                    x in normalize(addr) for x in
                    ("envio gratis", "contacto", "carrito", "comprar", "menu", "inicio",
                     "aviso de privacidad", "datos personales", "correo electronico",
                     "iniciar sesion")):
                continue
            return addr, "", ""
    return "", "", ""

CP_ESTADOS = [
    (16, "Ciudad de México"), (20, "Aguascalientes"), (22, "Baja California"),
    (23, "Baja California Sur"), (24, "Campeche"), (27, "Coahuila"), (28, "Colima"),
    (30, "Chiapas"), (33, "Chihuahua"), (35, "Durango"), (38, "Guanajuato"),
    (41, "Guerrero"), (43, "Hidalgo"), (49, "Jalisco"), (57, "Estado de México"),
    (61, "Michoacán"), (62, "Morelos"), (63, "Nayarit"), (67, "Nuevo León"),
    (71, "Oaxaca"), (75, "Puebla"), (76, "Querétaro"), (77, "Quintana Roo"),
    (79, "San Luis Potosí"), (82, "Sinaloa"), (85, "Sonora"), (86, "Tabasco"),
    (89, "Tamaulipas"), (90, "Tlaxcala"), (96, "Veracruz"), (97, "Yucatán"), (99, "Zacatecas"),
]

LADA_ESTADOS = {  # en.wikipedia.org/wiki/Area_codes_in_Mexico_by_code (dic 2026)
    nir: estado for estado, nirs in {
        "Aguascalientes": "449 465",
        "Baja California": "616 646 658 661 663 664 665 686",
        "Baja California Sur": "612 613 615 624",
        "Campeche": "938 981 982 996",
        "Chiapas": "916 918 919 961 962 963 964 965 966 967 968 992",
        "Chihuahua": "614 621 625 626 627 628 635 636 639 648 652 656 657 659",
        "Ciudad de México": "55 56",
        "Coahuila": "844 861 862 864 866 869 871 877 878",
        "Colima": "312 314",
        "Durango": "618 674 675 676 677",
        "Estado de México": "588 592 593 594 595 596 597 599 712 713 714 716 717 718 719 722 723 724 725 726 728 729",
        "Guanajuato": "411 412 413 415 417 418 428 429 432 445 456 461 462 464 466 468 469 472 473 476 477 479",
        "Guerrero": "727 732 733 736 742 744 745 747 754 755 756 758 762 781",
        "Hidalgo": "738 759 763 771 772 773 775 778 779 791",
        "Jalisco": "33 315 316 317 321 322 326 341 342 343 344 345 347 348 349 357 358 371 372 373 374 375 376 377 378 382 384 385 386 387 388 391 392 395 431 474 475",
        "Michoacán": "328 351 353 355 356 359 381 383 394 422 423 425 426 434 435 436 443 447 451 452 453 454 455 459 471 715 786",
        "Morelos": "731 734 735 737 739 769 777",
        "Nayarit": "311 319 323 324 325 327 329 389",
        "Nuevo León": "81 821 823 824 825 826 828 829 892",
        "Oaxaca": "281 951 954 958 971 972 995",
        "Puebla": "220 221 222 224 227 231 233 237 238 243 244 245 249 275 764",
        "Querétaro": "414 442 446 448",
        "Quintana Roo": "983 984 987 998",
        "San Luis Potosí": "440 444 481 485 486 845",
        "Sinaloa": "667 668 669 672 673 687 694 695 696 697 698",
        "Sonora": "622 623 631 632 633 634 637 638 641 642 643 644 645 647 651 662",
        "Tabasco": "914 933 936 937 993",
        "Tamaulipas": "831 832 833 834 835 836 841 867 868 891 894 897 899",
        "Tlaxcala": "241 246 247 749",
        "Veracruz": "225 228 229 235 271 272 279 284 285 288 294 296 297 765 766 768 782 783 784 785 846 921 922",
        "Yucatán": "969 985 986 988 990 991 999",
        "Zacatecas": "433 463 467 478 492 493 494 498",
    }.items() for nir in nirs.split()
}

_ESTADO_ALIAS = {normalize(s): s for s in MX_STATES} | {
    "cdmx": "Ciudad de México", "distrito federal": "Ciudad de México",
    "mexico city": "Ciudad de México", "edo. de mexico": "Estado de México",
    "edo. mex": "Estado de México", "edomex": "Estado de México",
}

_ESTADO_RE = re.compile(
    r"(?<![a-z])(" + "|".join(re.escape(s) for s in sorted(_ESTADO_ALIAS, key=len, reverse=True))
    + r")(?![a-z])")

def estados_en(text: str) -> list[str]:
    """Estados mencionados, en orden; ignora calles y colonias (Calle Morelos)."""
    text = normalize(text)
    return [_ESTADO_ALIAS[m.group(1)] for m in _ESTADO_RE.finditer(text)
            if not re.search(r"(?:calle|av\.?|avenida|blvd\.?|boulevard|col\.?|colonia|calzada|privada)\s+$",
                             text[max(0, m.start() - 12):m.start()])]

def estado_por_cp(address: str) -> str:
    m = re.search(_CP, address, re.I) or re.search(r"\b\d{5}\b(?!.*\b\d{5}\b)", address)
    if not m:
        return ""
    prefijo = int(re.search(r"\d{5}", m.group(0)).group(0)[:2])
    return next((e for tope, e in CP_ESTADOS if 0 < prefijo <= tope), "")

def estado_por_lada(phone: str) -> str:
    nacional = re.sub(r"\D", "", phone or "")[2:]
    return LADA_ESTADOS.get(nacional[:2]) or LADA_ESTADOS.get(nacional[:3], "")

_ISO_PAIS = {"MX": "México", "CO": "Colombia", "ES": "España", "US": "Estados Unidos", "AR": "Argentina", "CL": "Chile",
             "PE": "Perú", "GT": "Guatemala", "PA": "Panamá", "EC": "Ecuador", "VE": "Venezuela", "UY": "Uruguay",
             "PY": "Paraguay", "BO": "Bolivia", "CR": "Costa Rica", "DO": "República Dominicana", "HN": "Honduras",
             "SV": "El Salvador", "NI": "Nicaragua", "PR": "Puerto Rico", "BR": "Brasil", "CA": "Canadá", "PT": "Portugal",
             "FR": "Francia", "IT": "Italia", "DE": "Alemania", "GB": "Reino Unido", "CN": "China", "HK": "Hong Kong"}

_NOMBRE_PAIS = {normalize(p): p for p in _ISO_PAIS.values()} | {
    "usa": "Estados Unidos", "united states": "Estados Unidos", "ee. uu.": "Estados Unidos", "eua": "Estados Unidos",
    "spain": "España", "brazil": "Brasil", "united kingdom": "Reino Unido", "mx": "México"}

_PAIS = "(" + "|".join(re.escape(n) for n in sorted(_NOMBRE_PAIS, key=len, reverse=True)) + ")"

_PAIS_EN_DOMICILIO = re.compile(rf"(?:[,.(/-]\s*|\ben\s+){_PAIS}\b|\b{_PAIS}(?=\s*(?:[,.;)|]|$))")

_VIA_CON_PAIS = re.compile(r"(?:calle|av\.?|avenida|col\.?|colonia|fracc\.?|republica de|paseo|blvd\.?|boulevard|calzada)[\s.]*$")

_DOMICILIO = re.compile(
    r"(?<!a )\bdomicilio(?: (?:fiscal|legal|social|comercial))?(?: (?:ubicado|es|esta))?(?: en\b|\s*:)"
    r"|\bdireccion(?: (?:fisica|fiscal|comercial|postal|de la empresa))?\s*:|\b(?:physical|business|mailing) address\s*:?"
    r"|\bby mail at\b|\bpor correo postal a\b|\b(?:nuestra )?sede (?:esta )?en\b")

_CP_TEXTO = re.compile(r"\b(?:c\.?\s?p\.?|codigo postal)\s*:?\s*\d{5}\b")

_FISCAL_PAIS = {
    "México": r"\br\.?f\.?c\.?\b[\s:.-]{0,5}(?:es )?[a-z&]{3,4}[\s-]?\d{6}[\s-]?[a-z0-9]{3}\b",
    "Colombia": r"\bnit\b[\s:.#-]{0,4}\d{3}\.?\d{3}\.?\d{3}\b",
    "España": r"\b(?:c\.?i\.?f|n\.?i\.?f)\b[\s:.-]{0,4}[a-z]?-?\d{7,8}-?[a-z0-9]?\b|\bregistro mercantil de\b",
    "Argentina": r"\bcuit\b[\s:.#-]{0,4}\d{2}-?\d{8}-?\d\b", "Brasil": r"\bcnpj\b[\s:.]{0,3}\d{2}\.?\d{3}",
    "Chile": r"\brut\b[\s:.]{0,3}\d{1,2}\.?\d{3}\.?\d{3}-[\dk]\b", "Perú": r"\bruc\b[\s:.#]{0,3}(?:10|20)\d{9}\b(?!\d)",
    "Ecuador": r"\bruc\b[\s:.#]{0,3}\d{10}001\b"}

_LEY_PAIS = {
    "México": r"ley federal de proteccion de datos personales|\binai\b|\bprofeco\b|procuraduria federal del consumidor",
    "Colombia": r"\bley 1581\b|\bdecreto (?:1074|1377)\b|superintendencia de industria y comercio",
    "España": r"\blopdgdd\b|ley organica (?:3/2018|15/1999)|agencia espanola de proteccion de datos|\baepd\b",
    "Argentina": r"\bley (?:n\S{0,2} ?)?25\.?326\b|boton de arrepentimiento",
    "Chile": r"\bley (?:n\S{0,2} ?)?19\.?(?:628|496)\b|\bsernac\b", "Perú": r"\bley (?:n\S{0,2} ?)?29733\b|\bindecopi\b",
    "Panamá": r"\bacodeco\b", "Brasil": r"\blgpd\b"}

_FISCAL_PAIS, _LEY_PAIS = ({p: re.compile(x) for p, x in d.items()} for d in (_FISCAL_PAIS, _LEY_PAIS))

_COBERTURA_MX = re.compile(r"\b(?:toda la|interior de la) republica\b(?! (?:dominicana|argentina|de )(?!mexic))|\brepublica mexicana\b")

_COBERTURA = re.compile(rf"\b(?:a|en|por|para) tod[oa] (?:el |la )?(?:territorio (?:de )?)?{_PAIS}\b")

_COBERTURA_ES = re.compile(r"\b(?:envios?|entregas?) (?:gratis |gratuitos? )?(?:a|en) (?:la )?peninsula\b|\bpeninsula y baleares\b")

_PREFIJO_PAIS = {"52": "México", "57": "Colombia", "34": "España", "54": "Argentina", "56": "Chile", "51": "Perú", "502": "Guatemala",
                 "507": "Panamá", "593": "Ecuador", "58": "Venezuela", "598": "Uruguay", "595": "Paraguay", "591": "Bolivia",
                 "506": "Costa Rica", "504": "Honduras", "503": "El Salvador", "505": "Nicaragua", "55": "Brasil",
                 "351": "Portugal", "33": "Francia", "39": "Italia", "49": "Alemania", "44": "Reino Unido", "86": "China",
                 "852": "Hong Kong", "1": "Estados Unidos"}

_MONEDA_PAIS = {"MXN": "México", "COP": "Colombia", "ARS": "Argentina", "CLP": "Chile", "PEN": "Perú", "GTQ": "Guatemala",
                "CRC": "Costa Rica", "DOP": "República Dominicana", "UYU": "Uruguay", "BRL": "Brasil"}

PAIS_OK, PAIS_DUDA, PAIS_OTRO = "México", "Sin confirmar", "Otro país"

def _pais_del_domicilio(trozo: str) -> str:
    """País de un texto normalizado que empieza en un domicilio: el primero que aparece, o México si antes hay un estado."""
    trozo = re.sub(r"\bestados unidos mexicanos\b", "mexico", trozo)
    trozo = re.sub(r"\b(?:new|nuevo) mexico\b", "usa", trozo)
    m = next((m for m in _PAIS_EN_DOMICILIO.finditer(trozo) if not _VIA_CON_PAIS.search(
        trozo[max(0, m.start(1) if m.group(1) else m.start(2)) - 16:m.start(1) if m.group(1) else m.start(2)])), None)
    if estados_en(trozo[:m.start()] if m else trozo):
        return "México"
    return _NOMBRE_PAIS[m.group(1) or m.group(2)] if m else ""

def pais_de_telefono(crudo: str) -> str:
    """País de un número escrito con su código (+57 312 844 8599, wa.me/573128448599); '' si no trae código."""
    digitos = re.sub(r"\D", "", crudo or "")
    if not 10 <= len(digitos) <= 13 or (len(digitos) == 10 and "+" not in crudo):
        return ""
    if len(digitos) == 11 and re.match(r"1(?:809|829|849)", digitos):
        return "República Dominicana"
    for prefijo in sorted(_PREFIJO_PAIS, key=len, reverse=True):
        if digitos.startswith(prefijo):
            if prefijo == "1" and len(digitos) != 11 or prefijo == "52" and len(digitos) not in (12, 13):
                continue
            return _PREFIJO_PAIS[prefijo]
    return ""

def pruebas_pais(html: str, text: str) -> list[tuple[str, str, str]]:
    """Lo que una página dice de dónde opera la empresa: [(país, tipo, detalle)]. No decide: eso lo hace decidir_pais."""
    pruebas = []
    norm = normalize(text)
    for item in iter_jsonld(html):  # solo direcciones: "shippingDestination" también trae addressCountry
        if _is_type(item, "PostalAddress") and (c := item.get("addressCountry")):
            c = str((c.get("name") or c.get("@id") or "") if isinstance(c, dict) else c).strip()
            if pais := _ISO_PAIS.get(c.upper()) or _NOMBRE_PAIS.get(normalize(c)):
                pruebas.append((pais, "domicilio", f"dirección en {pais}"))
    for m in _DOMICILIO.finditer(norm):
        if pais := _pais_del_domicilio(norm[m.end():m.end() + 170]):
            pruebas.append((pais, "domicilio", f"domicilio en {pais}"))
    for m in _CP_TEXTO.finditer(norm):  # España también usa códigos de cinco dígitos: hace falta el estado o el país
        if _pais_del_domicilio(norm[max(0, m.start() - 130):m.end() + 70]) == "México":
            pruebas.append(("México", "domicilio", "código postal y estado de México"))
    pruebas += [(p, "fiscal", f"identificación fiscal de {p}") for p, patron in _FISCAL_PAIS.items() if patron.search(norm)]
    pruebas += [(p, "ley", f"sus textos legales son de {p}") for p, patron in _LEY_PAIS.items() if patron.search(norm)]
    if _COBERTURA_MX.search(norm):
        pruebas.append(("México", "cobertura", "envía a toda la república"))
    pruebas += [(p, "cobertura", f"envía a todo {p}") for p in dict.fromkeys(
        _NOMBRE_PAIS[m.group(1)] for m in _COBERTURA.finditer(norm))]
    if _COBERTURA_ES.search(norm):
        pruebas.append(("España", "cobertura", "envía a la península"))
    for m in LEGAL_SOCIEDAD_MX.finditer(norm):  # también existe en El Salvador y Honduras: sola no basta
        if not any(t in norm[max(0, m.start() - 60):m.start()] for t in THIRD_PARTY_NAMES):
            pruebas.append(("México", "sociedad", "razón social mexicana"))
            break
    plano = unescape(html or "").replace("\\/", "/").replace("%2B", "+").replace("%20", " ")
    dominios_correo = set(re.findall(r"[\w.+-]+@((?:[a-z0-9-]+\.)+[a-z]{2,})\b", plano.lower()))
    pruebas += [(p, "correo", f"su correo termina en {t}") for t, p in TLD_PAIS.items() if any(d.endswith(t) for d in dominios_correo)]
    crudos = re.findall(r"(?:wa\.me/|[?&]phone=)(\+?\d{10,14})", plano) + re.findall(r"href=[\"']tel:\s*(\+[\d\s().-]{9,20})", plano, re.I)
    crudos += re.findall(r"\(?\+\)?\s?\d[\d\s().-]{8,18}\d", text)
    for pais in dict.fromkeys(filter(None, map(pais_de_telefono, crudos))):
        pruebas.append((pais, "teléfono", f"teléfono con código de {pais}"))
    return pruebas

def decidir_pais(pruebas: list[tuple[str, str, str]]) -> tuple[str, str]:
    """(Pais_operacion, por qué). «México», «Otro país: X» o «Sin confirmar».

    1. RFC: es mexicana. 2. Domicilio, identificación fiscal o país de la tienda en la plataforma: manda ese país.
    3. Sin nada de eso, sus leyes, su cobertura de envíos o su dominio. 4. Un teléfono con +52, pesos o "S.A. de C.V." solos
    no prueban nada: hacen falta dos. Si las pruebas se contradicen, queda sin confirmar."""
    por_pais: dict[str, dict[str, str]] = {}
    for pais, tipo, detalle in pruebas:
        por_pais.setdefault(pais, {}).setdefault(tipo, detalle)
    mx, otros = por_pais.pop("México", {}), por_pais
    con = lambda tipos: [p for p, d in otros.items() if tipos & d.keys()]
    otro = lambda p: (f"{PAIS_OTRO}: {p}", "; ".join(list(otros[p].values())[:3]))
    duda = lambda que: (PAIS_DUDA, que + ": " + "; ".join(
        [*list(mx.values())[:2], *(x for d in otros.values() for x in list(d.values())[:2])][:5]))
    si = (PAIS_OK, "; ".join(list(mx.values())[:3]))
    if "fiscal" in mx:
        return si
    sede, firme = {"domicilio", "fiscal"}, {"ley", "cobertura", "dominio"}
    if fuera := con(sede):
        return duda("señales de México y de otro país") if "domicilio" in mx else otro(fuera[0])
    if "domicilio" in mx:
        return si
    if fuera := con({"tienda"}):  # una tienda mexicana pudo abrir su cuenta con dirección de Estados Unidos
        return duda("señales de México y de otro país") if firme & mx.keys() else otro(fuera[0])
    fuera = con(firme)
    if fuera and (firme | {"tienda"}) & mx.keys():
        return duda("señales de México y de otro país")
    if "tienda" in mx or firme & mx.keys():
        return si
    if fuera:
        return otro(fuera[0])
    if len(mx) >= 2 and not otros:
        return si
    if not mx and (dos := [p for p, d in otros.items() if len(d) >= 2]):
        return otro(dos[0])
    if mx and otros:
        return duda("señales de México y de otro país")
    return duda("solo hay una señal débil") if mx or otros else (PAIS_DUDA, "el sitio no dice desde dónde opera")

def es_mexicana(pais: str) -> bool:
    return str(pais or "").strip() == PAIS_OK

def _con_codigo_mx(telefono: str, html: str) -> bool:
    """¿El sitio publica ese número con el código de México? Si no se sabe el país, el +52 no se supone."""
    nacional = re.sub(r"\D", "", telefono)[-10:]
    return bool(re.search(r"(?<!\d)52[\s().-]*1?[\s().-]*" + r"[\s().-]*".join(nacional), html))

def _codigo_ajeno(text: str, inicio: int) -> bool:
    """El número que empieza ahí lleva antes el código de otro país: "+57 302 850 6631"."""
    m = re.search(r"\+\s?\(?(\d{1,3})[\s().-]*(?:9[\s().-]*)?$", text[max(0, inicio - 12):inicio])
    return bool(m) and m.group(1) != "52"

def es_buzon_privacidad(email: str) -> bool:
    """Atiende solicitudes de datos personales y puede rechazar ventas. Misma regla que registro-hubspot."""
    usuario = email.partition("@")[0].lower()
    pegado = re.sub(r"[^a-z]", "", usuario)
    return (any(k in pegado for k in ("privacidad", "privacy", "datospersonales", "protecciondedatos", "dataprotection"))
            or bool({"arco", "derechosarco", "datos", "dpo", "pdp"} & set(re.split(r"[^a-z]+", usuario))))

def extract_emails(html: str) -> list[str]:
    """Correos en texto, mailto y los ofuscados por Cloudflare (data-cfemail)."""
    plano = re.sub(r"\\u00[0-9a-f]{2}|%20", " ", unescape(html or ""), flags=re.I)
    found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", plano)
    for cod in re.findall(r"(?:data-cfemail=[\"']|email-protection#)([0-9a-f]{6,})", html or "", re.I):
        datos = bytes.fromhex(cod[:len(cod) // 2 * 2])
        found.append(bytes(b ^ datos[0] for b in datos[1:]).decode("utf-8", "ignore"))
    found = list(dict.fromkeys(e.lower().strip(".") for e in found))
    return [e for e in found if valid_email(e)]

def extract_whatsapp_phones(html: str) -> list[str]:
    """Número de la burbuja de WhatsApp: enlaces wa.me y config del widget.

    Las burbujas (Joinchat, Shopify WhatsApp Chat, Wati, etc.) guardan el
    número en el HTML/JSON: "phone_number":"+52...", "phone":"521...",
    data-phone, wa.me/52..., api.whatsapp.com/send?phone=52...
    """
    found = []
    plano = re.sub(r"%2B", "+", unescape(html or "").replace("\\/", "/").replace("%20", " "), flags=re.I)
    patterns = [
        r"wa\.me/(\+?\d[\d ().-]{8,18}\d)",
        r"whatsapp\.com/send/?\?[^\"'\s>]*?phone=(\+?\d[\d ().-]{8,18}\d)",
        r"whatsapp://send/?\?[^\"'\s>]*?phone=(\+?\d[\d ().-]{8,18}\d)",
        r'"phone_number"\s*:\s*"(\+?\d{10,13})"',
        r'"whatsapp(?:_number|_phone|Number|Phone)?"\s*:\s*"(\+?\d{10,13})"',
        r'"wa_phone"\s*:\s*"(\+?\d{10,13})"',
        r"data-(?:phone|whatsapp|number)=[\"'](\+?\d{10,13})[\"']",
        r'"phone"\s*:\s*"(521\d{10}|52\d{10})"',
        r'"(?:telephone|telefono|celular|mobile)"\s*:\s*"(521\d{10}|52\d{10})"',
    ]
    for pattern in patterns:
        for m in re.finditer(pattern, plano):
            phone = _clean_phone(m.group(1))
            if valid_phone(phone) and phone not in found:
                found.append(phone)
    return found

def extract_phones(html: str, text: str) -> list[str]:
    """Teléfonos de enlaces tel:, JSON-LD y texto con formato claro."""
    raws = [urllib.parse.unquote(x) for x in re.findall(r"href=[\"']tel:([^\"']+)", html, re.I)]
    raws += [str(i["telephone"]) for i in iter_jsonld(html) if i.get("telephone")]
    # En texto solo con contexto o formato claro, para no confundir precios,
    # fechas o códigos con números reales.
    raws += [(m.group(1) or "") + m.group(2) for m in re.finditer(
        r"(?:tel[eé]fono|tel\.?|whatsapp|ll[aá]manos|contacto|celular|m[oó]vil)"
        r"[^0-9+]{0,25}(\+?52[\s.-]?)?(\(?\d{2,3}\)?[\s.-]?\d{3,4}[\s.-]?\d{4})\b", text, re.I)]
    raws += [m.group(0) for m in re.finditer(
        r"\+52[\s.-]?1?[\s.-]?\(?\d{2,3}\)?[\s.-]\d{3,4}[\s.-]\d{4}\b"
        r"|(?<![\d.-])\d{3}[\s.-]\d{3}[\s.-]\d{4}\b|(?<![\d.-])\d{2}[\s.-]\d{4}[\s.-]\d{4}\b", text)
        if not _codigo_ajeno(text, m.start())]
    phones = (_clean_phone(r) for r in raws)
    return list(dict.fromkeys(p for p in phones if valid_phone(p)))

def meta_get(html: str, clave: str) -> str:
    """Contenido de <meta property|name="clave">, en cualquier orden de atributos."""
    for tag in re.findall(r"<meta\b[^>]*>", html or "", re.I):
        if re.search(rf"(?:property|name)=[\"']?{re.escape(clave)}[\"'\s>]", tag, re.I):
            m = re.search(r"content=\"([^\"]*)\"|content='([^']*)'", tag, re.I)
            if m:
                return " ".join(unescape(m.group(1) or m.group(2) or "").split())
    return ""

def dominio_raiz(host: str) -> str:
    """tienda.marca.com.mx -> marca.com.mx (lo que se registra)."""
    partes = host.split(".")
    n = 3 if len(partes) > 2 and partes[-2] in ("com", "org", "net", "gob", "edu", "co") else 2
    return ".".join(partes[-n:])

DNS_TYPES = {"A": 1, "NS": 2, "CNAME": 5, "MX": 15, "TXT": 16}

CRUX_URL = "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/country/mx/{}.csv.gz"

CRUX_CACHE = SCRIPT_DIR / "crux_mx.csv.gz"

_crux_lock, _crux = threading.Lock(), None

def _crux_mx() -> dict[str, int]:
    global _crux
    with _crux_lock:
        if _crux is None:
            if not CRUX_CACHE.exists() or time.time() - CRUX_CACHE.stat().st_mtime > 20 * 86400:
                hoy = datetime.now()
                for atras in range(1, 4):  # la lista de un mes sale a mediados del siguiente
                    mes = (hoy.year * 12 + hoy.month - 1 - atras)
                    try:
                        with urllib.request.urlopen(CRUX_URL.format(f"{mes // 12}{mes % 12 + 1:02d}"),
                                                    timeout=60) as r:
                            datos = r.read()
                        CRUX_CACHE.with_suffix(".tmp").write_bytes(datos)
                        CRUX_CACHE.with_suffix(".tmp").replace(CRUX_CACHE)
                        break
                    except OSError:
                        continue
            _crux = {}
            try:
                with gzip.open(CRUX_CACHE, "rt", encoding="utf-8") as fh:
                    for fila in csv.DictReader(fh):
                        host = fila["origin"].split("://", 1)[-1].split(":")[0]
                        _crux[host] = min(_crux.get(host, 10**9), int(fila["rank"]))
            except (OSError, ValueError, KeyError) as e:
                logging.warning("Sin lista de Chrome MX: %s", e)
        return _crux

def nivel_chrome_mx(host: str) -> int | str:
    """Nivel de tráfico en Chrome MX (1000 = top 1,000); vacío si no está en el top 500,000."""
    base = host.lower().removeprefix("www.")
    crux = _crux_mx()
    return min((crux[h] for h in (base, "www." + base) if h in crux), default="")

def dns_lookup(name: str, qtype: str) -> tuple[int | None, list[str]]:
    """(rcode, registros) por DNS sobre HTTPS; rcode 3 = el dominio no existe."""
    query = urllib.parse.urlencode({"name": name, "type": qtype})
    for url in ("https://cloudflare-dns.com/dns-query", "https://dns.google/resolve"):
        try:
            req = urllib.request.Request(f"{url}?{query}", headers={
                "Accept": "application/dns-json", "User-Agent": "AgenteFenix/1.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.load(r)
            return data.get("Status"), [
                a["data"].strip('"').replace('" "', "").rstrip(".") for a in data.get("Answer", [])
                if a.get("type") == DNS_TYPES[qtype]]
        except (OSError, ValueError, KeyError):
            continue
    return None, []

PIXEL_SIGNATURES = {
    "Meta Pixel": ("connect.facebook.net", "fbq(", "facebook-pixel", "facebook_pixel"),
    "TikTok Pixel": ("analytics.tiktok.com", "ttq.load", "tiktok-pixel"),
    "Google Analytics": ("google-analytics.com", "gtag(", "googletagmanager.com/gtag"),
    "Google Tag Manager": ("googletagmanager.com/gtm", "gtm-"),
    "Pinterest Tag": ("s.pinimg.com", "pintrk"),
    "Snapchat Pixel": ("sc-static.net", "snaptr"),
    "Klaviyo": ("klaviyo",),
    "Microsoft Clarity": ("clarity.ms",),
    "Hotjar": ("hotjar",),
}

GATEWAY_SIGNATURES = {
    "Mercado Pago": ("mercadopago", "mercado pago", "mercado-pago", "mercado_pago"),
    "PayPal": ("paypal",),
    "Stripe": ("stripe.com", "wc-stripe", "wc_stripe", "stripe-payment"),
    "Conekta": ("conekta",),
    "Kueski": ("kueski",),
    "Aplazo": ("aplazo",),
    "OXXO": ("oxxo",),
    "Clip": ("clip.mx", "payclip"),
    "Openpay": ("openpay",),
    "PayU": ("payu", "payulatam"),
    "Shopify Payments": ("shopify payments", "shop_pay", "shoppay", "shopify_pay"),
    "SPEI/transferencia": ("spei", "transferencia bancaria", "transferencia electronica"),
}

TECH_SIGNATURES = {
    "Judge.me": ("judge.me", "jdgm"),
    "Loox": ("loox.io", "loox"),
    "Yotpo": ("yotpo",),
    "Stamped": ("stamped.io",),
    "Joinchat": ("joinchat",),
    "Seedgrow WhatsApp": ("seedgrow",),
    "Crisp": ("crisp.chat",),
    "Intercom": ("intercom.io", "intercomcdn", "intercomsettings"),
    "Tidio": ("tidio",),
    "Hotjar": ("hotjar",),
    "Klaviyo": ("klaviyo",),
    "Mailchimp": ("mailchimp", "chimpstatic", "list-manage.com"),
}

CARRIER_SIGNATURES = {
    "DHL": ("dhl",), "FedEx": ("fedex",), "Estafeta": ("estafeta",),
    "Paquetexpress": ("paquetexpress", "paquete express"), "Redpack": ("redpack",),
    "J&T Express": ("j&t", "jt express"), "99minutos": ("99minutos", "99 minutos"),
    "iVoy": ("ivoy",), "Sendengo": ("sendengo",), "Tres Guerras": ("tres guerras", "tresguerras"),
    "Castores": ("castores",), "Correos de México": ("correos de mexico", "sepomex"),
    "Skydropx": ("skydropx",), "Envia.com": ("envia.com",), "Envíoclick": ("envioclick",),
    "Mercado Envíos": ("mercado envios", "envios de mercado libre"), "iMile": ("imile",),
}

INTEGRATOR_SIGNATURES = {
    "Skydropx": ("skydropx",), "Envia.com": ("envia.com",), "Envíoclick": ("envioclick",),
    "Sendengo": ("sendengo",), "Mienvío": ("mienvio",), "Packlink": ("packlink",),
    "Shippify": ("shippify",), "T1 Envíos": ("t1envios",), "99minutos": ("99minutos",),
    "Melonn": ("melonn",), "Cubbo": ("cubbo",), "iVoy": ("ivoy",),
}

COMPETIDOR_DOMINIO_RE = _competidores_re()

def _has_marker(low: str, marker: str) -> bool:
    """Marcador como palabra: 'dhl' no cuenta dentro de un hash ni 'dan.com' en 'sedan.com'."""
    antes = r"(?<![a-z0-9])" if marker[0].isalnum() else ""
    despues = r"(?![a-z0-9])" if len(marker) <= 5 and marker[-1].isalnum() else ""
    return marker in low and bool(re.search(antes + re.escape(marker) + despues, low))

def _detect_signatures(html: str, signatures: dict) -> list:
    low = normalize(html)
    return [name for name, markers in signatures.items()
            if any(_has_marker(low, m) for m in markers)]

_MONTO = r"\$\s*([0-9][0-9,]*(?:\.\d{1,2})?)(?![0-9,]|\s*(?:usd|dolares|dlls))"

_GRATIS = r"(?:gratis|gratuit[oa]s?|sin costo|free)"

FREE_SHIPPING_PATTERNS = [
    rf"(?:envios?|entregas?|shipping)\b[^$|]{{0,40}}?\b{_GRATIS}\b[^$|]{{0,70}}{_MONTO}",
    rf"\b{_GRATIS}\s+(?:el |tu )?envios?\b[^$|]{{0,60}}{_MONTO}",
    rf"\b{_GRATIS}\s+(?:arriba|a partir|desde|en (?:compras|pedidos))[^$|]{{0,30}}{_MONTO}",
    rf"(?:compras?|pedidos?|minimo)\b[^$|]{{0,40}}{_MONTO}[^$|]{{0,50}}?"
    rf"(?:envios?\b(?:\s+\w+){{0,3}}?\s+{_GRATIS}|{_GRATIS}\s+(?:el |tu )?envio)",
]

_ENVIO = r"(?:envios?|flete|guia|paqueteria|entrega a domicilio)"

_HASTA_MONTO = r"[^$|]{0,60}(?:\|[^$|]{0,15})?"

SHIPPING_PRICE_PATTERNS = [
    rf"\b(?:costo|precio|tarifa|cargo|cuota)s?\s+(?:\w+\s+){{0,3}}?{_ENVIO}\b{_HASTA_MONTO}{_MONTO}",
    rf"\benvios?\s+(?:estandar|standard|express?|expres|terrestre|nacional(?:es)?|local(?:es)?|normal|"
    rf"economico|regular|foraneos?|dhl|fedex|estafeta|a todo mexico)\b{_HASTA_MONTO}{_MONTO}",
    rf"{_MONTO}\s*(?:mxn|pesos|m\.n\.)?\s+(?:de|por|por concepto de|por costo de)\s+(?:el\s+)?{_ENVIO}\b",
    rf"\btarifa\s+(?:fija|plana|unica)\b{_HASTA_MONTO}{_MONTO}",
]

def extract_shipping_details(ship_text: str) -> dict:
    """Dias_de_entrega, Precio_envio, Envio_gratis_desde_mxn y Tipo_servicio.

    Solo lo declarado en el sitio: sin evidencia queda vacío, nunca se inventa.
    `ship_text` trae los bloques separados con ' | '.
    """
    text = normalize(ship_text).translate(str.maketrans("–—", "--"))
    dias = []
    for m in re.finditer(
            r"\b(\d{1,2})(?:\s*(?:-|a|al|o|y)\s*(\d{1,2}))?\s*(dias?|horas|hrs)\b"
            r"(?:\s*(habiles|naturales|laborales))?", text):
        antes, despues = text[max(0, m.start() - 110):m.start()], text[m.end():m.end() + 50]
        # "5 días para devolver" o "reembolso en 10 días" no son tiempos de entrega.
        if re.search(r"reembols|devol|cambio|reclam|garanti|cancel|reposicion|aclaracion|pagar|vigencia|recoge",
                     antes[-80:] + " " + despues) or not re.search(
                r"entreg|envi|lleg|recib|tarda|transito|expres|estandar|paquet", antes + despues):
            continue
        desde, hasta, unidad, tipo = m.groups()
        if hasta and int(hasta) < int(desde) or (unidad.startswith("dia") and int(hasta or desde) > 60):
            continue
        val = (f"{desde} a {hasta}" if hasta else desde) + f" {unidad}" + (f" {tipo}" if tipo else "")
        if val not in dias:
            dias.append(val)
    if any(" a " in d for d in dias):  # el rango describe mejor que un día suelto
        dias = [d for d in dias if " a " in d]
    dias = dias[:3]

    gratis = Counter()
    for pattern in FREE_SHIPPING_PATTERNS:
        for m in re.finditer(pattern, text):
            monto = _num(m.group(1))
            if monto and 100 <= monto <= 50_000:
                gratis[monto] += 1
    precios = []
    for pattern in SHIPPING_PRICE_PATTERNS:
        for m in re.finditer(pattern, text):
            monto = _num(m.group(1))
            if monto and 20 <= monto <= 1500 and not re.search(
                    rf"{_GRATIS}|mayor|minim|superior|arriba|a partir|compra|subtotal|total", m.group(0)):
                precios.append(_entero(monto))
    precios = list(dict.fromkeys(precios))[:3]

    tipos = []
    if re.search(r"(?<!american )(?<!american-)\bexpress?\b(?! checkout)|\b(?:24|48) (?:horas|hrs)|"
                 r"\b1 ?(?:a|-) ?2 dias|dia siguiente|mismo dia", text):
        tipos.append("Express")
    if re.search(r"\bterrestre|\benvio (?:estandar|standard|economico|regular)|\b3 ?(?:a|-) ?[57] dias|"
                 r"\b5 ?(?:a|-) ?7 dias", text):
        tipos.append("Terrestre")
    if dias and not tipos:
        tope = max(int(n) for d in dias for n in re.findall(r"\d+", d))
        tipos.append("Express" if tope <= 2 or "hor" in dias[0] or "hrs" in dias[0] else "Terrestre")
    return {
        "Dias_de_entrega": ", ".join(dias),
        "Precio_envio": precios[0] if len(precios) == 1 else ", ".join(map(str, precios)),
        # El umbral más repetido es el del banner vigente.
        "Envio_gratis_desde_mxn": _entero(gratis.most_common(1)[0][0]) if gratis else "",
        "Tipo_servicio": "/".join(tipos),
    }

def _review_count(html: str) -> int | None:
    """Conteo que deja el widget de reseñas en el HTML; None si no hay widget."""
    counts = [int(n) for n in re.findall(
        r"(?:reviewCount|review_count|ratingCount|data-number-of-reviews|total_reviews|"
        r"data-raters|data-rating-count)[\\\"':= ]+(\d+)", unescape(html or ""))]
    return max(counts) if counts else None

def parse_product(html: str, url: str) -> dict | None:
    """Producto desde JSON-LD (Product/ProductGroup) o, si falta, Open Graph."""
    for item in iter_jsonld(html):
        if not _is_type(item, "Product", "ProductGroup"):
            continue
        variantes = item.get("hasVariant") or []
        variantes = variantes if isinstance(variantes, list) else [variantes]
        offers = item.get("offers") or [v.get("offers") for v in variantes if isinstance(v, dict)]
        offers = [o for o in (offers if isinstance(offers, list) else [offers]) if isinstance(o, dict)]
        offer = offers[0] if offers else {}
        spec = offer.get("priceSpecification") or {}
        spec = spec[0] if isinstance(spec, list) else spec
        spec = spec if isinstance(spec, dict) else {}
        price = next((p for p in (_num(x.get(k)) for x in (offer, spec)
                                  for k in ("price", "lowPrice")) if p), None)
        rating = item.get("aggregateRating")
        rating = rating if isinstance(rating, dict) else {}
        n = _num(rating.get("reviewCount") or rating.get("ratingCount"))
        resenas = item.get("review") or []
        fechas = [str(r["datePublished"])[:10] for r in (
            resenas if isinstance(resenas, list) else [resenas])
            if isinstance(r, dict) and r.get("datePublished")]
        disponibles = " ".join(str(o.get("availability", "")) for o in offers).lower()
        return {
            "title": unescape(str(item.get("name") or "")), "url": url, "price": price,
            "compare_at_price": None,
            "in_stock": "instock" in disponibles if disponibles.strip() else None,
            "reviews_count": int(n) if n is not None else _review_count(html),
            "rating": _num(rating.get("ratingValue")),
            "latest_review_date": max(fechas) if fechas else None,
            "currency": offer.get("priceCurrency") or spec.get("priceCurrency")}
    price = _num(meta_get(html, "product:price:amount") or meta_get(html, "og:price:amount"))
    if price:
        stock = meta_get(html, "product:availability") or meta_get(html, "og:availability")
        return {"title": meta_get(html, "og:title"), "url": url, "price": price,
                "compare_at_price": None,
                "in_stock": stock.lower().replace(" ", "").startswith("instock") if stock else None,
                "reviews_count": _review_count(html), "rating": None, "latest_review_date": None,
                "currency": meta_get(html, "product:price:currency")
                or meta_get(html, "og:price:currency") or None}
    return None

SIMBOLO_MONEDA = {"USD": r"US\s?\$|USD|d[oó]lares", "EUR": r"€|EUR", "GBP": r"£|GBP", "CAD": r"CAD|C\$"}

def moneda_real(moneda: str | None, visible: str, dominio: str) -> str | None:
    """Una tienda .mx que muestra "$" cobra en pesos aunque su plataforma diga USD/EUR/GBP (Shopify o
    WooCommerce mal configurados: gelwatergun.mx decía EUR y aucma.com.mx USD, y sus precios eran pesos)."""
    if not moneda or moneda == "MXN" or not re.search(r"\.mx$", hostname_of(dominio) if "/" in dominio else dominio):
        return moneda
    simbolo = SIMBOLO_MONEDA.get(moneda, re.escape(moneda))
    junto_a_precio = rf"(?:{simbolo})\s?\d|\d[\d.,]*\s?(?:{simbolo})"
    return moneda if re.search(junto_a_precio, visible or "") else "MXN"

def precios_reales(precios: list[float]) -> list[float]:
    """Quita precios de relleno: $9,999,999 en productos sin precio (doto.com.mx), montos de millones
    (briga.mx tenía uno de billones) y un monto redondo repetido en buena parte del catálogo
    (aucma.com.mx ponía $100,000 a todo lo agotado)."""
    nueves = lambda x: len(str(int(x))) >= 5 and set(str(int(x))) == {"9"}
    limpios = [x for x in precios if x < 5_000_000 and not nueves(x)]
    repetido = {x for x in set(limpios) if x >= 10_000 and x % 1_000 == 0
                and limpios.count(x) >= 3 and limpios.count(x) >= 0.3 * len(limpios)}
    return [x for x in limpios if x not in repetido]

def shopify_catalog(base: str) -> list[dict]:
    """Muestra de 50 productos; los 5 primeros son los más vendidos reales."""
    data = _fetch_json(base + "products.json?limit=50")
    catalog = []
    for prod in (data.get("products") or [] if isinstance(data, dict) else []):
        variants = prod.get("variants") or [{}]
        catalog.append({
            "title": prod.get("title", ""), "url": f"/products/{prod.get('handle', '')}",
            "price": _num(variants[0].get("price")),
            "compare_at_price": _num(variants[0].get("compare_at_price")),
            "in_stock": any(v.get("available") for v in variants),
            "reviews_count": None, "rating": None, "latest_review_date": None,
            "is_featured_or_bestseller": False})
    html = _fetch_page(base + "collections/all?sort_by=best-selling")
    # Desde <main>: el menú y el carrito también enlazan productos.
    handles = list(dict.fromkeys(re.findall(
        r"/products/([\w%-]+)", html[html.find("<main"):] if "<main" in html else html)))[:5]
    top = []
    for handle in handles:
        url = f"/products/{handle}"
        prod = next((c for c in catalog if c["url"] == url), None)
        page = parse_product(_fetch_page(base.rstrip("/") + url), url) or {}
        page.pop("currency", None)
        if prod is None:
            if not page.get("title"):
                continue
            prod = page
        else:
            catalog.remove(prod)
            for k in ("reviews_count", "rating", "latest_review_date"):
                prod[k] = page.get(k)
        prod["is_featured_or_bestseller"] = True
        top.append(prod)
    return (top + catalog)[:50]

def woo_catalog(base: str) -> tuple[list[dict], str | None]:
    for endpoint in ("wp-json/wc/store/v1/products?", "?rest_route=/wc/store/v1/products&",
                     "wp-json/wc/store/products?"):
        for orden in ("per_page=50&orderby=popularity&order=desc", "per_page=20"):
            data = _fetch_json(base + endpoint + orden)
            if isinstance(data, list) and data:
                break
        else:
            continue
        catalog, moneda = [], None
        for i, prod in enumerate(data[:50]):
            precios = prod.get("prices") or {}
            escala = 10 ** int(precios.get("currency_minor_unit", 2))
            price, regular = _num(precios.get("price")), _num(precios.get("regular_price"))
            moneda = moneda or precios.get("currency_code")
            catalog.append({
                "title": unescape(prod.get("name", "")), "url": prod.get("permalink", ""),
                "price": price / escala if price else None,
                "compare_at_price": regular / escala if regular and price and regular > price else None,
                "in_stock": bool(prod.get("is_in_stock")),
                "reviews_count": int(prod.get("review_count") or 0),
                "rating": _num(prod.get("average_rating")) or None,
                "latest_review_date": None,
                "is_featured_or_bestseller": i < 5 and "popularity" in orden})
        return catalog, moneda
    return [], None

def pages_catalog(urls: list[str]) -> tuple[list[dict], str | None]:
    """Otras plataformas: lee fichas de producto del sitemap, una por una."""
    # shortcut: 24 fichas y no 50 (Trace pide 20 para confianza Alta), cada una es una página completa; subir si hace falta precisión.
    catalog, moneda = [], None
    for url in urls[:24]:
        prod = parse_product(_fetch_page(url), url)
        if prod:
            moneda = prod.pop("currency") or moneda
            catalog.append(prod | {"is_featured_or_bestseller": False})
    return catalog, moneda

def extract_sales_signals(base: str, home_html: str, ecommerce: str,
                          sitemap_counts: dict, domain: str = "",
                          categoria: str = "", social_count: int = 0,
                          shipping_html: str = "",
                          shop_meta: dict | None = None) -> dict:
    """Señales crudas para estimar ventas/envíos: sitemap completo,
    píxeles, pasarelas, tecnologías y muestra de hasta 50 productos con
    precio, stock y reseñas. No calcula ventas: eso lo hace agente_trace.py
    con estas columnas."""
    html = home_html or ""
    visible = html_text(html, " | ") + " | " + html_text(shipping_html, " | ")
    atributos = " ".join(re.findall(r"\b(?:alt|src|title|aria-label|data-src)=[\"']([^\"']+)",
                                    html + shipping_html, re.I))
    paqueterias = _detect_signatures(visible + " " + atributos, CARRIER_SIGNATURES)
    if re.search(r"(?<!POP )(?<!POP-)(?<!PUSH )(?<!PUSH-)(?<!PIN )\bUPS\b", visible):
        paqueterias.append("UPS")
    integradores = _detect_signatures(html + shipping_html, INTEGRATOR_SIGNATURES)
    tech = _detect_signatures(html, TECH_SIGNATURES)
    if ecommerce and ecommerce not in tech:
        tech.insert(0, ecommerce)
    pasarelas = _detect_signatures(html + shipping_html, GATEWAY_SIGNATURES)
    pixeles = _detect_signatures(html, PIXEL_SIGNATURES)
    # Shopify guarda los identificadores en un JSON escapado, sin el script del píxel.
    for nombre, patron in (("Meta Pixel", r'"pixel_id"\s*:\s*"?\d{13,20}'), ("Google Ads", r"\bAW-\d{6,}\b")):
        if nombre not in pixeles and re.search(patron, unescape(html).replace('\\"', '"')):
            pixeles.append(nombre)
    # Shopify también los carga como "web pixels": {"name":"Meta pixel (migrated)"} en webPixelsConfigList.
    i = html.find("webPixelsConfigList")
    web_pixels = normalize(" ".join(re.findall(r'"name"\s*:\s*"([^"]+)"', html[i:i + 20000]))) if i >= 0 else ""
    for nombre, claves in (("Meta Pixel", ("meta", "facebook")), ("TikTok Pixel", ("tiktok",)),
                           ("Google Ads", ("google ads",)), ("Google Analytics", ("google analytics",)),
                           ("Pinterest Tag", ("pinterest",)), ("Snapchat Pixel", ("snapchat",))):
        if nombre not in pixeles and any(c in web_pixels for c in claves):
            pixeles.append(nombre)
    sig = {
        "Tecnologias": ", ".join(tech),
        "Analalitica_pixeles": ", ".join(pixeles),
        "Pasarelas_pago": ", ".join(pasarelas),
        "Paqueterias": ", ".join(paqueterias),
        "Usa_integrador": "Sí: " + ", ".join(integradores) if integradores else "No detectado",
        "Sitemap_productos": sitemap_counts.get("productos", ""),
        **extract_shipping_details(visible),
    }

    catalog, moneda = [], (shop_meta or {}).get("currency")
    if ecommerce == "Shopify":
        catalog = shopify_catalog(base)
    elif ecommerce in ("WooCommerce", "WordPress"):
        catalog, moneda = woo_catalog(base)
    if not catalog:
        catalog, moneda_fichas = pages_catalog(sitemap_counts.get("urls_productos", []))
        moneda = moneda or moneda_fichas
    if not moneda:
        m = re.search(r"(?:\"(?:currency|priceCurrency)\"\s*:\s*\"|cart_currency=|"
                      r"Shopify\.currency\s*=\s*\{\"active\":\")([A-Z]{3})\b", html)
        moneda = m.group(1) if m else ("MXN" if "MXN" in html else None)
    moneda = moneda_real(moneda, visible, domain)
    moneda_original = moneda
    if moneda == "USD":  # todos los montos se guardan en pesos
        moneda = "MXN"
        for p in catalog:
            for k in ("price", "compare_at_price"):
                p[k] = round(p[k] * MXN_POR_USD, 2) if p.get(k) else p.get(k)
        sig["Precio_envio"] = ", ".join(
            str(_entero(float(x) * MXN_POR_USD)) for x in str(sig["Precio_envio"]).split(", ") if x)
        if sig["Envio_gratis_desde_mxn"]:
            sig["Envio_gratis_desde_mxn"] = _entero(sig["Envio_gratis_desde_mxn"] * MXN_POR_USD)
    sig["Moneda"] = moneda or ""

    titles = [p["title"] for p in catalog if p.get("title")]
    sig["Productos_muestra"] = len(catalog) or ""
    sig["Productos_destacados"] = " | ".join(titles[:5])
    stock = [p["in_stock"] for p in catalog if p["in_stock"] is not None]
    sig["Pct_en_stock"] = round(100 * sum(stock) / len(stock)) if stock else ""
    prices = precios_reales([p["price"] for p in catalog if p["price"] and p["price"] >= 10])
    # Las columnas son _mxn: con otra moneda que no sea USD se dejan vacías y el precio
    # original queda en Estructura_json_ventas.
    en_mxn = prices and moneda in (None, "MXN")
    sig["Precio_promedio_mxn"] = _entero(round(statistics.mean(prices), 2)) if en_mxn else ""
    sig["Precio_mediano_mxn"] = _entero(round(statistics.median(prices), 2)) if en_mxn else ""
    resenas = [p["reviews_count"] for p in catalog if p["reviews_count"] is not None]
    total_home = _review_count(html)
    # El widget de la home suele dar el total de la tienda, mayor que el de la muestra.
    conocidas = ([sum(resenas)] if resenas else []) + ([total_home] if total_home is not None else [])
    sig["Reseñas_total_muestra"] = max(conocidas) if conocidas else ""

    # Estructura JSON mínima ideal del usuario para su algoritmo
    text_home = html_text(html)
    years = [int(y) for y in re.findall(r"(?:©|copyright)[^0-9]{0,20}(20\d\d)", text_home, re.I)]
    script_srcs = list(dict.fromkeys(
        hostname_of(urllib.parse.urljoin(base, src))
        for src in re.findall(r"<script[^>]+src=[\"']([^\"']+)", html, re.I)))
    inline_sigs = [marker for marker in ("fbq('init'", 'fbq("init"', "ttq.load", "gtag('config'",
                                         "Shopify.shop", "pintrk", "snaptr") if marker in html]
    inline_sigs += list(dict.fromkeys(re.findall(
        r"\b(?:AW-\d{6,}|G-[A-Z0-9]{8,12}|GTM-[A-Z0-9]{5,})\b", html)))
    review_widget = next((t for t in tech if t in ("Judge.me", "Loox", "Yotpo", "Stamped")), None)
    estructura = {
        "metadata": {
            "domain": domain,
            "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "copyright_year_detected": max(years) if years else None,
            "detected_currency": moneda,
            "original_currency": moneda_original,
            "inferred_category": categoria or None,
        },
        "sitemap_metrics": {
            "has_sitemap": bool(sitemap_counts.get("total")),
            "total_urls": sitemap_counts.get("total", 0),
            "product_urls_count": sitemap_counts.get("productos", 0),
            "blog_urls_count": sitemap_counts.get("blogs", 0),
            "collection_urls_count": sitemap_counts.get("colecciones", 0),
            "lastmod_dates": sitemap_counts.get("lastmod", [])[:10],
        },
        "tech_and_pixels": {
            "platform": (ecommerce or "").lower() or None,
            "script_srcs": [h for h in script_srcs if h][:40],
            "inline_script_signatures": inline_sigs,
            "payment_gateways_detected": [g.lower().replace(" ", "_") for g in pasarelas],
            "review_widget": review_widget.lower() if review_widget else None,
        },
        "ux_and_performance": {
            "home_html_size_bytes": len(html.encode("utf-8", "ignore")),
            "has_free_shipping_banner": bool(re.search(r"env[ií]os? grat(?:is|uito)", text_home, re.I)),
            "has_search_bar": bool(re.search(
                r'type=["\']search|name=["\']q["\']|placeholder=["\'][^"\']*buscar', html, re.I)),
            "social_links_count": social_count,
        },
        "catalog_sample": [{k: v for k, v in p.items() if k != "title"} for p in catalog],
    }
    sig["Estructura_json_ventas"] = json.dumps(estructura, ensure_ascii=False)
    return sig

PAGE_TOPICS = {
    "contacto": (("contact", "ubicacion", "sucursal"),
                 ("pages/contacto", "pages/contact", "contacto", "contact", "pages/sucursales", "sucursales")),
    "privacidad": (("privacidad", "privacy", "aviso-legal", "legal-notice"),
                   ("policies/privacy-policy", "aviso-de-privacidad", "pages/aviso-de-privacidad",
                    "politica-de-privacidad", "pages/politicas-de-privacidad")),
    "envios": (("envio", "shipping", "entrega"),
               ("policies/shipping-policy", "pages/envios", "envios", "politica-de-envios",
                "pages/politica-de-envios", "politicas-de-envio", "pages/politicas-de-envio",
                "pages/envios-y-devoluciones", "informacion-de-envios")),
    "faq": (("faq", "preguntas"),
            ("preguntas-frecuentes", "pages/preguntas-frecuentes", "pages/faq", "faq")),
    "pagos": (("pago", "payment"), ()),
    "terminos": (("terminos", "terms", "condiciones"),
                 ("policies/terms-of-service", "terminos-y-condiciones", "pages/terminos-y-condiciones")),
    "devoluciones": (("devolucion", "refund", "cambios"),
                     ("policies/refund-policy", "pages/devoluciones", "devoluciones",
                      "cambios-y-devoluciones", "pages/cambios-y-devoluciones")),
    "nosotros": (("nosotros", "about", "quienes", "historia"), ("pages/nosotros", "nosotros")),
}

NOT_INFO_PAGE = re.compile(
    r"/(?:products?|productos?|collections?|product-category|categoria[\w-]*|category|tag|blogs?|cart|"
    r"carrito|checkout|account|my-account|mi-cuenta|author|feed|wp-json|wp-content|cdn)(?:/|$)|"
    r"\.(?:jpe?g|png|webp|gif|svg|pdf|css|js|xml|ico|mp4)$", re.I)

MAX_SEG_POR_LEAD = 240

TEMAS_PAIS = ("contacto", "privacidad", "terminos", "envios", "nosotros")

def topic_of(url: str) -> str:
    path = normalize(urllib.parse.unquote(urllib.parse.urlparse(url).path))
    if NOT_INFO_PAGE.search(path):
        return ""
    return next((t for t, (claves, _) in PAGE_TOPICS.items() if any(k in path for k in claves)), "")

def is_parked(html: str, platform: str) -> bool:
    """Dominio en venta o estacionado.

    Solo páginas casi vacías y sin tienda: un producto 'Coming soon' en una
    tienda viva no la vuelve obsoleta (esa fila se borraría del Sheet).
    """
    visible = html_text(html)
    if len(visible) > 3000 or platform not in ("Custom", "WordPress"):
        return False
    texto = normalize(f"{_title_of(html)} {visible} {html[:20000]}")
    return any(_has_marker(texto, normalize(m)) for m in PARKED_MARKERS)

def read_sitemaps(base: str, robots: str, notas: list) -> dict:
    """Cuenta productos, colecciones, páginas y blogs siguiendo los índices."""
    counts = {"productos": 0, "colecciones": 0, "paginas": 0, "blogs": 0, "total": 0,
              "lastmod": [], "urls_productos": [], "urls_info": []}
    cola = list(dict.fromkeys(re.findall(r"(?im)^\s*sitemap:\s*(https?://\S+)", robots)))
    if not cola:
        cola = [u for n in ("sitemap.xml", "sitemap_index.xml", "wp-sitemap.xml")
                if "<loc" in _fetch_text(u := base + n)][:1]
    vistos, sueltas = set(), []
    while cola and len(vistos) < 60:
        sm = cola.pop(0)
        path = urllib.parse.urlparse(sm).path.lower()
        # Shopify repite el catálogo por idioma (/en/sitemap_products_1.xml)
        if sm in vistos or re.match(r"^/[a-z]{2}(?:-[a-z]{2,4})?/sitemap", path):
            continue
        vistos.add(sm)
        xml = _fetch_text(sm)
        locs = [unescape(u) for u in re.findall(
            r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", xml, re.I)]
        if re.search(r"<sitemap[\s>]", xml, re.I):
            cola += locs
            continue
        counts["total"] += len(locs)
        counts["lastmod"] += sorted(re.findall(r"<lastmod>\s*([0-9-]{10})", xml), reverse=True)[:5]
        counts["urls_info"] += [u for u in locs if topic_of(u)]
        name = path.rsplit("/", 1)[-1]
        if re.search(r"tag|brand|author|users|agentic|taxonomies-category|^category-sitemap", name):
            continue  # etiquetas, autores y categorías del blog
        if re.search(r"product[_-]cat|collection|categor", name):
            counts["colecciones"] += len(locs)
        elif "product" in name:
            counts["productos"] += len(locs)
            counts["urls_productos"] += locs[:30]
        elif "page" in name:
            counts["paginas"] += len(locs)
        elif re.search(r"blog|article|post", name):
            counts["blogs"] += len(locs)
        else:
            sueltas += locs
    for loc in sueltas:  # sitemap único: se clasifica por la ruta de cada URL
        path = urllib.parse.urlparse(loc).path.lower()
        if re.search(r"/(?:products?|productos?)/[^/]+|/p/?$", path):
            counts["productos"] += 1
            counts["urls_productos"].append(loc)
        elif re.search(r"/(?:collections?|categor\w*|product-category)/", path):
            counts["colecciones"] += 1
        elif re.search(r"/blogs?/", path):
            counts["blogs"] += 1
        else:
            counts["paginas"] += 1
    if not counts["total"]:
        notas.append("sin sitemap")
    if cola:
        notas.append("sitemap muy grande: conteo parcial")
    counts["lastmod"] = sorted(set(counts["lastmod"]), reverse=True)
    return counts

def catalog_totals(base: str, ecommerce: str, shop_meta: dict, counts: dict) -> dict:
    """Productos_total exacto (API de la tienda) y categorías con más productos."""
    total, grupos = counts["productos"] or "", []
    if ecommerce == "Shopify":
        total = shop_meta.get("published_products_count") or total
        data = _fetch_json(base + "collections.json?limit=250")
        grupos = [(c.get("title") or "", c.get("products_count") or 0)
                  for c in (data.get("collections") or [] if isinstance(data, dict) else [])]
    elif ecommerce == "WooCommerce":
        resp = _fetch_raw(base + "wp-json/wc/store/v1/products?per_page=1")
        if resp.status == 200:
            total = int(resp.headers.get("X-WP-Total") or 0) or total
        data = _fetch_json(base + "wp-json/wc/store/v1/products/categories?per_page=100")
        grupos = [(unescape(c.get("name") or ""), c.get("count") or 0)
                  for c in (data if isinstance(data, list) else [])]
    grupos = sorted((g for g in grupos if g[1]), key=lambda g: -g[1])[:15]
    return {"Productos_total": total,
            "Colecciones_top": ", ".join(f"{re.sub(r'<[^>]+>', '', n).strip()} ({c})" for n, c in grupos)}

PLATAFORMAS_SKYDROPX = ("shopify", "woocommerce", "tiendanube", "tienda nube", "prestashop",
                        "magento", "wix", "ecwid")

def puntaje_sitio(info: dict, ventas: dict) -> tuple[int, str]:
    """Qué tan buen cliente sería para Skydropx, de 0 a 100, con lo visto en su sitio."""
    if "Skydropx" in f"{ventas.get('Usa_integrador')} {ventas.get('Paqueterias')}":
        return 0, "YA USA SKYDROPX"
    tienda = normalize(info.get("ecommerce") or "")
    total = _num(ventas.get("Productos_total")) or _num(ventas.get("Sitemap_productos")) or 0
    pixeles = str(ventas.get("Analalitica_pixeles") or "")
    integrador = str(ventas.get("Usa_integrador") or "").replace("No detectado", "")
    reglas = [
        (20, tienda or total, f"tienda en línea ({info.get('ecommerce') or 'propia'})"),
        (10, any(p in tienda for p in PLATAFORMAS_SKYDROPX), "plataforma integrable"),
        (15, ventas.get("Paqueterias"), f"envía con {ventas.get('Paqueterias')}"),
        (10, ventas.get("Precio_envio") or ventas.get("Envio_gratis_desde_mxn")
         or ventas.get("Dias_de_entrega"), "publica costo o tiempo de envío"),
        (10, total >= 50, f"{int(total)} productos"),
        (5, total >= 500, "catálogo grande"),
        (10, "Meta" in pixeles or "TikTok" in pixeles or "Google Ads" in pixeles, "paga anuncios"),
        (10, (_num(ventas.get("Reseñas_total_muestra")) or 0) >= 20, "clientes con reseñas"),
        (5, ventas.get("Pasarelas_pago"), "cobra en línea"),
        (5, info.get("correos") or info.get("telefonos"), "contacto directo"),
    ]
    senales = [texto for _, cumple, texto in reglas if cumple]
    if integrador:
        senales.append(f"usa integrador {integrador}")
    return sum(p for p, cumple, _ in reglas if cumple), ", ".join(senales)

def enrich_lead(url: str, domain: str, categoria: str = "", solo_pais: bool = False) -> dict:
    """Scrapea la página pública del lead: home, contacto, privacidad, envíos
    y catálogo.

    Solo datos públicos del negocio. info["obsoleta"] es True si el dominio no
    existe o está en venta (ese lead se elimina y se sustituye).
    info["sin_respuesta"] es True si el sitio no contestó esta vez: puede ser
    un bloqueo o la red, así que nunca borra un lead ya guardado.
    info["pais"] es (Pais_operacion, por qué). Con `solo_pais` lee solo lo necesario para saberlo y no el catálogo.
    """
    inicio = time.monotonic()
    notas: list[str] = []
    info = {"nombre": "", "ecommerce": "", "correos": [], "telefonos": [],
            "estado": "", "direccion": "", **{red: "" for red in SOCIAL_HOSTS},
            "obsoleta": False, "sin_respuesta": False, "ventas": {}, "pais": (PAIS_DUDA, "el sitio no se pudo leer")}

    for base in (f"https://{domain}/", f"https://www.{domain}/", f"http://{domain}/"):
        resp = _fetch_raw(base)
        home_html = _fetch_page(base, resp)
        if home_html:
            break
    else:
        if dns_lookup(dominio_raiz(domain), "NS")[0] == 3:
            info["obsoleta"] = True
            return info
        base = f"https://{domain}/"
        home_html = _fetch_html_playwright(base)
        if not home_html.strip() or _is_block_page(home_html):
            info["sin_respuesta"] = True
            return info
    if resp.status == 200:  # tras redirects (www.), sin repetirlos en cada página
        partes = urllib.parse.urlparse(resp.url)
        base = f"{partes.scheme}://{partes.netloc}/"
    else:
        notas.append(f"el fetch simple falló ({resp.error or resp.status}); se usó navegador")
    info["ecommerce"] = detect_ecommerce(home_html)
    if is_parked(home_html, info["ecommerce"]):
        info["obsoleta"] = True
        return info

    shop_meta = _fetch_json(base + "meta.json") if info["ecommerce"] == "Shopify" else None
    shop_meta = shop_meta if isinstance(shop_meta, dict) else {}
    robots = _fetch_text(base + "robots.txt")
    counts = read_sitemaps(base, robots, notas) if not solo_pais else {"urls_info": []}

    # .mx cuenta como señal; una terminación de otro país, también. El dominio al que redirige manda sobre el del lead.
    pruebas = [(p, "dominio", f"dominio {t}") for t, p in ({".mx": "México"} | TLD_PAIS).items() if hostname_of(base).endswith(t)]
    if pais := _ISO_PAIS.get(str(shop_meta.get("country") or "").upper()):
        pruebas.append((pais, "tienda", f"su tienda está dada de alta en {pais}"))
    if pais := _MONEDA_PAIS.get(str(shop_meta.get("currency") or "").upper()):
        pruebas.append((pais, "moneda", f"cobra en {shop_meta['currency']}"))
    todo_html = []

    emails, phones, whatsapp_phones = [], [], []
    menciones = Counter()  # estados nombrados en contacto y privacidad
    estados_cp = Counter()  # "C.P. 89506" suelto, aunque no haya dirección completa
    region = legal = shipping_html = ""
    paginas = {}

    def absorb(html: str, topic: str) -> None:
        nonlocal region, legal, shipping_html
        text = html_text(html)
        pruebas.extend(x for x in pruebas_pais(html, text) if x not in pruebas)
        todo_html.append(html)
        # "devoluciones" no: ahí el costo y los días son de regresar el producto.
        if topic in ("envios", "faq", "pagos", "terminos"):
            shipping_html += html
        for lista, nuevos in ((emails, extract_emails(html)),
                              (whatsapp_phones, extract_whatsapp_phones(html)),
                              (phones, extract_phones(html, text))):
            lista += [x for x in nuevos if x not in lista]
        for red in SOCIAL_HOSTS:
            info[red] = info[red] or find_social(html, red)
        platform = detect_ecommerce(html)
        if info["ecommerce"] == "Custom" or (info["ecommerce"], platform) == ("WordPress", "WooCommerce"):
            info["ecommerce"] = platform
        if not legal and topic in ("privacidad", "terminos", "contacto"):
            legal = extract_legal_name(text)
        direccion, _, r = extract_address(html, text)
        if direccion:
            antes = normalize(text[:max(0, text.find(direccion[:30]))][-200:])
            mejor = re.search(r"matriz|oficina central|corporativo", antes) or (
                estado_por_cp(direccion) and not estado_por_cp(info["direccion"]))
            if not info["direccion"] or mejor:
                info["direccion"] = direccion
                region = r or region
        if topic in ("contacto", "privacidad"):
            menciones.update(estados_en(text))
        estados_cp.update(filter(None, (estado_por_cp(m.group(0)) for m in re.finditer(_CP, text, re.I))))

    absorb(home_html, "")
    # Cola: página del resultado de Google, enlaces de la home y sitemap.
    pendientes = [url] if urllib.parse.urlparse(url).path.strip("/") else []
    if info["ecommerce"] == "Shopify":
        pendientes += [base + "policies/" + p for p in ("contact-information", "shipping-policy",
                                                        "legal-notice")]
    enlaces = [urllib.parse.urljoin(base, unescape(h))
               for h in re.findall(r"<a\b[^>]*?href=[\"']([^\"'#]+)", home_html, re.I)]
    candidatas = [u for u in dict.fromkeys(enlaces + counts["urls_info"])
                  if hostname_of(u) in (domain, hostname_of(base)) and topic_of(u)]
    temas = {t: v for t, v in PAGE_TOPICS.items() if not solo_pais or t in TEMAS_PAIS}
    for topic in temas:
        pendientes += [u for u in candidatas if topic_of(u) == topic][:3]
    vistas = {base.rstrip("/")}

    def visitar(page_url: str) -> None:
        clave = page_url.split("?")[0].rstrip("/")
        if clave in vistas or time.monotonic() - inicio > MAX_SEG_POR_LEAD:
            return
        if solo_pais and any(tipo in ("domicilio", "fiscal") for _, tipo, _ in pruebas):
            return  # ya se sabe dónde está: no hace falta leer más
        vistas.add(clave)
        html = _fetch_page(page_url)
        if html:
            topic = topic_of(page_url)
            paginas.setdefault(topic or "landing", page_url)
            absorb(html, topic)

    for page_url in pendientes:
        visitar(page_url)
    for topic, (_, rutas) in temas.items():  # rutas comunes no enlazadas
        for ruta in rutas:
            if topic in paginas:
                break
            visitar(base + ruta)
    if time.monotonic() - inicio > MAX_SEG_POR_LEAD:
        notas.append("sitio lento: no se leyeron todas las páginas")
    info["pais"] = decidir_pais(pruebas)
    if solo_pais:
        return info

    info["nombre"] = (legal or meta_get(home_html, "og:site_name")
                      or str(shop_meta.get("name") or "").strip() or name_from_domain(domain))

    def email_rank(e):
        local, _, host = e.partition("@")
        propio = 0 if dominio_raiz(host) == dominio_raiz(domain) else 1 if domain.split(".")[0] in e else 2
        interno = (es_buzon_privacidad(e) or local == "admin"
                   or any(k in local for k in ("datos", "contabilidad", "factura", "legal")))
        return interno, propio, not any(k in local for k in ("contacto", "ventas", "info", "hola", "atencion",
                                                    "clientes", "contact", "support"))

    # "emailventas@x.mx" es "Email" pegado a "ventas@x.mx"
    emails = [e for e in emails if not any(e != o and e.endswith(o) for o in emails)]
    # admin@ solo si es de la tienda: en otro dominio suele ser de quien hizo la plantilla
    emails = [e for e in emails if not e.startswith("admin@") or dominio_raiz(e[6:]) == dominio_raiz(domain)]
    info["correos"] = sorted(emails, key=email_rank)[:4]
    info["telefonos"] = list(dict.fromkeys(  # WhatsApp/móvil antes que 800
        whatsapp_phones + sorted(phones, key=lambda p: p.startswith("+52800"))))[:4]
    if not es_mexicana(info["pais"][0]):  # "3128448599" de una tienda de Colombia no es +52
        junto = unescape(" ".join(todo_html))
        info["telefonos"] = [x for x in info["telefonos"] if _con_codigo_mx(x, junto)]

    meta_mx = shop_meta.get("country") == "MX"
    info["estado"] = next((e for e in (
        estado_por_cp(info["direccion"]),
        *estados_en(region)[:1],
        *estados_en(info["direccion"])[-1:],
        *(estados_cp if len(estados_cp) == 1 else ()),  # con CP de varios estados no se elige
        *(estados_en(str(shop_meta.get("province") or ""))[:1] if meta_mx else ()),
        *(menciones if len(menciones) == 1 else ()),
    ) if e), "")
    if not info["estado"]:
        info["estado"] = next(filter(None, map(estado_por_lada, info["telefonos"])), "")
        if info["estado"]:
            notas.append("Estado inferido por la lada del teléfono")

    ventas = extract_sales_signals(
        base, home_html, info["ecommerce"], counts, domain=domain, categoria=categoria,
        social_count=sum(1 for red in SOCIAL_HOSTS if info[red]),
        shipping_html=shipping_html, shop_meta=shop_meta)
    if ventas["Moneda"] not in ("", "MXN"):
        notas.append(f"precios en {ventas['Moneda']}: columnas _mxn vacías")
    elif json.loads(ventas["Estructura_json_ventas"])["metadata"]["original_currency"] == "USD":
        notas.append(f"la tienda cobra en USD; convertido a MXN a {MXN_POR_USD:g}")
    if not ventas["Productos_muestra"]:
        notas.append("catálogo no público")
    ventas["SEO_descripcion"] = meta_get(home_html, "description")  # solo para deducir la categoría
    ventas.update(catalog_totals(base, info["ecommerce"], shop_meta, counts))
    ventas["Nivel_chrome_mx"] = nivel_chrome_mx(domain)
    titulo = re.search(r"<title[^>]*>(.*?)</title>", home_html, re.I | re.S)
    info["seo_titulo"] = " ".join(unescape(titulo.group(1)).split()) if titulo else ""
    info["senales_ecommerce"] = score_skydropx(info["seo_titulo"], ventas["SEO_descripcion"], base)[1]
    carrito = bool(info["ecommerce"] in PLATAFORMAS_TIENDA or SENALES_CARRITO.search(home_html.lower())
                   or ventas.get("Productos_muestra") or counts.get("productos"))
    info["envia"] = clasificar_envio(
        " ".join((info["nombre"], titulo.group(1) if titulo else "", ventas["SEO_descripcion"])),
        html_text(home_html) + " " + html_text(shipping_html), ventas, carrito,
        bool({"envios", "devoluciones"} & paginas.keys()) or bool(POLITICAS_RE.search(home_html.lower())), domain)
    ventas["Envia_productos"] = info["envia"][0]
    nicho = categoria or inferir_nicho(info["seo_titulo"], " | ".join(str(ventas.get(c) or "") for c in (
        "SEO_descripcion", "Colecciones_top", "Productos_destacados")), domain)
    ventas["Categoria_producto"] = categoria_producto(
        nicho, f"{info['seo_titulo']} {ventas['SEO_descripcion']}", html_text(home_html))
    ventas["Canal_venta"] = canales_venta(
        info["ecommerce"], home_html, html_text(home_html), any(info[r] for r in SOCIAL_HOSTS), carrito)
    if info["envia"][0] != "Sí":
        notas.append(f"envía productos: {info['envia'][0]} ({info['envia'][1]})")
    ventas["Pais_operacion"] = info["pais"][0]
    if not es_mexicana(info["pais"][0]):
        notas.append(f"país: {info['pais'][0]} ({info['pais'][1]})")
    ventas["Notas_scrap"] = "; ".join(notas)
    ventas["Puntaje_skydropx"] = puntaje_sitio(info, ventas)[0]  # Senales_skydropx la escribe Trace
    info["ventas"] = ventas
    return info

def make_row(title, host, url, category, state, score, signals, dork,
             snippet, fecha, enrich=True, info=None):
    if info is None:
        info = enrich_lead(url, host, categoria=category) if enrich else {
            "nombre": "", "ecommerce": "", "correos": [], "telefonos": [],
            "estado": "", "direccion": "", "facebook": "", "instagram": "",
            "tiktok": "", "obsoleta": False}
    if info.get("obsoleta") or info.get("sin_respuesta"):
        return None
    if info.get("envia", ("",))[0] == "No":  # Skydropx solo sirve a quien envía productos
        print(f"  {host} descartado: no envía productos ({info['envia'][1]}).", flush=True)
        return None
    nombre = info["nombre"] or name_from_domain(host)
    correos, telefonos = info["correos"], unir_telefonos(info["telefonos"])
    ventas = info.get("ventas", {})
    if not category:  # modo universal o --sitio: se deduce de lo que vende
        category = inferir_nicho(title, " | ".join(str(ventas.get(c) or "") for c in (
            "SEO_descripcion", "Colecciones_top", "Productos_destacados")) + " | " + snippet, host)
    fila = {
        "Razon social_nombre_comercial": nombre, "Dominio": host,
        "Ecommerce": info["ecommerce"], "Categoria": category,
        "Correo": correos[0] if correos else "", "Correos_adicionales": ", ".join(correos[1:]),
        "Telefono_Whatsapp": telefonos[0] if telefonos else "",
        "Telefonos_adicionales": ", ".join(telefonos[1:]),
        "Estado": info["estado"] or state, "Direccion_completa": info["direccion"],
        "Facebook": info["facebook"], "Instagram": info["instagram"], "Tiktok": info["tiktok"],
        "Url": url, "Señales_ecommerce": signals, "Dork_utilizado": dork,
        "SEO_título": title, "Snippet": snippet,
        "Fecha_scrap": fecha, **ventas,
    }
    return [fila.get(col, "") for col in HEADER]

ARTICULOS_POR_CARRITO = [(300, 1.80), (800, 1.40), (1500, 1.20), (float("inf"), 1.10)]

CR_BASE = dict.fromkeys(("ropa", "moda", "calzado", "ropa_deportiva", "moda_infantil", "lenceria",
                         "ropa_tallas_grandes", "ropa_vintage", "uniformes"), 0.014)

CR_BASE_OTRAS = 0.014

BONO_POR_PAGO_LOCAL, BONO_MAXIMO = 0.08, 0.24

PAGOS_LOCALES = {"Mercado Pago": ("mercado pago",), "Kueski": ("kueski",), "Aplazo": ("aplazo",),
                 "OXXO": ("oxxo",), "SPEI": ("spei",)}

CASTIGO_SIN_RESENAS, CASTIGO_ENVIO_CARO, ENVIO_CARO = 0.08, 0.07, 200

EXPONENTE_TRAFICO, VISITAS_MIN, VISITAS_MAX = 0.75, 15, 20

MULTIPLICADOR_PAUTA = 1.5

VISITAS_POR_NIVEL = {1000: (650_000, 2_060_000), 5000: (93_000, 224_000), 10000: (33_000, 104_000),
                     50000: (2_000, 24_000), 100000: (1_100, 5_500), 500000: (620, 1_800)}

TOPE_FUERA_DEL_TOP = 1_800

REDES_BASE, REDES_EXPONENTE = 2.55, 0.154

REDES_RANGO = (0.37, 2.27)

PESO_REDES_EN_TIENDA = 0.4

SEGUIDORES_GRANDES = 50_000

ALCANCE_POR_PUBLICACION = ((10_000, 0.11), (100_000, 0.07), (float("inf"), 0.05))

PUBLICACIONES_MES, SIN_TRASLAPE = 12, 0.5

CLIC_A_TIENDA = (0.01, 0.015)

PARTE_MENSAJERIA = 0.4

CR_REDES = (0.013, 0.015)

PRODUCTOS_TIPICOS, SEGUIDORES_TIPICOS = 42, 17_000

POCOS_DATOS = "Pocos datos"

TIENDAS_EN_LINEA = (*PLATAFORMAS_SKYDROPX, "vtex", "jumpseller", "squarespace", "bigcommerce")

PUNTOS_POR_VOLUMEN = ((100, 3), (50, 2), (30, 1.5), (15, 1))

PUNTOS_POR_DOLOR, MAX_DOLORES = 0.5, 2

PUNTOS_QUEJAS_CLIENTES = 0.5

PUNTOS_INTEGRABLE = 0.5

CASTIGO_COMPETIDOR = 0.5

CORTE_ALTO, CORTE_MEDIO = 3, 1.5

ENTREGA_LENTA = 7

ALTO, MEDIO, BAJO = "🔥 ALTO POTENCIAL", "⚠️ MEDIO POTENCIAL", "❌ BAJO POTENCIAL"

NO_VERIFICABLE = "NO_VERIFICABLE"

def envia_productos(lead: dict) -> tuple[str, str]:
    """Lo que Fénix vio en el sitio o Muse en sus redes; si no hay dato, se deduce de lo guardado."""
    guardado = str(lead.get("Envia_productos") or "").strip()
    if guardado in ("Sí", "No"):
        return guardado, "según su sitio o sus redes"
    # Sin ver el sitio, la plataforma sola no prueba tienda: hay periódicos marcados WooCommerce sin productos.
    catalogo = bool(_num(lead.get("Productos_total")) or _num(lead.get("Sitemap_productos")))
    return clasificar_envio(
        " ".join(str(lead.get(c) or "") for c in ("Razon social_nombre_comercial", "SEO_título", "Categoria")),
        " ".join(str(lead.get(c) or "") for c in ("Snippet", "Señales_ecommerce")), lead,
        True if catalogo else None, dominio=str(lead.get("Dominio") or ""))

def estimar(lead: dict) -> dict:
    """Fila de COLUMNAS para un lead; sin precio o sin catálogo no inventa números."""
    fila = {"Dominio": lead.get("Dominio", ""),
            "Fecha_calculo": datetime.now().astimezone().isoformat(timespec="seconds")}
    envia, motivo = envia_productos(lead)
    fila["Envia_productos"] = envia
    # Lo que ya está (de Fénix, Muse o el ejecutivo) se respeta; si falta, se deduce de lo guardado.
    titulo = " ".join(str(lead.get(c) or "") for c in ("Razon social_nombre_comercial", "SEO_título"))
    texto = " ".join(str(lead.get(c) or "") for c in ("Snippet", "Productos_destacados", "Productos_muestra"))
    nicho = resolver_nicho(str(lead.get("Categoria") or "")) or inferir_nicho(titulo, texto, str(lead.get("Dominio") or ""))
    fila["Categoria_producto"] = str(lead.get("Categoria_producto") or "").strip() or categoria_producto(nicho, titulo, texto)
    # Productos_total viene de la tienda; el sitemap puede repetir el catálogo por idioma.
    productos = _num(lead.get("Productos_total")) or _num(lead.get("Sitemap_productos"))
    precio = _num(lead.get("Precio_mediano_mxn"))  # Fénix ya convirtió los USD
    tienda = bool(productos) or any(p in normalize(str(lead.get("Ecommerce", ""))) for p in TIENDAS_EN_LINEA)
    redes = [r for r in ("Instagram", "Facebook", "Tiktok") if str(lead.get(r) or "").strip()]
    # Opciones de HubSpot; se suman a las que ya escribieron Fénix, Muse o el ejecutivo.
    fila["Canal_venta"] = unir_canales(lead.get("Canal_venta"), canales_venta(
        str(lead.get("Ecommerce") or ""), redes=bool(redes), tienda=tienda))
    if envia != "Sí":  # solo se calcula a quien envía: tráfico o catálogo sin envíos no son envíos
        return fila | {"Confianza": "Sin datos", "Como_se_calculo": f"No se calcula: {motivo}"}
    if not tienda and redes:
        return fila | _solo_redes(lead, redes)
    nivel = int(_num(lead.get("Nivel_chrome_mx")) or 0)
    pauta = any(p in str(lead.get("Analalitica_pixeles", "")) for p in
                ("Meta Pixel", "TikTok Pixel", "Pinterest Tag", "Snapchat Pixel", "Google Ads"))
    if nivel in VISITAS_POR_NIVEL:
        visitas = list(VISITAS_POR_NIVEL[nivel])
        como_trafico = f"visitas del top {nivel:,} en Chrome MX"
    elif productos:
        trafico = productos ** EXPONENTE_TRAFICO * (MULTIPLICADOR_PAUTA if pauta else 1)
        visitas = [min(trafico * v, TOPE_FUERA_DEL_TOP) for v in (VISITAS_MIN, VISITAS_MAX)]
        como_trafico = (f"fuera del top de Chrome MX: {int(productos)}^{EXPONENTE_TRAFICO}"
                        f"×{VISITAS_MIN}-{VISITAS_MAX}" + (f"×{MULTIPLICADOR_PAUTA} por píxel de anuncios"
                                                          if pauta else " sin pauta")
                        + f", tope {TOPE_FUERA_DEL_TOP:,}")
    else:
        visitas = None
    if not visitas:
        return fila | {"Confianza": "Sin datos", "Como_se_calculo": "Falta productos o nivel en Chrome MX"}
    # Sin precio (catálogo en JavaScript, Magento, VTEX) igual hay pedidos = visitas × conversión;
    # solo la facturación necesita el ticket, así que esa queda vacía.
    articulos = next(x for tope, x in ARTICULOS_POR_CARRITO if precio < tope) if precio else None
    aov = precio * articulos if precio else None

    categoria = normalize(str(lead.get("Categoria", ""))).strip()
    cr_base = CR_BASE.get(categoria, CR_BASE_OTRAS)
    pagos = _detect_signatures(str(lead.get("Pasarelas_pago", "")), PAGOS_LOCALES)
    bono = 1 + min(BONO_MAXIMO, BONO_POR_PAGO_LOCAL * len(pagos))
    castigo, motivos = 1.0, []
    if not _num(lead.get("Reseñas_total_muestra")):
        castigo -= CASTIGO_SIN_RESENAS
        motivos.append("sin reseñas")
    # "160, 80" trae varias tarifas: cuenta la más barata.
    tarifas = _tarifas(lead)
    if tarifas and min(tarifas) >= ENVIO_CARO:
        gratis_desde = _num(lead.get("Envio_gratis_desde_mxn"))
        if aov and (not gratis_desde or gratis_desde > aov):
            castigo -= CASTIGO_ENVIO_CARO
            motivos.append(f"envío de ${min(tarifas):,.0f}")
    cr = cr_base * bono * castigo

    pedidos = [v * cr for v in visitas]
    seg = _seguidores(lead)
    clientes = PESO_REDES_EN_TIENDA * REDES_BASE * (seg + 1) ** REDES_EXPONENTE if seg is not None else 0
    embudo, alto = _embudo_redes(seg) if seg is not None else (0, 0)
    por_redes = max(clientes, embudo)
    pedidos = [pedidos[0] + por_redes, pedidos[1] + max(por_redes, alto)]
    whatsapp = "whatsapp" in normalize(f"{lead.get('Canal_venta', '')} {lead.get('Tecnologias', '')}")
    if whatsapp:
        pedidos[1] /= 1 - PARTE_MENSAJERIA
    if seg is not None:
        como_trafico += (f"; + redes: mayor de {PESO_REDES_EN_TIENDA}×{REDES_BASE}×({int(seg):,} seguidores + 1)"
                         f"^{REDES_EXPONENTE} = {clientes:.0f} y embudo = {embudo:.0f} pedidos (alto {max(por_redes, alto):.0f})")
    if whatsapp:
        como_trafico += f"; vende por WhatsApp: el máximo sube ÷{1 - PARTE_MENSAJERIA:g} (pedidos por chat)"
    factura = [p * aov for p in pedidos] if aov else None

    # Mide qué tan completos están los datos, no qué tan exacta es la estimación.
    faltan = [texto for falta, texto in (
        (categoria not in CR_BASE, "conversión propia de la categoría"),
        (not _num(lead.get("Productos_total")), "total real de productos"),
        (not precio, "precio de sus productos"),
        ((_num(lead.get("Productos_muestra")) or 0) < min(20, productos or 0), "muestra de 20 productos"),
    ) if falta]
    return fila | {
        "Visitas_mes_min": round(visitas[0]), "Visitas_mes_max": round(visitas[1]),
        "Pedidos_mes_min": round(pedidos[0]), "Pedidos_mes_max": round(pedidos[1]),
        "Envios_mes_estimados": round(sum(pedidos) / 2),  # un pedido = un envío
        "Facturacion_mes_min_mxn": round(factura[0]) if factura else "",
        "Facturacion_mes_max_mxn": round(factura[1]) if factura else "",
        "AOV_mxn": round(aov, 2) if aov else "", "CR_pct": round(cr * 100, 2), "Productos_usados": int(productos or 0),
        "Confianza": ("Alta", "Media", "Baja", "Muy baja", "Muy baja")[len(faltan)],
        "Como_se_calculo": (
            (f"AOV ${precio:,.0f}×{articulos}; " if precio else "sin precio: no hay facturación; ") + f"CR {cr_base:.1%}"
            f"×{bono:.2f} ({', '.join(pagos) or 'sin pagos locales'})"
            f"×{castigo:.2f} ({', '.join(motivos) or 'sin castigos'}); "
            f"{como_trafico}"
            + (f"; para Alta falta: {', '.join(faltan)}" if faltan else "")),
    }

def completar_con_pocos_datos(lead: dict, fila: dict) -> dict:
    """La fila ya calculada y auditada, siempre con un número en Envios_mes_estimados.

    Solo actúa si estimar() no pudo: repite la misma fórmula con el catálogo y los seguidores típicos de la base donde
    falten. No toca el veredicto: sigue BAJO hasta tener datos, y Razon_breve dice que el número es de pocos datos."""
    if fila.get("Envios_mes_estimados") is not None:
        return fila
    if fila.get("Envia_productos") == "No":
        return fila | {"Envios_mes_estimados": 0}
    supuesto, puestos = dict(lead) | {"Envia_productos": "Sí"}, []
    if any(str(lead.get(r) or "").strip() for r in ("Instagram", "Facebook", "Tiktok")) and _seguidores(lead) is None:
        supuesto["Seguidores_instagram"] = SEGUIDORES_TIPICOS
        puestos.append(f"{SEGUIDORES_TIPICOS:,} seguidores")
    calculo = estimar(supuesto)
    if calculo.get("Envios_mes_estimados") is None:
        supuesto["Productos_total"] = PRODUCTOS_TIPICOS
        puestos.append(f"{PRODUCTOS_TIPICOS} productos")
        calculo = estimar(supuesto)
    envios = calculo["Envios_mes_estimados"]
    aviso = f"~{envios:,} envíos/mes estimados con pocos datos: confírmalos antes de invertir tiempo"
    razon = str(fila.get("Razon_breve") or "")
    razon = aviso if not razon or razon.startswith("Sin estimación de envíos") else f"{razon}; {aviso}"
    return fila | {c: calculo[c] for c in ("Envios_mes_estimados", "Pedidos_mes_min", "Pedidos_mes_max")} | {
        "Confianza": POCOS_DATOS, "Razon_breve": razon,
        "Como_se_calculo": f"pocos datos, se usó lo típico de la base ({', '.join(puestos)}): {calculo['Como_se_calculo']}"}

def _seguidores(lead: dict) -> float | None:
    """Seguidores de su red más grande."""
    # shortcut: la fórmula se calibró con Instagram; Facebook y TikTok se usan igual. Recalibrar con clientes reales.
    return max((s for r in ("instagram", "facebook", "tiktok") if (s := _num(lead.get(f"Seguidores_{r}")))), default=None)

def _embudo_redes(seg: float) -> tuple[float, float]:
    """Pedidos al mes por redes (central, alto) = seguidores × alcance × publicaciones × clic × conversión."""
    alcance = next(a for hasta, a in ALCANCE_POR_PUBLICACION if seg < hasta)
    vistos = seg * alcance * PUBLICACIONES_MES * SIN_TRASLAPE
    central = vistos * CLIC_A_TIENDA[0] * CR_REDES[0]
    return central, vistos * 1.4 * CLIC_A_TIENDA[1] * CR_REDES[1]

def _solo_redes(lead: dict, redes: list[str]) -> dict:
    """Envíos de un negocio sin tienda en línea, por los seguidores de su red más grande."""
    seg = _seguidores(lead)
    if seg is None:  # sin seguidores no hay con qué estimar: un número por fórmula no es un dato
        return {"_solo_redes": True, "Confianza": "Sin datos",
                "Como_se_calculo": f"solo redes ({', '.join(redes)}) sin seguidores: Muse debe llenarlos"}
    clientes = REDES_BASE * (seg + 1) ** REDES_EXPONENTE
    embudo, alto = _embudo_redes(seg)
    envios = max(clientes, embudo)  # el embudo solo gana en cuentas enormes, donde la fórmula se queda plana
    return {"_solo_redes": True, "Envios_mes_estimados": round(envios),
            "Pedidos_mes_min": round(envios * REDES_RANGO[0]),
            "Pedidos_mes_max": round(max(envios * REDES_RANGO[1], alto)),
            "Confianza": "Baja",
            "Como_se_calculo": f"solo redes: mayor de {REDES_BASE}×({int(seg):,} seguidores + 1)^{REDES_EXPONENTE} "
                               f"= {clientes:.0f} y embudo de redes = {embudo:.0f} ({', '.join(redes)}); "
                               f"sin visitas ni facturación"}

QUEJAS = (
    ("paquetes dañados", r"da[ñn]ad|\brot[oa]s?\b|quebrad|aplastad|lleg[oó] (mal|abiert)",
     "protección del envío y paqueterías con mejor manejo de paquetes",
     "Pregúntale cuántos pedidos repone al mes por daño y quién paga la reposición."),
    ("pedidos que no llegan o se pierden", r"no (me )?(ha )?lleg|nunca lleg|sigo esperando|robad|extravi|perdi[oó]|incomplet|sin (la )?entrega",
     "protección contra robo y extravío, con rastreo de cada guía",
     "Pregúntale cuántos paquetes se le pierden al mes y si la paquetería se los paga."),
    ("entregas tardadas", r"tard|demor|semanas|\bmes\b|lent[oa]|retras",
     "servicios express y día siguiente, y elegir la paquetería más rápida por zona",
     "Pregúntale qué paquetería usa a las zonas lentas y si ofrece envío express."),
    ("clientes sin información de su pedido", r"gu[ií]a|rastreo|seguimiento|no (me )?contestan|no responden|no (he tenido|tengo) respuesta",
     "rastreo automático y avisos al cliente en cada paso del envío",
     "Pregúntale cuántos mensajes de '¿dónde está mi pedido?' recibe al día."),
    ("cambios y devoluciones difíciles", r"devoluci|devolver|regresar|reenvi|cambio de talla|talla (equivocada|incorrecta)|mandaron mal|me (llego|mandaron) (otr|equivoc)",
     "guías de devolución para que el cliente regrese o cambie su pedido sin pagar el envío",
     "Pregúntale cuántos cambios y devoluciones tiene al mes y quién paga ese envío."),
    ("envío caro", r"env[ií]o (muy |bien )?car|cobran mucho (de|por) env|caro el env",
     "tarifas preferenciales en sus envíos",
     "Pregúntale cuánto paga por guía y cuánto le cobra al cliente."),
)

def fuentes_de(texto: str) -> list[str]:
    """Dónde encontró Muse las quejas: el prefijo "Fuente:" de cada una ("Google Maps: ...")."""
    return list(dict.fromkeys(m.group(1).strip() for c in str(texto or "").split(" | ")
                              if (m := re.match(r"\s*([^:]{2,25}):", c))))

def quejas_de(texto: str) -> list[tuple[str, int, str, str]]:
    """(queja, cuántos comentarios, ayuda, pregunta) de los comentarios que Muse copió, separados por " | "."""
    # "Revisado AAAA-MM-DD: sin quejas" es la marca de Muse de que ya buscó: no es un comentario.
    comentarios = [normalize(c) for c in str(texto or "").split(" | ")
                   if c.strip() and not normalize(c).lstrip().startswith("revisado")]
    return [(nombre, n, ayuda, pregunta) for nombre, patron, ayuda, pregunta in QUEJAS
            if (n := sum(bool(re.search(patron, c)) for c in comentarios))]

def _tarifas(lead: dict) -> list[float]:
    """Precio_envio trae una o varias tarifas: "160, 80"."""
    return [t for t in map(_num, str(lead.get("Precio_envio") or "").split(", ")) if t]

def auditar(lead: dict, fila: dict) -> dict:
    """Veredicto, razón, dolor y confianza por dato, con lo que Fénix vio en el sitio.

    Las señales de dolor salen de la política de envíos y de las quejas que Muse copió de sus redes y
    reseñas (Quejas_clientes); las de los clientes van primero porque son la evidencia más fuerte."""
    def dato(columna):
        return str(lead.get(columna) or "").strip()
    tienda = normalize(dato("Ecommerce"))
    paqueterias = [p for p in dato("Paqueterias").split(", ") if p]
    integrador = dato("Usa_integrador").replace("No detectado", "").removeprefix("Sí: ")
    tarifas, gratis = _tarifas(lead), _num(lead.get("Envio_gratis_desde_mxn"))
    aov, envios = fila.get("AOV_mxn"), fila.get("Envios_mes_estimados")

    # Dolor: lo que dicen sus clientes en redes y lo que se ve en su política de envíos, con qué preguntarle.
    quejas = quejas_de(lead.get("Quejas_clientes"))
    fuentes = ", ".join(fuentes_de(lead.get("Quejas_clientes"))) or "reseñas o redes"
    dolor = [(f"clientes reportan {q}", f"Sus clientes reportan {q} en {fuentes} ({n} comentario{'s' * (n > 1)}). "
              f"{pregunta}") for q, n, _, pregunta in quejas]
    if tarifas and min(tarifas) >= ENVIO_CARO:
        dolor.append((f"envío caro (${min(tarifas):,.0f})", f"Envío caro: su tarifa más barata es ${min(tarifas):,.0f} "
                      f"(arriba de ${ENVIO_CARO} frena compras; está en su página de envíos). Pregúntale cuánto paga por guía."))
    if gratis and aov and gratis > aov:
        dolor.append((f"envío gratis difícil (desde ${gratis:,.0f})", f"Envío gratis difícil: lo da desde ${gratis:,.0f} y su "
                      f"ticket promedio es ${aov:,.0f}; la mayoría de sus compras paga envío. Pregúntale si lo bajaría con guías más baratas."))
    dias = [int(n) for tramo in dato("Dias_de_entrega").split(", ") if "dia" in normalize(tramo)
            for n in re.findall(r"\d+", tramo)]
    if dias and max(dias) > ENTREGA_LENTA:
        dolor.append((f"entrega lenta (hasta {max(dias)} días)", f"Entrega lenta: promete hasta {max(dias)} días "
                      f"(más de {ENTREGA_LENTA} genera quejas y cancelaciones). Pregúntale qué servicio usa y si quiere express."))

    compatible = any(p in tienda for p in TIENDAS_EN_LINEA)
    plataforma = dato("Ecommerce")
    redes = bool(fila.get("_solo_redes"))
    ayuda = [a for _, _, a, _ in quejas] + [texto for cumple, texto in (  # de lo más a lo menos fuerte
        (tarifas and min(tarifas) >= ENVIO_CARO and not any(q[0] == "envío caro" for q in quejas),
         f"tarifas preferenciales para bajar su envío de ${min(tarifas or [0]):,.0f}"),
        (gratis and aov and gratis > aov, f"guías más baratas para bajar su mínimo de envío gratis (${gratis or 0:,.0f})"),
        (dias and max(dias) > ENTREGA_LENTA and not any(q[0] == "entregas tardadas" for q in quejas),
         "servicios express y día siguiente"),
        (compatible and not integrador, f"integración con {plataforma}: guías automáticas desde sus pedidos"),
        (integrador and "skydropx" not in normalize(integrador), f"comparar tarifas contra {integrador} (migración)"),
        (not compatible and not redes and plataforma, "API para conectar su tienda propia"),
        (redes, "generar guías desde el panel, sin tener tienda en línea"),
        (len(paqueterias) == 1, f"más paqueterías para cubrir zonas y tener respaldo (hoy solo {paqueterias[0] if paqueterias else ''})"),
        (len(paqueterias) > 1 and not integrador, f"un solo panel para sus {len(paqueterias)} paqueterías"),
        ((envios or 0) >= 100, "volumen para negociar tarifas"),
        ((envios or 0) >= 1000, "perfil Enterprise: API, webhooks y reglas automáticas de paquetería"),
    ) if cumple]

    puntaje = _num(lead.get("Puntaje_skydropx"))
    envia, motivo_envio = envia_productos(lead)
    if envia == "No":
        veredicto, razones = BAJO, [f"No entra como cliente de Skydropx: no vende productos con envío por "
                                    f"paquetería ({motivo_envio})"]
    elif envia != "Sí":
        veredicto, razones = BAJO, [f"No entra como cliente de Skydropx hasta confirmar que envía productos ({motivo_envio})"]
    elif "skydropx" in normalize(f"{integrador} {dato('Paqueterias')}"):
        veredicto, razones = BAJO, ["Ya es cliente de Skydropx"]
    elif envios is None:
        veredicto, razones = BAJO, ["Sin estimación de envíos: confírmalos antes de invertir tiempo"]
    else:
        puntos = next((p for desde, p in PUNTOS_POR_VOLUMEN if envios >= desde), 0)
        puntos += PUNTOS_POR_DOLOR * min(len(dolor), MAX_DOLORES)
        puntos += PUNTOS_INTEGRABLE * (compatible and not integrador) - CASTIGO_COMPETIDOR * bool(integrador)
        nivel = lambda pts: ALTO if pts >= CORTE_ALTO else MEDIO if pts >= CORTE_MEDIO else BAJO
        sin_muse = nivel(puntos - PUNTOS_POR_DOLOR * min(len(dolor), MAX_DOLORES)  # el veredicto sin lo de Muse
                         + PUNTOS_POR_DOLOR * min(len(dolor) - len(quejas), MAX_DOLORES))
        puntos += PUNTOS_QUEJAS_CLIENTES * bool(quejas)
        veredicto = nivel(puntos)
        razones = [f"~{envios:,} envíos/mes"]
        seg = _seguidores(lead)
        if seg and seg >= SEGUIDORES_GRANDES:  # no suma puntos: solo pide confirmar el volumen en la llamada
            razones.append(f"tiene {seg / 1000:,.0f} mil seguidores: pregúntale cuántos pedidos le llegan por redes "
                           f"y WhatsApp, puede enviar más de lo estimado")
        if quejas:
            razones.append(f"Muse encontró quejas de sus clientes en {fuentes}: "
                           + ", ".join(q for q, *_ in quejas[:MAX_DOLORES])
                           + (f" (sube de {sin_muse.split()[1]} a {veredicto.split()[1]})" if veredicto != sin_muse else ""))
        elif dolor:
            razones.append("le duele: " + ", ".join(corto for corto, _ in dolor[:MAX_DOLORES]))
        if integrador:
            razones.append(f"ya usa {integrador}: venta de migración")
        elif compatible:
            razones.append(f"{plataforma} sin integrador: se conecta fácil")
        elif puntaje is not None:
            razones.append(f"puntaje {puntaje:.0f}/100")
    inferido_por_lada = "lada" in dato("Notas_scrap")
    confianza = {
        "plataforma": "Alto" if tienda and tienda != "custom" else "Bajo",
        "cedis": "Bajo" if not dato("Estado") or inferido_por_lada
        else "Alto" if dato("Direccion_completa") else "Medio",
        "paqueterias": "Alto" if paqueterias else "Bajo",
        "servicio": "Bajo" if not dato("Tipo_servicio") else "Alto" if dias else "Medio",
        # Con varias tarifas no se sabe cuál aplica a CDMX.
        "precio": "Alto" if len(tarifas) == 1 else "Medio" if tarifas or gratis else "Bajo",
        "volumen": "Medio" if fila.get("Confianza") == "Alta" and (_seguidores(lead) or 0) < SEGUIDORES_GRANDES
        else "Bajo",  # siempre es inferido; con muchos seguidores la web puede no reflejar todo lo que vende
        "integrador": "Alto" if integrador else "Bajo",
        "dolor": "Alto" if quejas else "Medio" if len(dolor) > 1 else "Bajo",  # quejas reales = evidencia directa
    }
    return {
        "Veredicto_fit_skydropx": veredicto, "Razon_breve": "; ".join(razones[:3]),
        "Senales_skydropx": "; ".join(ayuda[:4]),
        "Senales_dolor": " | ".join(largo for _, largo in dolor) if dolor else NO_VERIFICABLE,
        "Confianza_por_dato": ", ".join(f"{k}:{v}" for k, v in confianza.items()),
    }

def ficha(lead: dict, fila: dict) -> str:
    """La tabla de auditoría y el bloque de veredicto que entregaba la skill."""
    sitio = lead.get("Url") or f"https://{lead.get('Dominio', '')}/"
    confianza = dict(x.split(":") for x in fila["Confianza_por_dato"].split(", "))
    envios, gratis = fila.get("Envios_mes_estimados"), _num(lead.get("Envio_gratis_desde_mxn"))
    precio = " / ".join(f"${t:,.0f}" for t in _tarifas(lead))
    if precio:
        precio += " (tarifa publicada, sin confirmar para CDMX)"
    if gratis:
        precio = f"{precio}; gratis desde ${gratis:,.0f}".removeprefix("; ")
    estado = lead.get("Estado")
    if estado and "lada" in str(lead.get("Notas_scrap") or ""):
        estado = f"Inferido: {estado}, por la lada del teléfono"
    integrador = str(lead.get("Usa_integrador") or "").replace("No detectado", "")
    filas = (
        ("1. Plataforma CMS", lead.get("Ecommerce"), sitio, "plataforma"),
        ("2. Ubicación del CEDIS (Estado)", estado, sitio, "cedis"),
        ("3. Paqueterías principales", lead.get("Paqueterias"), sitio, "paqueterias"),
        ("4. Tipo de servicio (Express/Terrestre)", " · ".join(
            str(lead[c]) for c in ("Tipo_servicio", "Dias_de_entrega") if lead.get(c)), sitio, "servicio"),
        ("5. Precio de envío estimado (a CDMX)", precio, sitio, "precio"),
        ("6. Volumen estimado (envíos/mes)", f"Inferido: ~{envios:,} ({fila['Pedidos_mes_min']:,}-"
         f"{fila['Pedidos_mes_max']:,})" if envios is not None else "", fila["Como_se_calculo"], "volumen"),
        ("7. ¿Usa integrador tipo Skydropx/Envia?", integrador, sitio, "integrador"),
        ("8. Señales de dolor logístico (reseñas negativas)", fila["Senales_dolor"].replace(NO_VERIFICABLE, ""), sitio, "dolor"),
    )
    lineas = [f"## {lead.get('Dominio', '')}", "", "| Variable | Hallazgo | Fuente Exacta | Nivel de Confianza |",
              "|---|---|---|---|"]
    for variable, hallazgo, fuente, clave in filas:
        celdas = (variable, hallazgo or NO_VERIFICABLE, fuente if hallazgo else "-", confianza[clave])
        lineas.append("| " + " | ".join(str(c).replace("|", "/") for c in celdas) + " |")
    return "\n".join(lineas + ["", "### Fit para Skydropx", f"**Veredicto:** {fila['Veredicto_fit_skydropx']}",
                               "**Razón breve:**", *(f"- {r}" for r in fila["Razon_breve"].split("; "))])

# ── Trace ejecutivo: un sitio a la vez ──
import contextlib


# Lo que Muse completa con su navegador, igual que en el flujo del administrador (columnas de Base global).
EXTRAS = ("Seguidores_instagram", "Seguidores_facebook", "Seguidores_tiktok", "Quejas_clientes", "Canal_venta", "Envia_productos")


def calcular(sitio: str, extras: dict | None = None, categoria: str = "") -> dict:
    """Scrapea un solo sitio público y calcula envíos, facturación y veredicto. No busca leads ni escribe en ningún lado."""
    host = hostname_of(sitio)
    if not host or "." not in host:
        raise ValueError(f"«{sitio}» no parece un sitio web (ej. tienda.com.mx).")
    url = sitio if "://" in sitio else f"https://{host}/"
    fila = make_row("", host, url, categoria, "", 0, "", "", "",
                    datetime.now().astimezone().isoformat(timespec="seconds"))
    if fila is None:
        raise LookupError(f"{host} no responde, no existe o está en venta.")
    lead = dict(zip(HEADER, fila))
    for clave, valor in (extras or {}).items():
        if valor in (None, ""):
            continue
        if clave == "Canal_venta":  # los canales se suman, como en el flujo del administrador
            lead[clave] = unir_canales(lead.get(clave, ""), valor)
        elif clave == "Envia_productos":  # lo que Muse vio solo manda si el scrapeo no pudo confirmarlo
            if lead.get(clave) == "Sin confirmar" and valor in ("Sí", "No"):
                lead[clave] = valor
        else:
            lead[clave] = valor
    calculo = estimar(lead)
    calculo = completar_con_pocos_datos(lead, calculo | auditar(lead, calculo))
    # El script no abre redes sociales: las que encontró sin seguidores las tiene que revisar Muse con su navegador.
    pendientes = [lead[r] for r in ("Instagram", "Facebook", "Tiktok")
                  if lead.get(r) and not lead.get(f"Seguidores_{r.lower()}")]
    return {"lead": lead, "calculo": calculo, "redes_para_muse": pendientes}


# Hospedajes compartidos: su dominio raíz es de la plataforma, no de la tienda.
HOSPEDAJES = {"myshopify.com", "mitiendanube.com", "lojavirtualnuvem.com.br", "wixsite.com", "wordpress.com", "blogspot.com",
              "webflow.io", "square.site", "mercadoshops.com.mx", "mercadolibre.com.mx", "amazon.com.mx", "empretienda.com.ar",
              "kyte.site", "negocio.site", "business.site", "linktr.ee", "beacons.ai", "google.com", "vtexcommercestable.com.br"}
HOST_RED = re.compile(r"(?:^|\.)(?:" + "|".join(SOCIAL_HOSTS.values()) + r")$")


def recibe_correo(dominio: str) -> bool | None:
    """¿El dominio tiene servidor de correo (MX)? None si no se pudo comprobar. No envía nada ni prueba buzones."""
    rcode, registros = dns_lookup(dominio, "MX")
    if rcode not in (0, 3):
        return None
    # "0 ." es la forma oficial de decir "este dominio no recibe correo"; dns_lookup le quita el punto
    return any(len(r.split()) > 1 and r.split()[1] != "." for r in registros)


def buscar_correo(sitio: str) -> dict:
    """Busca el correo publicado en UN sitio. No calcula envíos, no infiere direcciones y no escribe en ningún lado."""
    host = hostname_of(sitio)
    if not host or "." not in host:
        raise ValueError(f"«{sitio}» no parece un sitio web (ej. tienda.com.mx).")
    if HOST_RED.search(host):
        raise ValueError(f"{host} es una red social: este script no la abre.")
    raiz = dominio_raiz(host)
    propio = raiz not in HOSPEDAJES
    info = enrich_lead(sitio if "://" in sitio else f"https://{host}/", host)
    correos = []
    for correo in info["correos"]:
        dominio = correo.rpartition("@")[2]
        tipo = ("del mismo dominio" if propio and dominio_raiz(dominio) == raiz
                else "gratuito" if dominio in CORREOS_GRATIS else "de otro dominio: confirma que es del negocio")
        correos.append({"correo": correo, "tipo": tipo})
    return {"sitio": host, "correos": correos,
            "leido": not (info["obsoleta"] or info["sin_respuesta"]),
            "dominio_propio": raiz if propio else "",
            "dominio_recibe_correo": recibe_correo(raiz) if propio else False}


def buscar_pais(sitio: str) -> dict:
    """Dice desde qué país opera la tienda, según su propio sitio. No calcula envíos y no escribe en ningún lado."""
    host = hostname_of(sitio)
    if not host or "." not in host:
        raise ValueError(f"«{sitio}» no parece un sitio web (ej. tienda.com.mx).")
    if HOST_RED.search(host):
        raise ValueError(f"{host} es una red social: este script no la abre.")
    info = enrich_lead(sitio if "://" in sitio else f"https://{host}/", host, solo_pais=True)
    pais, motivo = info["pais"]
    if info["obsoleta"] or info["sin_respuesta"]:
        pais, motivo = "Sin confirmar", "el sitio no se pudo leer (no responde, no existe o está en venta)"
    return {"sitio": host, "pais": pais, "motivo": motivo}


def ficha_correo(r: dict) -> str:
    if r["correos"]:
        lineas = [f"CORREOS EN {r['sitio']}:"] + [f"- {c['correo']} ({c['tipo']})" for c in r["correos"]]
    elif r["leido"]:
        lineas = [f"SIN CORREO: {r['sitio']} se leyó y no publica ninguno."]
    else:
        lineas = [f"SIN CORREO: {r['sitio']} no se pudo leer (no responde, no existe o está en venta)."]
    recibe = {True: "sí", False: "no", None: "no se pudo comprobar"}[r["dominio_recibe_correo"]]
    lineas.append(f"Dominio propio: {r['dominio_propio'] or 'no tiene'} | Recibe correo: {recibe}")
    return "\n".join(lineas)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Trace ejecutivo: scrapea UN sitio y estima sus envíos. No busca leads.")
    p.add_argument("sitio", help="dominio o URL de la tienda, ej. tienda.com.mx")
    p.add_argument("--seguidores-instagram", type=float, default=None, help="seguidores en Instagram (29,8 mil → 29800)")
    p.add_argument("--seguidores-facebook", type=float, default=None, help="seguidores en Facebook")
    p.add_argument("--seguidores-tiktok", type=float, default=None, help="seguidores en TikTok")
    p.add_argument("--quejas", default="", help="quejas de envío de sus clientes, con su fuente, separadas por ' | '")
    p.add_argument("--canal", default="", help="canales que viste en sus redes: WhatsApp, Mercado Libre, Amazon, Tienda física")
    p.add_argument("--envia", default="", choices=("", "Sí", "No"), help="si sus redes dicen que envía (solo cuenta si el sitio no lo dejó claro)")
    p.add_argument("--categoria", default="", help="nicho, si el sitio no lo deja claro (ej. moda)")
    p.add_argument("--json", action="store_true", help="imprime solo un objeto JSON en vez de la ficha")
    p.add_argument("--correo", action="store_true", help="solo busca el correo publicado en el sitio; no calcula envíos")
    p.add_argument("--pais", action="store_true", help="solo dice desde qué país opera la tienda; no calcula envíos")
    args = p.parse_args(argv)
    if args.pais:
        try:
            r = buscar_pais(args.sitio)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        print(json.dumps(r, ensure_ascii=False, indent=2) if args.json else f"PAÍS DE {r['sitio']}: {r['pais']} ({r['motivo']})")
        return 0
    if args.correo:
        try:
            r = buscar_correo(args.sitio)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        print(json.dumps(r, ensure_ascii=False, indent=2) if args.json else ficha_correo(r))
        return 0
    try:
        # con --json, los avisos del scrapeo salen como error: en la salida solo va el objeto
        with contextlib.redirect_stdout(sys.stderr if args.json else sys.stdout):
            r = calcular(args.sitio, dict(zip(EXTRAS, (args.seguidores_instagram, args.seguidores_facebook,
                                                       args.seguidores_tiktok, args.quejas, args.canal, args.envia))),
                         args.categoria)
    except (ValueError, LookupError) as exc:
        print(exc, file=sys.stderr)
        return 1
    if args.json:
        lead = dict(r["lead"])
        lead.pop("Estructura_json_ventas", None)
        print(json.dumps({"lead": lead, "calculo": r["calculo"], "redes_para_muse": r["redes_para_muse"]},
                         ensure_ascii=False, indent=2, default=str))
    else:
        print(ficha(r["lead"], r["calculo"]))
        print(f"\nPAÍS: {r['lead'].get('Pais_operacion') or 'Sin confirmar'}")
    if r["redes_para_muse"] and not args.json:  # en JSON ya van en redes_para_muse: aquí romperían el objeto
        print("\nREDES PARA MUSE: este script no abre redes sociales. Ábrelas con tu navegador, anota seguidores, "
              "quejas, canales y si envía, y vuelve a correr el cálculo con esos datos: " + ", ".join(r["redes_para_muse"]))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # consolas de Windows en cp1252
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

