# 05. Web, aplicaciones locales o híbrido

## Qué necesita cada aplicación del equipo del empleado

La decisión depende de esto, no de preferencias.

| Aplicación | ¿Necesita la PC? | Por qué | ¿Puede ser web? |
|---|---|---|---|
| Power Meor | No | Todo corre en servidor (FastAPI, LibreOffice) | **Sí**. La app de escritorio sirve hoy para el modo local sin servidor |
| Documentos de proveedores | Hoy sí (Outlook COM) | Con Graph deja de necesitarla | **Sí**, con Graph |
| Viáticos | Solo por el OCR de Windows | Parte de los comprobantes llega como XML o PDF con texto (proporción por medir con las comprobaciones guardadas); el OCR puede ser Document Intelligence en servidor | **Sí**, con OCR en servidor |
| Recibos de servicios | **Sí** | Una persona resuelve CAPTCHA en Edge; los portales pueden bloquear IP de centros de datos; guarda en la carpeta sincronizada | **No por ahora** |
| Lecturas de agua | No | Fotos y Excel | **Sí** |

Resultado: **4 de 5 aplicaciones pueden ser web.** Solo Recibos necesita la PC, y por razones externas (CAPTCHA).

## Matriz comparativa

Escala de 1 a 5, donde 5 es mejor para MEOR. Cada número se explica en su fila.

| Criterio | Web | Apps locales | Híbrido | Razón |
|---|---|---|---|---|
| Desarrollo inicial | 3 | 5 | 3 | Locales ya existen. Web e híbrido requieren llevar Viáticos y Outlook al servidor y agregar inicio de sesión |
| Infraestructura | 3 | 5 | 3 | Local cuesta 0 en nube. Web e híbrido: unos 800 MXN al mes con 50 empleados (09) |
| Mantenimiento | 5 | 2 | 4 | Hoy cada app Python se reinstala a mano en cada PC; web se actualiza una vez |
| Actualizaciones | 5 | 2 | 4 | Solo Power Meor escritorio se actualiza solo. Híbrido conserva un componente local (Recibos) |
| Seguridad | 4 | 3 | 4 | Local: credenciales y datos repartidos en PCs. Web: identidad central y bitácora |
| Facilidad de uso | 5 | 3 | 4 | Hoy: Python, zip, instalador y `.bat`. Web: abrir el portal |
| Dependencia de internet | 3 | 5 | 3 | Todas las apps ya necesitan internet (portales, Outlook, SAT), salvo Power Meor local |
| Compatibilidad Windows | 4 | 4 | 5 | Web corre en cualquier equipo; locales solo en Windows; híbrido usa Windows solo donde hace falta |
| Escalabilidad | 5 | 2 | 4 | Una app web nueva no requiere instalar nada en 50 PCs |
| Costos operativos | 4 | 3 | 4 | Local parece gratis, pero cada actualización es una visita por PC |
| Administración TI | 5 | 2 | 4 | Un catálogo central contra instalaciones sueltas |
| Incorporar aplicaciones | 5 | 2 | 4 | Web: registrar la app en el catálogo |
| **Total** | **51** | **38** | **46** | |

Web gana en puntos, pero **no es viable al 100 %** por Recibos. Por eso la recomendación es híbrida con la mínima
parte local.

## Recomendación: portal web con un único componente local

- **MEOR Hub web** con inicio de sesión de Entra ID, catálogo de aplicaciones y permisos por grupo.
- **Power Meor, Documentos de proveedores (Graph), Viáticos y Lecturas de agua** como módulos web.
- **Recibos de servicios** sigue local hasta que los portales ofrezcan otro acceso. Se distribuye y actualiza como
  Power Meor escritorio, no con zip.
- **Sin agente local genérico.** Un servicio que acepte órdenes del navegador es la puerta de entrada que el
  prompt pide evitar. Recibos ya expone solo sus propias rutas, en `127.0.0.1`, con token por arranque y validación
  de `Host`; ese patrón se mantiene y no se generaliza.

## Distribución de lo que siga siendo local

| Opción | Ventaja | Desventaja | Veredicto |
|---|---|---|---|
| Zip y `.bat` (hoy) | Ya existe | Sin actualización, requiere Python | Se retira |
| Tauri con actualizador firmado | **Ya existe** en Power Meor: instalador NSIS, firma minisign, GitHub Releases | Un proyecto Tauri por app | **Para Recibos** |
| Electron | Nada que Tauri no dé | Instalador de 100 MB o más | Descartado |
| MSIX | Actualización nativa de Windows | Requiere certificado de firma de código | Si se compra certificado |
| Intune | Instalación y actualización silenciosa administrada | Depende de la licencia (pendiente: confirmar si MEOR tiene Business Premium o E3) | Evaluar si la licencia ya lo incluye |
| PWA | Ícono en el escritorio sin instalador | No da acceso a OCR ni a Edge | Para los módulos web, sí |

**No se construye un sistema propio de distribución.** Para web, cada despliegue es la actualización. Para Recibos,
se usa el actualizador de Tauri que ya funciona en Power Meor o Intune si la licencia lo incluye.
