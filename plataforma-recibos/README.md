# Recibos de servicios (plataforma local)

Plataforma de MEOR Hub que descarga los recibos de luz, agua e internet de cada inmueble y los guarda en la carpeta
`01. - Inmuebles` sincronizada con OneDrive, con el mismo nombre y orden del script `meor_recibos` v21.

Al iniciar sesión con las credenciales de los portales empieza la descarga. Lo que ya existe no se vuelve a bajar.

## Por qué corre en la computadora

Necesita escribir en la carpeta sincronizada de SharePoint y abrir Edge para que alguien resuelva el CAPTCHA de CFE.
Por eso es un servidor local en `http://127.0.0.1:8766`, que solo responde a este equipo. La guía de MEOR Hub
(`/recibos/`) tiene el botón **Abrir plataforma**. El puerto 8765 lo usa Control de viáticos y el 8767, Viáticos.

## Archivos

| Archivo | Qué hace |
|---|---|
| `motor.py` | Lógica del script v21 (portales, nombres, carpetas, reporte y latido). Agrega `ejecutar()`, avance en vivo y opción de detener. También funciona desde PowerShell igual que el script: `py motor.py --solo CFE`. |
| `app.py` | Servidor local (solo biblioteca estándar). Sirve `web/`, recibe el acceso y corre el motor en segundo plano. |
| `web/index.html` | Interfaz con el diseño de MEOR Hub: acceso, avance por portal, recibos nuevos, pendientes y alertas. |
| `Abrir Recibos Meor.pyw` | Abre la plataforma sin ventana negra. Si ya está abierta, solo abre la página. |
| `Instalar requisitos.bat` | Instala Playwright y pypdf, Chromium, crea el acceso en el Escritorio y registra el vínculo `meor-recibos:` del botón **Abrir plataforma** de MEOR Hub. |
| `empaquetar.py` | Arma `dist/Recibos Meor.zip` para subirlo a SharePoint. |

Datos de cada equipo (no se suben al repositorio ni van en el zip): `credenciales.json`, `config.json`,
`perfil_navegador_*`, `plataforma.log`, `descargas_rechazadas/`, `diagnostico_*`.

## Seguridad

- Solo escucha en `127.0.0.1`; rechaza otros `Host` (protección contra DNS rebinding).
- Cada arranque genera un token que solo conoce la página servida; todas las llamadas de `/api/` lo exigen.
  `/api/ping` es la única ruta pública y solo dice si está abierta.
- "Abrir carpeta" solo abre rutas dentro de `01. - Inmuebles`.
- Las contraseñas viven en memoria mientras la plataforma está abierta; solo se guardan en `credenciales.json`
  si el usuario marca "Recordar en este equipo".

## Publicar una versión nueva

1. `py empaquetar.py`
2. Subir `dist/Recibos Meor.zip` a SharePoint y copiar el enlace de descarga (`&download=1`).
3. Pegarlo en `descargas.js` › `recibosServicios`.
