# 01. Diagnóstico de MEOR Hub

Fecha de corte: 11 de diciembre de 2026. Fuente: el código del repositorio `meor-hub` (rama `main`, commit `ddb1a75`),
el sitio publicado, la página de Lecturas de agua y pruebas ejecutadas en esta computadora. Lo que no se pudo comprobar
está marcado como **pendiente de validación**.

## A. Estado real de MEOR Hub

MEOR Hub hoy es **un portal estático de guías**, no una plataforma. No tiene backend, base de datos, inicio de sesión
ni permisos. Cada aplicación es un producto separado con su propio servidor local, sus datos y su instalador.

| Pieza | Qué hay | Estado |
|---|---|---|
| Portal (`index.html`, `guia.css`, `flujo.js`, `descargas.js`) | Página de inicio con tarjetas y una guía por aplicación | Implementado y funcional |
| Publicación | Vercel Hobby, `meor-hub.vercel.app` | Implementado parcialmente: el sitio publicado **no sale de este repositorio**. Los pushes `ed5a557` y `eb92bd3` nunca se publicaron y tres páginas en línea no coinciden con ningún commit |
| Descargas | Zips en SharePoint, enlaces en `descargas.js`. Solo 2 de 6 enlaces están llenos | Implementado parcialmente |
| Portal local (`hub_local.py`, `Abrir MEOR Hub.bat`) | Sirve el portal en `127.0.0.1` y arma los zips al momento | Implementado y funcional (commits `5b24dd9`, `ddb1a75`, sin subir) |
| Instalador conjunto (`Instalar MEOR Hub.bat`) | Instala los requisitos de las tres plataformas Python | Implementado y funcional |
| Autenticación y permisos | No existen en el portal. Solo Power Meor tiene Entra ID en su código | Diseñado, no implementado en el portal |
| CI | `verificar-plataformas.yml` (compila Python y verifica la interfaz de Power Meor) y `power-meor-escritorio.yml` (instalador firmado) | Implementado y funcional |
| Componentes compartidos | `guia.css` y `flujo.js` (diseño de guías). El patrón de servidor local se repite en tres apps con código copiado | Implementado parcialmente: candidato a compartirse |

## B. Inventario de las cinco aplicaciones

La quinta aplicación es **Lecturas de agua San Lorenzo** (`/agua` en `vercel.json`). No es una función de Recibos de
servicios: resuelve otro problema (ver la sección D).

| Elemento | Recibos de servicios | Viáticos | Documentos de proveedores (Outlook) | Power Meor | Lecturas de agua San Lorenzo |
|---|---|---|---|---|---|
| Objetivo | Bajar cada mes los recibos de luz, agua e internet de cada inmueble | Comprobar los gastos de un viaje y generar el Excel | Bajar los adjuntos de correos de proveedores y ordenarlos por proyecto, proveedor, año y mes | Crear y exportar presentaciones con la marca MEOR | Leer los 8 medidores del parque y llenar el Excel bimestral de prorrateo |
| Usuarios | Administración de inmuebles | Cualquier empleado que viaja; revisa Contraloría | Administración y compras | Comercial, dirección, marca | Administración del parque San Lorenzo |
| Flujo | Credenciales de portales › Edge abre CFE, CESPM, JMAS, SADM, Telmex › la persona resuelve CAPTCHA › PDF a `01. - Inmuebles` › reporte | Datos del viaje › arrastrar facturas › lectura automática › revisión › Excel | Outlook clásico abierto › correos o dominios › periodo › EJECUTAR › carpetas y `registro.csv` | Plantilla › edición › revisión y aprobación › exportar PPTX y PDF | Foto de los medidores › lectura con Claude › corrección › pipas › descargar Excel |
| Tecnología | Python, Playwright, Edge, pypdf | Python, PyMuPDF, OCR de Windows (winrt), zxing-cpp, xlsxwriter | Python, Outlook Object Model (COM), Excel | FastAPI, React, PostgreSQL o SQLite, Celery, LibreOffice, Tauri | Página de claude.ai, `claude.use("sample")` con imágenes, JSZip, base de datos de la página |
| Datos | Credenciales locales, PDF en OneDrive | Comprobaciones en JSON, PDF y XML, Excel | Correos, adjuntos, `Base_de_datos_proveedores.xlsx` | Presentaciones, recursos, bitácora | Fotos, lecturas, pipas, Excel |
| Procesamiento | Local | Local | Local | Local hoy; servidor planeado | Navegador y modelo de Claude |
| Integraciones | Portales de 5 organismos | SAT (QR del CFDI) | Exchange Online vía Outlook | Entra ID, Graph Mail.Send (planeados) | Claude |
| Estado | Implementado y funcional; 1 defecto encontrado (abajo) | Implementado y funcional | Implementado y funcional según la guía. **Código fuente fuera del repositorio** | Implementado y funcional en modo local; servidor en nube diseñado | Prototipo funcional fuera del repositorio |
| Limitaciones | Requiere persona para CAPTCHA; IP de centro de datos puede ser bloqueada | Solo Windows (OCR) | Depende de Outlook clásico, sesión abierta y una PC encendida | PDF de 30 a 37 s por LibreOffice | Depende de Claude; su código no está versionado |

### Defecto encontrado en Recibos de servicios

Los tres recibos de JMAS de septiembre de 2026 en
`23. - HPVictoria - F4169\10. Administración\2. Servicios\2026\` pesan 8 KB y solo dicen "Dentro try <folio>":
están vacíos. Los guardó el script v21 el 8 de octubre. La versión actual detecta el PDF vacío al bajarlo
(`portal_jmas`, umbral de 15,000 bytes), pero `ya_existe()` da por bueno cualquier archivo con tamaño mayor a cero,
así que **esos recibos nunca se vuelven a bajar**. Corrección propuesta: que `ya_existe()` use
`contenido_valido()` y el mismo umbral de JMAS antes de responder "ok". No se modificó ningún archivo real.

## C. Arquitectura actual

```mermaid
flowchart LR
  subgraph Navegador
    HUB[MEOR Hub<br/>Vercel, estático]
    AGUA[Lecturas de agua<br/>claude.ai]
  end
  subgraph PC del empleado
    REC[Recibos :8766<br/>Python + Edge]
    VIA[Viáticos :8767<br/>Python + OCR Windows]
    PROV[Documentos de proveedores<br/>Python + Outlook COM]
    PM[Power Meor :8768 / app Tauri<br/>FastAPI + SQLite]
    OL[Outlook clásico]
  end
  SP[(SharePoint y OneDrive<br/>01. - Inmuebles)]
  HUB -- guía y zip --> REC & VIA & PROV & PM
  HUB -- redirección /agua --> AGUA
  REC -- PDF --> SP
  REC -- Playwright --> PORT[Portales CFE, CESPM,<br/>JMAS, SADM, Telmex]
  PROV -- COM --> OL --> EXO[Exchange Online]
  VIA -- QR --> SAT[SAT]
  AGUA -- imágenes --> CL[Claude]
  PM -- actualizaciones --> GH[GitHub Releases]
```

Cinco aplicaciones que comparten una página de inicio: no hay identidad, almacenamiento ni procesos comunes.

## Matriz de funcionalidades

| Funcionalidad | Estado |
|---|---|
| Catálogo de aplicaciones en el portal | Implementado y funcional (tarjetas fijas en HTML) |
| Versión, área, permisos e historial por aplicación | Diseñado, no implementado |
| Inicio de sesión único en el portal | Diseñado, no implementado |
| Instalación desde el portal | Implementado parcialmente (zips; 4 de 6 enlaces vacíos) |
| Actualización automática | Implementado solo en Power Meor escritorio (Tauri, firmas). Las apps Python no se actualizan solas |
| Recibos: descarga de 5 portales | Implementado y funcional |
| Recibos: lectura de datos del recibo (importe, periodo, consumo) | No existe. Hoy solo se guarda el PDF |
| Viáticos: lectura de CFDI XML, PDF con texto, foto y QR del SAT | Implementado y funcional |
| Viáticos web | Diseñado, no implementado |
| Outlook: descarga por remitente, dominio y periodo, sin duplicados, ZIP anidados | Implementado y funcional; código auditado el 11-dic-2026, fuera del repositorio y sin pruebas automáticas |
| Outlook: ejecución sin PC encendida | No viable con el mecanismo actual (COM requiere sesión interactiva) |
| Power Meor: edición, aprobación, exportación, escritorio | Implementado y funcional |
| Power Meor: servidor en la nube | Diseñado, no implementado |
| Lecturas de agua: lectura de medidores por foto | Prototipo (depende de Claude dentro de claude.ai) |
| Lecturas de agua con OCR de Windows | No viable: 0 de 30 lecturas con las fotos reales de 2026 (ver documento 03) |
| Lecturas de agua sin IA (`plataforma-agua`, puerto 8769) | Implementado en la rama `arquitectura/diagnostico-hub`: captura manual con foto al lado, validación con las reglas de la hoja Calculo y escritura solo en Captura con respaldo; 53 pruebas, coincide con las 32 alertas del Excel real. La tarjeta del Hub aún apunta al Artifact |
