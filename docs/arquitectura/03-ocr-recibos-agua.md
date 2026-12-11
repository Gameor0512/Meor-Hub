# 03. Estudio de OCR para recibos de agua

## Conclusión

1. **La premisa necesita corregirse.** La página de Lecturas de agua no lee recibos: lee **fotos de 8 medidores
   analógicos** del Parque Industrial San Lorenzo (Nave 1, 2, 3A, 3B, 4, 4 WC, 4 nuevo y áreas comunes) con
   `claude.use("sample")` y `modelTier: "complex"`, y llena el Excel bimestral de prorrateo. Los recibos de agua de
   CESPM, SADM y JMAS los baja Recibos de servicios y hoy **nadie extrae sus datos**.
2. **Para recibos de agua no hace falta OCR en 9 de cada 10 casos.** Los 17 recibos de CESPM y SADM probados tienen
   texto nativo y además son CFDI: muchos tienen su XML junto al PDF (45 XML en las carpetas de agua). El XML da
   importe, RFC, folio fiscal y fechas exactas, y Viáticos ya lo lee (`facturas.leer_cfdi`).
3. **El OCR de Windows sirve como respaldo, no como lector principal.** Sobre los mismos recibos renderizados a
   250 dpi acierta 84 % de los campos con reglas deterministas y 93 % del total a pagar con el motor de Viáticos.
   En calidad de foto baja a 40 %.
4. **Para los medidores, el OCR de Windows no es viable: 0 de 30 lecturas.** Se probó con las 30 fotos reales de
   2026 que vienen pegadas en los Excel "RESUMEN COBRO DE AGUA" (ver la sección "Prueba con fotos de medidores").
   Lee la etiqueta que el administrador escribe sobre la foto, pero nunca los rodillos del contador, ni siquiera con
   la ventana del contador recortada a mano. **La lectura con Claude se queda**, con una validación determinista
   encima.

## Prueba ejecutada

- Script: [`evidencia/bench_agua.py`](evidencia/bench_agua.py). Usa `plataforma-viaticos/ocr.py` y
  `facturas.py` sin cambios, con el entorno de Viáticos (`%LOCALAPPDATA%\MeorHub\Viaticos\venv`).
- Documentos: copias de 11 recibos CESPM (2022 a 2026), 6 SADM (2023 a 2025), 3 JMAS (septiembre de 2026), una
  foto de celular de un recibo JMAS y una captura de pantalla de un estado de cuenta. Los originales no se tocaron.
- Verdad: los campos leídos del texto nativo de cada PDF. Prueba: los mismos campos leídos por el OCR de Windows
  (es-MX) sobre la página en tres calidades: 250 dpi, 150 dpi y "foto" (120 dpi, giro de 2.5°, JPEG calidad 35).
- Se mide la exactitud **por campo** (coincidencia exacta del valor) por separado del error de caracteres (CER),
  porque un CER bajo no garantiza que el importe salga bien.

### Resultados por campo

| Campo | Texto nativo | OCR 250 dpi | OCR 250 dpi + reglas | OCR 150 dpi + reglas | OCR foto + reglas |
|---|---|---|---|---|---|
| Cuenta CESPM | 11/11 | 11/11 | 11/11 | 11/11 | 11/11 |
| Medidor CESPM | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 |
| Periodo CESPM | 9/9 | 9/9 | 9/9 | 9/9 | 0/9 |
| Fecha límite CESPM | 8/8 | 8/8 | 8/8 | 8/8 | 1/8 |
| Vencimiento y mes SADM | 12/12 | 12/12 | 12/12 | 12/12 | 0/12 |
| Total a pagar | 15/15 | 0/15 | 11/15 | 13/15 | 11/15 |
| Folio fiscal (UUID) | 16/16 | 7/16 | 7/16 | 4/16 | 0/16 |
| **Todos** | **80/80** | **56/80 (70 %)** | **67/80 (84 %)** | **66/80 (83 %)** | **32/80 (40 %)** |
| Total con el motor de Viáticos | — | 14/15 | 14/15 | 14/15 | 10/15 |

- Las "reglas" son correcciones deterministas: letras `o` y `O` leídas en lugar de ceros (`1,350.oo`), espacio en
  lugar de coma de miles (`27 036.00`) y etiquetas cortadas (`TOTAL A PAGA`). Sin ellas, el OCR no acierta ningún
  total.
- Tiempo por página: 0.9 s con texto nativo, 2.5 s con OCR a 250 dpi y 1.4 s a 150 dpi (mediana). CER mediano: 32 %,
  inflado por el orden de lectura distinto y los códigos de barras.
- Foto de celular de un recibo JMAS (576 × 1024): cuenta, fechas, lecturas (61538 y 61513) y consumo (25 m³) se
  leen bien; el total sale como `$1,089.OO` y requiere las reglas.
- Captura de pantalla de 456 × 735: ilegible (`$` leído como `S`, cifras cambiadas). Una imagen así debe rechazarse
  y pedirse otra.
- Los tres PDF de JMAS de septiembre de 2026 están vacíos (ver el diagnóstico): no se pudieron medir.

## Comparativa de alternativas

| Alternativa | Costo por documento | Exactitud medida | Velocidad | Local | Mantenimiento | Veredicto |
|---|---|---|---|---|---|---|
| D. XML del CFDI | 0 | Exacto (estructura del SAT) | Inmediata | Sí | Nulo: ya existe en Viáticos | **Primera opción** |
| D. Texto nativo del PDF | 0 | 80/80 | 0.9 s | Sí | Reglas por organismo | **Segunda opción** |
| A. OCR de Windows | 0 | 84 % de campos, 93 % del total | 2.5 s | Sí, solo Windows | Ya existe en Viáticos | **Respaldo para escaneos y fotos** |
| B. Otro OCR local (RapidOCR/ONNX) | 0 | Sin medir en recibos. `Meor-OS/O1-2/prototipos/ocr-onnx` ya lo comparó contra Windows en otro banco | Pendiente | Sí, multiplataforma | Modelos de 10 a 20 MB | Evaluar solo si el OCR debe correr en un servidor Linux |
| C. OCR en la nube (Document Intelligence Read) | 1.50 USD por 1,000 páginas; 500 páginas gratis al mes | Sin medir | Red | No | Bajo | Solo si Viáticos o Recibos pasan a la nube |
| E. Híbrido (XML › texto › OCR) | 0 | El mejor disponible por documento | Según el caso | Sí | Bajo | **Recomendado** |
| Modelo de lenguaje (Claude) | Variable | No necesario para recibos | Segundos | No | Prompts | Solo para casos ambiguos, nunca por defecto |

## Flujo propuesto dentro de Recibos de servicios

```mermaid
flowchart TD
  A[Recibo descargado o cargado] --> B{¿Hay XML del CFDI?}
  B -- sí --> X[leer_cfdi: importes, RFC, UUID, fechas]
  B -- no --> C{¿El PDF tiene texto?<br/>12 palabras o más}
  C -- sí --> T[Texto nativo + reglas del organismo]
  C -- no --> O[OCR de Windows + reglas]
  X & T & O --> V[Validaciones deterministas]
  V --> V1[Cuenta conocida del inmueble]
  V --> V2[Periodo siguiente al anterior]
  V --> V3[Total = cargos + IVA ± redondeo]
  V --> V4[UUID no repetido]
  V1 & V2 & V3 & V4 --> R{¿Pasa todo?}
  R -- sí --> G[Registro en el índice del inmueble]
  R -- no --> P[Pendiente de revisión con el motivo]
```

- Reutilizable de Viáticos sin cambios: `ocr.leer_pdf`, `ocr.leer_imagen`, `ocr.agrupar_renglones`,
  `facturas.leer_cfdi`, `facturas._importe` y la verificación del QR del SAT.
- No reutilizable: la clasificación de gastos, el cálculo de viáticos y el Excel de comprobación.
- Propio de recibos: reglas por organismo (CESPM, SADM, JMAS, CFE, Telmex), relación cuenta › inmueble, control de
  periodos y duplicados por UUID o por cuenta + periodo.
- Resultado: un `recibos.json` o `recibos.csv` por inmueble junto a los PDF en `01. - Inmuebles`, sin otra
  plataforma ni base de datos nueva.

## Plan

1. Corregir `ya_existe()` para que no acepte PDF vacíos (defecto de JMAS).
2. Extraer el lector documental de Viáticos a un paquete compartido (`comun/documentos`), sin cambiar su
   comportamiento; las pruebas de Viáticos deben seguir pasando.
3. Reglas de CESPM y SADM con este banco de pruebas como verificación automática en CI (sin datos reales en el
   repositorio: solo los valores esperados en un archivo local).
4. JMAS y CFE cuando haya recibos válidos.
5. ~~Prueba de fotos de medidores con el OCR de Windows~~. Hecha: 0 de 30, no se reemplaza a Claude.
6. Agregar a Lecturas de agua las reglas que ya usa el Excel maestro (ver abajo) para revisar lo que lee Claude
   antes de llenar el Excel.

Costo de infraestructura: 0. Todo corre en la computadora donde ya corre Recibos.

## Prueba con fotos de medidores

Fuente: `2026.zip`, cuatro Excel "RESUMEN COBRO DE AGUA SAN LORENZO" (Ene-Feb, Mar-Abr, May-Jun y Jul-Ago 2026).
Cada uno trae de 7 a 8 fotos del cierre del bimestre, con la etiqueta del medidor y la fecha escritas encima. La
lectura correcta es la "LECTURA ACTUAL" capturada en el mismo Excel; la foto se empareja con su medidor por la
columna donde está anclada. Script: [evidencia/bench_medidores.py](evidencia/bench_medidores.py).

| Medición | Resultado |
|---|---|
| Fotos únicas | 30 |
| La lectura aparece en el texto del OCR (exacta o a ±1 m³) | 0 de 30 |
| La regla determinista elige la lectura correcta | 0 de 30: no hay candidatos que elegir |
| La etiqueta del medidor se reconoce | 20 de 30 |
| Ventana del contador recortada a mano, en color, gris y blanco y negro | Texto vacío |
| Tiempo por foto (mediana) | 1.35 s |

Por qué falla: los rodillos tienen cifras a medio girar, con reflejo y tapa de plástico, y el OCR de Windows está
hecho para texto de documentos. Un OCR local distinto (RapidOCR) tendría el mismo problema de base; la opción que
funciona es un modelo de visión, que es lo que ya hace Claude.

Lo que sí sirve de forma determinista:

- **La etiqueta escrita sobre la foto** (20 de 30) confirma qué medidor es, sin depender del nombre del archivo.
- **El Excel maestro `Control Agua San Lorenzo 2026.xlsx` ya tiene las validaciones** en su hoja "Validaciones":
  lectura menor a la anterior, bimestre incompleto o duplicado, consumo fuera de ±30 % del histórico y agua no
  medida. Lecturas de agua debe aplicar esas mismas reglas a lo que lee Claude y pedir confirmación cuando no
  cuadren, en lugar de copiar el valor directo al Excel.
- Una foto de áreas comunes muestra 10911.5 y el Excel dice 10912: el último rodillo son décimas y se redondea.
  La regla debe ser explícita (redondear o truncar) para que la lectura sea la misma siempre.

## Hallazgos en los Excel de recuperación de agua

- `Recuperación - Servicio de A.P. 2026 ANA Diciembre 2026.xlsx` tiene **57 celdas con `#REF!`** (hojas Resumen,
  Purina, Carcamovil y OKUME). Todas están en columnas de **Comentarios**: se borraron columnas en la hoja
  "Mar a Abril" y las referencias quedaron rotas. **Los importes no están afectados.** La versión anterior del
  mismo archivo no tiene errores.
- Noviembre-Diciembre 2026 tiene la lectura final en 0 en todos los medidores: falta la captura del bimestre.
- Hay dos libros que hacen lo mismo: el de "Recuperación" (una hoja por bimestre y por inquilino) y el
  "Control Agua San Lorenzo 2026" (captura única, cálculo, validaciones, conciliación con CFDI y saldo). El
  segundo es el más completo y debería ser el único destino de Lecturas de agua.

## Propuesta: Lecturas de agua fuera de un Artifact

Estado: el modo sin IA está construido en `plataforma-agua/` (ver su README).

Hoy la lectura vive en una página de claude.ai: depende de una sesión de Claude, sus datos quedan en esa página y
no hay validación ni respaldo. La propuesta es una plataforma más del Hub, `plataforma-agua`, con el mismo patrón
que Viáticos (Python local, ventana en el navegador, puerto propio):

1. **Captura.** El administrador sube las 8 fotos del cierre del bimestre, desde la computadora o el teléfono. El
   OCR de Windows lee la etiqueta escrita en la foto para saber qué medidor es (20 de 30 en la prueba); si no la
   reconoce, la persona elige el medidor de una lista.
2. **Lectura propuesta.** Dos modos, el mismo flujo:
   - Con IA: el servidor manda la foto a la API de Claude con la llave guardada fuera del código, y recibe una
     respuesta estructurada (medidor, lectura, si el último rodillo está a medio girar).
   - Sin IA: la persona escribe la lectura viendo la foto. Son 8 números cada dos meses.
   En los dos casos la lectura queda editable antes de guardar.
3. **Validación determinista**, las mismas reglas de la hoja "Validaciones" del Excel maestro: no menor a la
   lectura anterior, consumo dentro de ±30 % del histórico del medidor, bimestre completo y sin duplicar, y una
   regla fija para las décimas del último rodillo.
4. **Escritura.** La fila del bimestre en la hoja "Captura" de `Control Agua San Lorenzo 2026.xlsx`. El Excel ya
   calcula consumo, $/m³, IVA, reparto por fideicomiso y conciliación; la plataforma no repite esos cálculos. Se
   escribe sobre una copia con respaldo previo y se comprueba que las fórmulas sigan presentes.
5. **Evidencia.** Las fotos se guardan en la carpeta del inmueble en SharePoint, con el nombre del medidor y el
   bimestre.

Costo de la API, con precios de lista de Anthropic (USD por millón de tokens, consultados el 11-dic-2026):

| Modelo | Entrada | Salida |
|---|---|---|
| Claude Opus 5.5 | 4.00 | 20.00 |
| Claude Sonnet 5.5 | 2.00 | 10.00 |
| Claude Haiku 5.5 | 0.10 | 0.50 |

Corroborado el 11-dic-2026 con la página de precios y la de visión de Anthropic, y con las 30 fotos reales de 2026.
Claude Opus 5.5 está en el nivel de alta resolución: cada imagen cuesta ⌈ancho/28⌉ × ⌈alto/28⌉ tokens (máximo
4,784). La plataforma reduce cada foto a 1,568 px de lado mayor: las 30 fotos dan entre 315 y 1,488 tokens, 919 en
promedio, más unos 420 de instrucciones. En Opus 5.5 el razonamiento siempre está activo y se cobra como salida;
su tamaño no se conoce hasta medirlo, así que se calculan tres casos (respuesta JSON de unos 80 tokens más el
razonamiento):

| Razonamiento por foto | USD por foto | USD por bimestre (8 fotos) | USD al año (48 fotos) | Año, leyendo cada foto dos veces |
|---|---|---|---|---|
| Bajo, 300 tokens | 0.013 | 0.10 | 0.62 | 1.24 |
| Medio, 1,000 tokens | 0.027 | 0.22 | 1.29 | 2.59 |
| Alto, 3,000 tokens | 0.067 | 0.54 | 3.21 | 6.43 |

**Entre 1 y 3 USD al año** en uso normal y menos de 7 USD en el peor caso. La estimación anterior (0.10 USD por
bimestre) no contaba el razonamiento. La cifra real queda en `bitacora_ia.jsonl` con los tokens de cada lectura.
Requiere una cuenta de la Consola de Anthropic: es un gasto pequeño, pero necesita autorización. El modo sin IA no cuesta nada y funciona aunque la API no esté disponible.

Validación antes de usarla: correr las 30 fotos de 2026 por la API y comparar contra las lecturas capturadas
(el mismo `bench_medidores.py`, cambiando el lector). Criterio: 29 de 30 a ±1 m³ y cero lecturas que pasen la
validación siendo incorrectas.
