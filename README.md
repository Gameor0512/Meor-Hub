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
- `.github/workflows/verificar-plataformas.yml` — en cada push a `main` revisa que el código de las plataformas compile y
  que la interfaz compilada de Power Meor (`frontend/dist`) corresponda a su código.
- `Instalar MEOR Hub.bat`, `Abrir MEOR Hub.bat`, `hub_local.py` — uso desde una copia del repositorio (ver abajo).
  No se publican.
- `descargas.js`, `flujo.js`, `guia.css` — compartidos por las guías.
- `empaquetar_plataformas.py` — arma en `dist-descargas/` los zips de las tres plataformas locales para subirlos a
  SharePoint y pegar los enlaces en `descargas.js` (`py empaquetar_plataformas.py`). No se publica.
- `vercel.json` — sitio estático (`"framework": null`, preset «Other», sin compilación); `/recibos-luz` redirige a
  `/recibos/`. Lecturas de agua ya no usa la página de claude.ai: `/agua/` es su guía. Si Vercel sugiere configurar
  el repositorio con varios servicios, no aplica: las plataformas corren en cada equipo (127.0.0.1) y `.vercelignore`
  las deja fuera del sitio.

Botón **Abrir** de las guías: cada instalador registra para la persona un vínculo de Windows (`meor-recibos:`,
`meor-viaticos:`, `meor-agua:`, `meor-powermeor:`) que abre la plataforma aunque esté cerrada; el navegador pide permiso la primera
vez. La página nunca consulta `127.0.0.1` (eso dispararía el permiso de red local del navegador); el enlace
«entra aquí» va directo a la dirección local por si ya está abierta.

Se publica en Vercel (proyecto `meor-hub`) desde la raíz de este repositorio: cada push a `main` se publica solo. Si
una página nueva da 404 en meor-hub.vercel.app, revisa en Vercel › Deployments que el último commit se haya publicado.

## Usar todo desde una copia del repositorio

Una copia clonada trae las tres plataformas completas, incluida la interfaz compilada de Power Meor, así que no hace
falta descargar zips ni instalar Node.js. Solo se necesita Windows y Python de python.org (marcando
“Add python.exe to PATH”).

1. `git clone https://github.com/meor-plataforma/meor-hub.git`
2. Doble clic en **Instalar MEOR Hub.bat**: instala Recibos de servicios, Viáticos y Power Meor (unos 360 MB, una sola
   vez) y crea sus accesos en el Escritorio y los vínculos del botón **Abrir**. Si el equipo ya tiene la app de
   escritorio de Power Meor, la deja como está.
3. Doble clic en **Abrir MEOR Hub.bat**: abre el portal en `http://127.0.0.1:8760/`, igual que el sitio publicado, con
   el botón **Abrir** de cada plataforma. Ahí los botones de descarga también funcionan: arman al momento el zip de cada
   plataforma desde la copia (y entregan el instalador de Power Meor si se compiló en ese equipo), para pasarlo a otra
   PC. Se apaga al cerrar su ventana.

Cada plataforma también se puede instalar sola con el `Instalar requisitos.bat` de su carpeta.
