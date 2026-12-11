# Lecturas de agua San Lorenzo

Plataforma local de MEOR Hub para capturar las lecturas de los 8 medidores del Parque Industrial San Lorenzo al
cierre de cada bimestre. Reemplaza a la página de claude.ai: funciona sin IA y sin conexión, y nada sale del equipo.
La lectura con IA es opcional (ver abajo).

## Cómo funciona

1. **Excel maestro.** La primera vez se elige el archivo «Control Agua San Lorenzo» del año (hojas Captura,
   Calculo y Parametros). La ruta se guarda en `config.json`, que no se sube al repositorio.
2. **Fotos.** Se arrastran las fotos del cierre. El OCR de Windows lee la etiqueta escrita sobre la foto
   ("Nave 3A 30/06/2026") y la asigna a su medidor; si no la entiende, la persona elige el medidor. En la prueba
   con las 30 fotos de 2026 se asignaron solas 25. El OCR **no** lee el contador: eso lo hace la persona.
3. **Lectura.** Se escribe la lectura viendo la foto, en m³ completos. Si el rodillo rojo marca 5 o más, se suma uno.
4. **Validación**, con las mismas reglas que la hoja Calculo del Excel (comprobado contra el propio libro):
   - Bloquea: lectura menor a la anterior, captura igual a la del bimestre anterior, ninguna lectura.
   - Pide confirmación: consumo fuera de ±30 % del promedio del medidor y por más de 15 m³ (los dos valores salen
     de la hoja Parametros), bimestre incompleto, reemplazo de una lectura que ya estaba en el Excel.
   - La lectura inicial es la manual de la hoja Captura si se cambió el medidor; si no, la última conocida.
5. **Guardado.** Escribe solo las celdas de lectura del bimestre en la hoja Captura. No reescribe el libro: edita
   esa hoja dentro del archivo y copia todo lo demás tal cual (gráficas, comentarios, fórmulas, metadatos de
   SharePoint), comprueba el resultado antes de reemplazar y pide a Excel recalcular al abrir. Antes deja un
   respaldo en `%LOCALAPPDATA%\MeorHub\Agua\respaldos` y anota el guardado en `bitacora.jsonl` de esa carpeta.
6. **Evidencia.** Las fotos se guardan en `<carpeta del Excel>\Fotos de lecturas\<año> <bimestre>\`, con la clave y
   el nombre del medidor. Nunca se sobrescribe una foto.

## Lectura con IA (opcional)

Con una clave de la API de Claude, el botón **Leer con IA** propone la lectura de cada foto que todavía no tenga
lectura. Es una sugerencia: la validación contra el Excel es la misma y no se puede guardar sin marcar «Comparé
las lecturas de la IA con sus fotos». Si la persona corrige una lectura, deja de contar como de la IA.

- **Qué sale del equipo:** solo las fotos, y solo al pulsar el botón (pide confirmación). Van a la API de Anthropic.
- **Modelo:** `claude-opus-5-5`, esfuerzo `medium`, respuesta en JSON con esquema fijo y respaldo automático si el
  modelo declina (`fallbacks: "default"`). El modelo solo transcribe los rodillos negros y el primer rojo; el
  redondeo (rojo en 5 o más suma uno) lo aplica `lector_ia.py`.
- **Costo:** entre 0.01 y 0.07 USD por foto (lista de Anthropic: 4 USD por millón de tokens de entrada y 20 de
  salida; el razonamiento del modelo se cobra como salida): de 0.10 a 0.54 USD por bimestre, de 1 a 3 USD al año
  (cálculo en `docs/arquitectura/03-ocr-recibos-agua.md`). Cada lectura queda en `%LOCALAPPDATA%\MeorHub\Agua\bitacora_ia.jsonl` con sus
  tokens y costo estimado; `bitacora.jsonl` anota qué lecturas guardadas propuso la IA.
- **Clave:** Configuración › Lectura con IA. Se comprueba sin costo y se guarda en el Administrador de credenciales
  de Windows de ese equipo; nunca en `config.json` ni en el repositorio. También sirve la variable
  `ANTHROPIC_API_KEY`. Sin clave, el botón no aparece y la plataforma funciona igual que sin IA.

## Instalar y abrir

1. Doble clic en `Instalar requisitos.bat` (una vez; crea el entorno en `%LOCALAPPDATA%\MeorHub\Agua\venv`).
2. Abrir «Lecturas de agua» desde el Escritorio. Se abre en `http://127.0.0.1:8769`, solo en este equipo.

Si el Excel está abierto o OneDrive lo está sincronizando, el guardado se detiene sin modificar nada y lo avisa.

## Pruebas

```powershell
python pruebas\prueba_excel_agua.py                       # libro sintético, sin datos reales
python pruebas\prueba_excel_agua.py "C:\copia\Control.xlsx"  # además compara las alertas con las del libro real
python pruebas\prueba_lector_ia.py                        # lectura con IA con respuestas simuladas: sin costo
```

Usa siempre una copia del Excel real para la segunda prueba.
