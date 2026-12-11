# Lecturas de agua San Lorenzo

Plataforma local de MEOR Hub para capturar las lecturas de los 8 medidores del Parque Industrial San Lorenzo al
cierre de cada bimestre. Reemplaza a la página de claude.ai: funciona sin IA y sin conexión, y nada sale del equipo.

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

## Instalar y abrir

1. Doble clic en `Instalar requisitos.bat` (una vez; crea el entorno en `%LOCALAPPDATA%\MeorHub\Agua\venv`).
2. Abrir «Lecturas de agua» desde el Escritorio. Se abre en `http://127.0.0.1:8769`, solo en este equipo.

Si el Excel está abierto o OneDrive lo está sincronizando, el guardado se detiene sin modificar nada y lo avisa.

## Pruebas

```powershell
python pruebas\prueba_excel_agua.py                       # libro sintético, sin datos reales
python pruebas\prueba_excel_agua.py "C:\copia\Control.xlsx"  # además compara las alertas con las del libro real
```

Usa siempre una copia del Excel real para la segunda prueba.
