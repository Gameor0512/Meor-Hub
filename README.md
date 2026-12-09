# MEOR Hub

Portal de programas internos de Meor (tarjetas + guía por programa). Sitio estático, sin compilación.

- `index.html` — portal con las tarjetas (arreglo `APPS`).
- `proveedores/` — Descarga masiva de Outlook (guía).
- `recibos-luz/` — Recibos de luz CFE (guía).
- `descargas.js`, `flujo.js`, `guia.css` — compartidos por las guías.
- `vercel.json` — `/agua` redirige a la página de Lecturas de agua.

Se publica en Vercel (proyecto `meor-hub`) con la carpeta `meor-hub/` como raíz. Es independiente de la app Next.js del resto del repositorio.
