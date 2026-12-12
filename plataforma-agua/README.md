# Lecturas de agua

Plataforma local de MEOR Hub para capturar las lecturas de los medidores de agua de cada proyecto al cierre de cada
bimestre. Empezó con el Parque Industrial San Lorenzo (8 medidores) y sirve para cualquier otro proyecto. Reemplaza a la página de claude.ai: funciona sin IA y sin conexión, y nada sale del equipo.
La lectura con IA es opcional (ver abajo).

## Cómo funciona

1. **Proyecto y Excel de control.** Cada proyecto tiene su Excel del año con las hojas Captura, Calculo y
   Parametros. La primera vez se agrega un proyecto:
   - **Excel existente** (por ejemplo «Control Agua San Lorenzo 2026»): la plataforma lee los medidores del
     encabezado de la hoja Captura y sus datos de la hoja Parametros. El nombre del proyecto sale de la celda
     «Proyecto» de Parametros o, si no existe, del nombre del archivo.
   - **Proyecto nuevo:** se escriben el nombre, el año, el umbral, el mínimo de m³ y los medidores (clave, nombre,
     inquilino, lectura de cierre del año anterior y promedio de referencia). `plantilla_agua.py` crea el Excel con
     las mismas reglas que el de San Lorenzo: consumo y alertas en Calculo (con fórmulas, para que el libro las
     calcule solo), gráfica y validación de datos. Nunca sobrescribe un archivo. La facturación de cada proyecto se
     agrega después en el Excel.
   Se pueden tener varios proyectos y cambiar entre ellos desde el encabezado. La lista se guarda en `config.json`,
   que no se sube al repositorio; quitar un proyecto de la lista no borra su Excel ni sus fotos.
2. **Fotos.** Se arrastran las fotos del cierre. El OCR de Windows lee la etiqueta escrita sobre la foto
   ("Nave 3A 30/06/2026") y la asigna a su medidor por su nombre o su clave; si no la entiende, la persona elige el medidor. En la prueba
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
- **Modelo:** se elige en «Consumo y modelo de IA». Predeterminado `claude-opus-5-5`; también Sonnet 5.5, Haiku 5.5
  (el más económico; revisar con más cuidado) y Fable 5.2 (el más capaz y el más caro). Esfuerzo `medium`, respuesta en JSON con esquema fijo y respaldo automático si el
  modelo declina (`fallbacks: "default"`, en los modelos que lo admiten). El modelo solo transcribe los rodillos negros y el primer rojo; el
  redondeo (rojo en 5 o más suma uno) lo aplica `lector_ia.py`.
- **Costo con Opus 5.5:** entre 0.01 y 0.07 USD por foto (lista de Anthropic: 4 USD por millón de tokens de
  entrada y 20 de salida; el razonamiento del modelo se cobra como salida): de 0.10 a 0.54 USD por bimestre para
  San Lorenzo, de 1 a 3 USD al año (cálculo en `docs/arquitectura/03-ocr-recibos-agua.md`). El costo se calcula con
  el precio del modelo que respondió.
- **Panel de consumo:** «Consumo de IA» muestra lo leído en ese equipo (mes, año, promedio por foto, por mes, por
  modelo, por proyecto y las últimas lecturas). Con una clave de administrador opcional (`sk-ant-admin…`, solo lee el
  gasto) muestra también el gasto oficial de toda la cuenta de Anthropic en los últimos 30 días; esos datos tardan
  de 4 a 24 horas en aparecer. Cada lectura queda en `%LOCALAPPDATA%\MeorHub\Agua\bitacora_ia.jsonl` con sus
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
python pruebas\prueba_proyectos.py                        # proyectos, Excel nuevo, etiquetas y consumo: en carpeta temporal
```

Usa siempre una copia del Excel real para la segunda prueba.
