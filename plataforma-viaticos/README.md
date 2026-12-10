# Viáticos (plataforma local)

Plataforma de MEOR Hub para comprobar los gastos de un viaje en tres pasos:

1. **Datos del viaje**: colaborador, destino, fechas y anticipo.
2. **Comprobantes**: XML, PDF y fotos, arrastrados todos juntos. Se leen con el mismo motor que *Control de viáticos*
   (CFDI exacto, texto del PDF, OCR de Windows para escaneos y fotos) y el total se verifica con el XML o el QR del SAT.
   Lo que necesita revisión queda en amarillo; la revisión muestra la factura junto a sus datos.
3. **Resumen y Excel**: totales, deducible, IVA acreditable, anticipo contra lo gastado, por concepto y por día, y un
   Excel de siete hojas explicado (Resumen, Detalle, Por concepto, Por día, Impuestos, Comprobantes y Guía).

Es independiente de *Control de viáticos* (`Escritorio\Viaticos`, puerto 8765): no la modifica ni comparte datos con ella.

## Por qué corre en la computadora

El OCR de Windows solo funciona en el equipo y las facturas no deben salir de él. Por eso es un servidor local en
`http://127.0.0.1:8767`, que solo responde a este equipo. La guía de MEOR Hub (`/viaticos/`) tiene el botón
**Abrir plataforma**.

## Archivos

| Archivo | Qué hace |
|---|---|
| `ocr.py`, `facturas.py`, `calculo.py` | Motor de lectura y cálculo de *Control de viáticos*, copiado sin cambios. |
| `nucleo.py` | Comprobaciones (una carpeta por viaje), lectura por lotes, XML y PDF de la misma factura unidos, duplicados, revisión, cálculos y concepto aprendido por proveedor. |
| `excel.py` | Excel con XlsxWriter. Cada fórmula lleva su valor ya calculado, así que se ve completo aun en Vista protegida. |
| `app.py` | Servidor local (biblioteca estándar). Sirve `web/` y la API; la lectura corre en segundo plano. |
| `web/index.html` | Interfaz con el diseño de MEOR Hub: inicio, asistente de tres pasos, revisión lado a lado y configuración. |
| `Abrir Viaticos Meor.pyw` | Abre la plataforma sin ventana negra con el entorno instalado. Si ya está abierta, solo abre la página. |
| `Instalar requisitos.bat` | Crea el entorno en `%LOCALAPPDATA%\MeorHub\Viaticos\venv`, instala `requirements.txt`, revisa el OCR, crea el acceso del Escritorio y registra el vínculo `meor-viaticos:` del botón **Abrir plataforma** de MEOR Hub. |
| `revisar_ocr.py` | Dice si el OCR de Windows está listo y qué idioma usa. |
| `empaquetar.py` | Arma `dist/Viaticos Meor.zip` para subirlo a SharePoint (enlace en `descargas.js` › `viaticos`). |

Datos de cada equipo (no se suben al repositorio ni van en el zip): `config.json` y `plataforma.log`.

## Dónde guarda

En `Documentos\Viáticos MEOR` (se cambia en Configuración). Una carpeta por viaje:

```
2026-11-12 Claudia - Ciudad de México\
  comprobacion.json                 datos del viaje y de cada comprobante
  comprobantes\                     facturas; al generar el Excel se renombran "NN - fecha - concepto - proveedor"
  Comprobación de viáticos - ….xlsx
```

Nada se borra: las comprobaciones eliminadas van a `_eliminadas\`, los comprobantes quitados a `comprobantes\_quitados\`
y los archivos que no se pudieron leer a `comprobantes\_no_leidos\`. El concepto aprendido por proveedor vive en
`_sistema\catalogo_proveedores.json`.

## Seguridad

- Solo escucha en `127.0.0.1`; rechaza otros `Host` (protección contra DNS rebinding).
- Cada arranque genera un token que solo conoce la página servida; la API lo exige en `X-Token`. Las vistas previas y la
  descarga del Excel lo llevan en la URL porque `<img>` y los enlaces no mandan encabezados.
- Las rutas de comprobaciones y archivos se validan contra la carpeta de trabajo; "abrir" solo actúa dentro del viaje.
- `/api/ping` es la única ruta pública. La guía del Hub no la consulta, para que el navegador no pida permiso de red local.

## Desarrollo

```powershell
py -3 -m venv "$env:LOCALAPPDATA\MeorHub\Viaticos\venv"
& "$env:LOCALAPPDATA\MeorHub\Viaticos\venv\Scripts\python.exe" -m pip install -r requirements.txt
& "$env:LOCALAPPDATA\MeorHub\Viaticos\venv\Scripts\python.exe" app.py --sin-abrir
```
