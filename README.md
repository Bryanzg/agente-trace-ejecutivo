# Trace ejecutivo

Herramienta interna de Skydropx para los ejecutivos de ventas autorizados. Analiza **una** tienda en línea y
estima cuántos envíos hace al mes, su facturación y si es buen prospecto para Skydropx. Usa el mismo cálculo
que el equipo usa en la base de leads, así que con los mismos datos da el mismo resultado.

No busca leads nuevos y no escribe en ningún Sheet ni en HubSpot: solo le responde al ejecutivo.

## Qué hay aquí

| Carpeta | Qué es |
|---|---|
| `trace-ejecutivo/` | La skill principal: `SKILL.md`, `trace_ejecutivo.py` (scrapea la página y calcula) y `candado.py` |
| `redes-trace-ejecutivo/` | La skill que le dice a Muse cómo revisar con su navegador las redes sociales (Instagram, Facebook, TikTok) que el script no puede abrir |

Las dos se instalan juntas en el Muse del ejecutivo.

## Instalación en Muse

1. Descarga las dos carpetas de la rama `main`.
2. Instálalas como skills de Muse: `trace-ejecutivo` y `redes-trace-ejecutivo`.
3. Revisa las reglas de cada skill y sus candados de seguridad.
4. Muse crea solo la tarea programada que revisa actualizaciones cada 15 minutos, a cualquier hora, y se
   actualiza en cuanto hay versión nueva.

Requisito: Python 3.10 o superior. No necesita tokens ni cuentas.

## Uso

Pídele a tu Muse: "Analiza tienda.com.mx". Muse revisa sus redes con su navegador y corre:

```bash
cd trace-ejecutivo
python trace_ejecutivo.py tienda.com.mx \
  --seguidores-instagram 200927 --seguidores-facebook 217000 \
  --quejas "Google Maps: llevo 3 semanas esperando mi pedido" --canal "WhatsApp" --envia Sí
```

Responde con el veredicto (ALTO, MEDIO o BAJO), los envíos al mes con su rango y confianza, la facturación si
hay precios, la plataforma, las paqueterías y qué ofrecerle.

## Reglas

- Un sitio a la vez, máximo 20 al día. Solo datos públicos del negocio.
- No evade CAPTCHA ni bloqueos: si un sitio o una red bloquea, se dice y se sigue sin ese dato.
- Las estimaciones salen de señales públicas, no de ventas reales. Si el cliente da sus datos reales, esos mandan.
- Este repositorio es público para que los Muse lo lean y se actualicen solos. Es de solo lectura: los cambios
  los publica solo el administrador. Las mejoras se proponen en la pestaña `Propuestas` del Google Sheet del equipo.
