# MEOR Hub

Portal de programas internos de Meor (tarjetas + guía por programa). Sitio estático, sin compilación.

- `index.html` — portal con las tarjetas (arreglo `APPS`).
- `proveedores/` — Descarga masiva de Outlook (guía).
- `recibos/` — Recibos de servicios (guía y botón para abrir la plataforma local). `/recibos-luz` redirige aquí.
- `plataforma-recibos/` — código de la plataforma local de Recibos de servicios (Python, puerto 8766). No se publica
  en el sitio (`.vercelignore`); se distribuye como zip. Ver su `README.md`.
- `viaticos/` — Viáticos (guía y botón para abrir la plataforma local).
- `plataforma-viaticos/` — código de la plataforma local de Viáticos (Python, puerto 8767): comprobación de viajes con
  OCR de Windows y Excel desglosado. Tampoco se publica; se distribuye como zip. Ver su `README.md`.
- `power-meor/` — Power Meor (guía, descarga y botón para abrir la app de presentaciones en `127.0.0.1:8768`).
- `plataforma-power-meor/` — código de Power Meor (FastAPI + React). Corre como app de escritorio con instalador y
  actualizaciones automáticas (`escritorio/`, Tauri), en modo local con Python (SQLite, puerto 8768, `local/empaquetar.py`
  arma el zip) o en modo servidor con Docker Compose. No se publica en el sitio. Ver su `README.md` y `escritorio/README.md`.
- `.github/workflows/power-meor-escritorio.yml` — con una etiqueta `power-meor-vX.Y.Z` compila el instalador de Power Meor
  y lo publica en `meor-plataforma/power-meor-releases`, de donde se actualizan las apps instaladas.
- `descargas.js`, `flujo.js`, `guia.css` — compartidos por las guías.
- `empaquetar_plataformas.py` — arma en `dist-descargas/` los zips de las tres plataformas locales para subirlos a
  SharePoint y pegar los enlaces en `descargas.js` (`py empaquetar_plataformas.py`). No se publica.

Botón **Abrir** de las guías: cada instalador registra para la persona un vínculo de Windows (`meor-recibos:`,
`meor-viaticos:`, `meor-powermeor:`) que abre la plataforma aunque esté cerrada; el navegador pide permiso la primera
vez. La página nunca consulta `127.0.0.1` (eso dispararía el permiso de red local del navegador); el enlace
«entra aquí» va directo a la dirección local por si ya está abierta.
- `vercel.json` — `/agua` redirige a la página de Lecturas de agua; `/recibos-luz` a `/recibos/`.

Se publica en Vercel (proyecto `meor-hub`) con la carpeta `meor-hub/` como raíz. Es independiente de la app Next.js del resto del repositorio.
