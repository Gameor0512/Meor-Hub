# Power Meor en esta PC

Power Meor crea presentaciones comerciales, fichas técnicas, reportes a inversionistas y one pagers con la identidad MEOR, y los exporta en PowerPoint (PPTX) o PDF. Esta versión corre en su computadora: no necesita Docker ni conexión a un servidor.

## Instalación (una sola vez)

1. Descomprima la carpeta **Power Meor** en un lugar fijo, por ejemplo `Documentos\Power Meor`.
2. Si no tiene Python, instálelo desde python.org y marque **Add python.exe to PATH**.
3. Abra **Instalar requisitos.bat**. Tarda unos minutos y descarga unos 150 MB.
4. Al terminar aparece **Power Meor** en el Escritorio y en el menú Inicio.

El instalador también agrega para su usuario las fuentes de marca (Lato y Myriad Pro) que falten. No pide permisos de administrador.

## Uso

- Doble clic en **Power Meor**. Se abre en su propia ventana, en `http://127.0.0.1:8768`.
- Entra directo con su cuenta de Windows y tiene todos los permisos: plantillas, biblioteca de marca y presentaciones.
- Si ya estaba abierta, el acceso solo trae la ventana de nuevo.
- También se abre con el botón **Abrir Power Meor** de la guía en MEOR Hub. La primera vez el navegador pregunta si puede abrir Python: elija **Abrir**.
- Para exportar en PDF, la PC necesita Microsoft PowerPoint o LibreOffice. Con PowerPoint, el PDF tarda alrededor de medio minuto. Sin ninguno de los dos, exporte en PPTX.

## Dónde quedan sus presentaciones

En `%LOCALAPPDATA%\MeorHub\PowerMeor\datos`:

| Archivo | Contenido |
|---|---|
| `powermeor.db` | Presentaciones, versiones e historial |
| `archivos\` | Imágenes que subió y exportaciones generadas |
| `plataforma.log` | Registro técnico, por si TI lo pide |

Las descargas (PPTX y PDF) llegan a su carpeta **Descargas**. Para mover su trabajo a otra PC, copie la carpeta `datos` completa con Power Meor cerrado.

## Respaldo automático

Una vez al día, Power Meor copia sus presentaciones y las imágenes que subió a `Documentos\Power Meor\Respaldos` y conserva las 7 copias más recientes. Si su carpeta Documentos se sincroniza con OneDrive, el respaldo queda también fuera de la PC. Para recuperar una copia, siga `Cómo restaurar.txt` de esa misma carpeta.

## Actualizar

Descargue la versión nueva desde MEOR Hub, reemplace la carpeta y vuelva a abrir **Instalar requisitos.bat**. El instalador cierra Power Meor si estaba abierto. Sus presentaciones no se tocan.

## Solo esta PC

La plataforma responde únicamente en `127.0.0.1`: nadie más en la red puede verla. Rechaza peticiones que lleguen con otro nombre de host y toda escritura exige el encabezado de la propia interfaz.

---

## Para desarrollo

| Archivo | Qué hace |
|---|---|
| `Abrir Power Meor.pyw` | Abre la plataforma con el entorno instalado y sin consola. |
| `Instalar requisitos.bat` | Crea el entorno en `%LOCALAPPDATA%\MeorHub\PowerMeor\venv`, instala `local\requirements.txt`, las fuentes y los accesos directos. |
| `local\servidor.py` | Prepara el modo local (variables, persona de Windows, migraciones de Alembic) y sirve API e interfaz con Uvicorn. |
| `local\requirements.txt` | Requisitos sin Postgres, Redis, Celery ni S3. |
| `local\instalar_fuentes.py` | Instala para el usuario las fuentes de `brand\fonts` que falten. |
| `local\crear_acceso.py` | Accesos directos en el Escritorio y el menú Inicio, y el vínculo `meor-powermeor:` del botón de MEOR Hub. |
| `local\respaldo.py` | Respaldo diario de la base (API de respaldo de SQLite) y de las imágenes en Documentos. |
| `local\empaquetar.py` | Compila la interfaz fuera de OneDrive y arma `dist\Power Meor.zip` (enlace en `descargas.js` › `powerMeor`). Con `--solo-interfaz` solo compila `frontend\dist`; con `--verificar-interfaz` revisa que esté al día. |
| `frontend\dist` | Interfaz compilada. Se sube al repositorio para que una copia clonada funcione sin Node.js: si cambias `frontend\`, compila con `--solo-interfaz` y súbela en el mismo commit (GitHub Actions avisa si quedó vieja). |

Probar sin instalar (con un entorno que tenga `local\requirements.txt`):

```bash
python local/servidor.py --sin-abrir --datos C:/ruta/de/prueba --respaldos C:/ruta/de/respaldos
```

El modo local es la misma aplicación con `RUN_MODE=local`:

| Pieza | Servidor (Docker) | Local |
|---|---|---|
| Base de datos | PostgreSQL | SQLite (`powermeor.db`), mismas migraciones |
| Archivos | S3 (SeaweedFS) | Carpeta `archivos\` (`LocalStore`) |
| Exportación | Worker de Celery con Redis | Hilo del mismo proceso, una a la vez (`app/local_tasks.py`) |
| PDF | LibreOffice del contenedor | LibreOffice o PowerPoint de la PC |
| Acceso | Microsoft Entra ID o acceso de prueba | Cuenta de Windows (`AUTH_MODE=local`) |
| Interfaz | Vite en el puerto 5173 | `frontend\dist` servida por la API en el 8768 |
