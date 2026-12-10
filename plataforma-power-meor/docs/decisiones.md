# Decisiones de arquitectura

Registro de decisiones tomadas durante la construcción. Complementa el documento de alcance del 1 de diciembre de 2026.

## Confirmadas con MEOR (1 de diciembre de 2026)

| Tema | Decisión |
|---|---|
| Paleta de láminas | Brand Book: navy #22263E, amarillo #FFCC03. La interfaz de la plataforma usa el Design System (#142D4E / #FFC400). |
| Tipografía | Tres juegos de fuentes: GT America (comercial), Lato (ficha), Halyard Display + Lato (Design System). Licencias pendientes. |
| Plantillas iniciales | Comercial 16:9 (The Right Ground) y Ficha técnica carta (Hubs El Florido III), en español e inglés. |
| Íconos | Set propio: contorno, puntas redondeadas, sin relleno. Amarillo sobre navy, navy sobre blanco. |
| IA | Sin proveedor autorizado: proveedor simulado detrás de una capa intercambiable. |
| Acceso | Microsoft Entra ID (OIDC). Roles: Admin, Marca, Editor, Lector. |
| PPTX | Exportación editable nativa. |

## Técnicas (Parte 1)

**Modelo nativo v1.** JSON definido en Pydantic (`backend/app/schemas/document.py`). Unidades en px a 96 dpi: 1920 × 1080 para 16:9 (igual que The Right Ground) y 816 × 1056 para carta. Los colores se guardan como `token:<nombre>` del tema o como hexadecimal. El orden de `elements` es el orden de capas. `schemaVersion` y la tabla `MIGRATIONS` permiten evolucionar el formato sin romper presentaciones antiguas. Los tipos del frontend se generan del mismo esquema.

**Guardado y versiones.** La copia de trabajo se guarda automáticamente con control de revisión: si otra sesión guardó antes, la API responde 409 y no sobrescribe. Las versiones son instantáneas completas e inmutables. Restaurar respalda primero el estado actual y nunca borra historia.

**Recursos.** Se identifican por SHA-256 y no se modifican nunca, así una versión antigua siempre encuentra sus imágenes. Solo se aceptan JPG, PNG y WebP verificados por contenido; SVG queda fuera porque puede contener scripts.

**Almacenamiento S3: SeaweedFS en lugar de MinIO.** MinIO dejó de publicar imágenes de Docker para su edición comunitaria, así que no es sostenible para On-Premise. SeaweedFS tiene licencia Apache 2.0, expone una interfaz compatible con S3 y soporta replicación. El código usa boto3 contra cualquier S3, por lo que el proveedor puede cambiarse.

**Redis 7.2.** Es la última línea con licencia BSD.

**Sesión.** Cookie HttpOnly con SameSite=Lax, más el encabezado `X-Requested-With` obligatorio en escrituras como protección CSRF. En modo `entra` la API valida tokens Bearer contra las llaves públicas del tenant.

**Permisos v1.** Todo usuario autenticado consulta las presentaciones internas. Edita el propietario, Marca o Admin. Elimina el propietario o Admin. Los permisos por presentación llegan en la Parte 7.

**Exportación PPTX: python-pptx** en el worker de Celery, en lugar de PptxGenJS. Así todo el backend queda en Python y las gráficas salen nativas. Se valida en la Parte 5.

**Lienzo: Konva.js.** Se valida en la Parte 2. Mientras tanto la vista previa es un renderizador SVG que lee el mismo modelo.

## Pendientes de MEOR

1. Registro de la aplicación en Entra ID (tenant, client ID, roles de aplicación Studio.Admin, Studio.Brand, Studio.Editor y Studio.Reader).
2. Licencias de escritorio y servidor de GT America y Halyard Display.
3. Acceso a la carpeta de SharePoint con fotografías oficiales.
4. Política de datos para IA y proveedor autorizado.

## Técnicas (Parte 2 · Editor)

**Konva como capa de interacción, SVG como capa visual.** Lo que se ve lo dibuja el mismo renderizador SVG que las miniaturas y las versiones. Encima, Konva coloca un marco invisible por elemento que recibe selección, arrastre, transformación y giro. Así lo que se edita es exactamente lo que se ve en todas partes, y el texto conserva formato por fragmento (negrita, cursiva, subrayado, color), que Konva no maneja bien por sí solo. Se eligió Konva sobre Fabric.js porque no impone un modelo de objetos propio que compita con el modelo nativo.

**Edición de texto en el lugar.** Doble clic abre el texto editable dentro de la propia lámina. Al pegar, solo entra texto plano, para evitar estilos ajenos a la marca y contenido activo. Al cerrar, el HTML se convierte de vuelta al modelo conservando únicamente el formato que el modelo admite.

**Historial.** Cada cambio discreto es un paso. Un arrastre o una transformación completa cuenta como un solo paso, aunque la vista se actualice en cada movimiento. Límite de 100 pasos.

**Elementos bloqueados.** La interfaz no deja mover, editar ni borrar elementos bloqueados salvo a Marca y Admin. Además, la API rechaza con 403 cualquier guardado de un Editor que modifique o desbloquee un elemento bloqueado. Borrar la lámina completa sí está permitido.

**Colores restringidos al tema.** El inspector solo ofrece tokens del Brand Book, sin selector libre. Los íconos solo admiten amarillo, navy o blanco, y los logotipos solo variantes aprobadas, siempre con su proporción. El panel de la lámina mide la cobertura de amarillo contra el límite de 5 %.

**Recorte de imágenes.** Se guarda normalizado (0–1) junto con las dimensiones originales del recurso, para recortar sin deformar en cualquier tamaño de marco.

**Carga diferida.** El editor (Konva) se descarga solo al abrir una presentación: 207 kB iniciales y 362 kB del editor.

## Parte 3 · Biblioteca de plantillas y app de escritorio

**Layouts en código, no en archivos sueltos.** Cada layout es una función de Python (`backend/app/library/comercial.py` y `ficha.py`) que arma la lámina con tokens del tema, en español o inglés. Un cambio autorizado en el tema se refleja en todas las presentaciones nuevas. Hoy hay 27 layouts comerciales 16:9 y 8 páginas de ficha. Los marcados con «Base» reproducen The Right Ground o Hubs El Florido III con las medidas originales.

**Plantillas = esqueletos.** Una plantilla es una lista ordenada de layouts (`registry.py`). Hay 6 comerciales y 5 de ficha. Al crear una presentación se elige la plantilla; en el estudio, el botón «+» inserta cualquier layout después de la lámina actual, con ids nuevos.

**Numeración automática.** `{{folio}}` muestra el número de página y `{{capitulo}}` el folio menos uno, como en The Right Ground. Así la numeración queda correcta en cualquier orden. La exportación (Parte 5) debe resolver los mismos marcadores.

**Excepciones de amarillo.** El bloque amarillo de la lámina 4 de The Right Ground (16 %) y las franjas de la ficha técnica superan el 5 %, pero son piezas aprobadas. Se registran como excepción en el layout, y el editor las muestra como aprobadas en lugar de advertir.

**Pruebas de la biblioteca.** Cada layout y plantilla se valida en ambos idiomas:
- No hay elementos fuera de la página.
- Logotipos, reglas, franjas y folio están bloqueados.
- Cada espacio de imagen dice qué imagen poner.
- El amarillo no pasa del 5 % sin una excepción aprobada.
- No quedan textos en español en la versión en inglés.

**App de escritorio «Power Meor».** `desktop/` contiene:
- El ícono: pantalla con el pin oficial del isotipo sobre navy; solo el pin en 16–32 px.
- El lanzador: arranca Docker y la plataforma si es local, y abre la app en una ventana propia de Edge.
- El instalador de accesos directos para el Escritorio y el menú Inicio.

La interfaz también es instalable como app web: tiene manifiesto e íconos. Cuando la plataforma viva en servidores de MEOR, solo cambia `$Url` en `desktop/launcher.ps1`.

## Parte 4 · Tablas y gráficas

**Tablas editables en el lugar.**
- Doble clic sobre una celda la edita dentro de la lámina. Tab y Shift+Tab avanzan y retroceden, y Tab en la última celda agrega una fila, como en PowerPoint.
- Pegar un rango de Excel dentro de una celda llena la tabla desde ese punto, y la tabla crece si hace falta.
- Las filas y columnas se agregan o eliminan desde el inspector.
- Al redimensionar, columnas y filas escalan en proporción.
- El formato (relleno, alineación, negrita, color) se aplica a la celda, la fila o la columna.
- Tres estilos de marca: «Líneas» (filas separadas por líneas, sin cajas, como pide el Design System), «Navy» (como el perfil de la ficha técnica) y «Sin líneas».
- No se crean celdas combinadas desde el editor.

**Gráficas nativas.**
- Seis tipos: columnas, columnas apiladas, barras, líneas, pastel y dona.
- Ejes con escala automática, cuadrícula gris claro, leyenda, etiquetas de datos y títulos de eje.
- Formato numérico en es-MX: 1,234 · 1,234.5 · 12 % · $1,234 · 1,234 m².
- Sobre fondos navy, la paleta empieza en amarillo y blanco para que ninguna serie desaparezca.
- La hoja de datos acepta pegar un rango de Excel (categorías en la primera columna, una serie por columna) y bloquea valores que no son números.

**Fuente obligatoria en la práctica.** Una gráfica sin fuente muestra un aviso en el inspector y en la hoja de datos. Las gráficas nuevas nacen como «datos de ejemplo». La plataforma no inventa cifras: los valores siempre los escribe o pega una persona.

**Tipos generados.** `json2ts` corre con `--ignoreMinAndMaxItems` para no convertir listas en tuplas. La regla de «al menos una fila o columna» la sigue validando el servidor.

**Pruebas en navegador dentro del proyecto.** `e2e/` contiene las pruebas de Edge de las Partes 2 a 4.

## Parte 5 · Exportación PPTX y PDF

**PPTX editable con python-pptx.** Cada elemento del modelo se traduce a su equivalente nativo:
- Cuadros de texto con fragmentos, tracking (`spc`), mayúsculas (`cap`) e interlineado.
- Autoformas y conectores.
- Íconos como grupos de formas libres vectoriales, recoloreables en PowerPoint. Los trazos SVG, arcos incluidos, se convierten en polilíneas.
- Logotipos PNG oficiales e imágenes con el recorte de cubrir, contener y estirar.
- Tablas nativas con el estilo «Sin estilo, sin cuadrícula» de Office, más líneas y rellenos de marca.
- Gráficas nativas con datos editables en PowerPoint.
- Notas del orador y láminas ocultas.

`{{folio}}` y `{{capitulo}}` se resuelven al exportar. Un elemento defectuoso no tumba la exportación: se omite y se reporta como aviso.

**PDF con LibreOffice** en el worker (`Dockerfile.worker`), a partir del mismo PPTX. Las fuentes de `/brand/fonts` se registran con fontconfig. GT America y Halyard se sustituyen por Lato hasta instalar sus licencias en `/brand/fonts-licenciadas`. El PDF incrusta las fuentes. Comparado con PowerPoint, la fidelidad fue alta en las plantillas comercial y de ficha.

**Trazabilidad.** Toda exportación queda ligada a una versión. Si la copia de trabajo cambió, se crea la versión «Exportación PPTX/PDF»; si no cambió, se reutiliza la última. El Lector exporta la última versión guardada. Se registran en la bitácora la solicitud, el término y cada descarga.

**Asíncrono con reintentos.** Celery ejecuta la exportación:
- Los errores transitorios (base de datos, almacenamiento, tiempo de espera) se reintentan 2 veces con espera creciente.
- Los errores definitivos quedan en el trabajo con su mensaje.
- La interfaz consulta el estado cada segundo y descarga el archivo al terminar.

**Opciones de exportación:**
- Fuentes «Marca» o «Compatible» (Arial, para archivos editables que saldrán de MEOR).
- Incluir o no los espacios para fotografía pendientes.

**Rendimiento medido en la PC de desarrollo** (8 núcleos compartidos, Docker Desktop):
- PPTX de 13 láminas: 1.5 s.
- PDF de 13 láminas: 30–37 s, casi todo dentro de LibreOffice.

Ajustes que lo hicieron posible:
- El worker no monta el código desde Windows (las importaciones tardaban 18 s).
- Cada proceso precarga los módulos pesados al arrancar.
- LibreOffice reutiliza un perfil por proceso.
- Vite sondea cada 1 s en lugar de cada 300 ms (consumía ~90 % de un núcleo sin hacer nada).

Mejora pendiente para la Parte 8: LibreOffice siempre encendido como servicio (unoserver) para evitar ~7 s de arranque por PDF, y pruebas con 3–5 exportaciones simultáneas.

## Reporte mensual, íconos amarillos y rediseño de la interfaz (2 dic 2026)

**Íconos siempre amarillos.** Por decisión de MEOR, el contorno de los íconos es amarillo sobre cualquier fondo, claro u oscuro. Esto reemplaza la regla anterior (navy sobre blanco). La aplican:
- Los layouts, el editor (solo ofrece amarillo) y el manifiesto del set.
- La validación de marca, que avisa si un ícono no es amarillo.

**Familia «Reporte mensual a inversionistas».** Se basa en el reporte de AXA (33 láminas) y suma 21 layouts más un separador por cada área. Hay 4 plantillas: completo (26), breve por área (8), estatus comercial (8) y solo portada e índice. Usa la paleta del reporte (navy #142D4E, paneles #EEF1F5) y Lato.

**Colaboración por áreas.** El modelo agrega, por lámina, el área responsable y el estado (pendiente, en proceso o lista). Es un cambio aditivo: las presentaciones anteriores siguen siendo válidas. Las áreas son Generales, Regulatorio, Desarrollo y Property, Estatus financiero, Comercial y Matriz de riesgo; cada una tiene un color de la paleta Cultura que solo se usa en la interfaz. El estudio muestra:
- El color y el estado de cada lámina.
- El avance en vivo y un filtro por área.

La API agrega ese avance al resumen, que aparece en las tarjetas y en Inicio. La edición simultánea en tiempo real sigue fuera del MVP.

**Rediseño con el eje Meor Cultura.** La interfaz usa la paleta Cultura del Brand Book (p. 35), cuyo tono es «inspirador, cohesivo, amigable». Los elementos principales:
- Barra lateral oscura con un color por sección.
- Encabezados de color con las formas de la iconografía Cultura en movimiento suave.
- Página de Inicio con accesos rápidos, indicadores, reportes en curso y la opción de continuar donde se quedó.
- Búsqueda y creación con Ctrl+K.
- Botones redondeados con respuesta táctil y celebraciones breves al crear y al exportar.
- Respeto de «reducir movimiento».

**Desvío consciente del Design System:** la interfaz usa esquinas redondeadas, más color y movimiento con rebote ligero, a petición de MEOR. Las láminas y exportaciones no cambian: conservan la identidad corporativa del Brand Book.

## Parte 6 · Asistente MEOR (2026-12-02)

- Inteligencia propia, sin modelos de lenguaje externos ni locales. Todo es determinista y explicable: cada sugerencia indica la regla que la produjo y nada sale de la plataforma.
- Módulos en `backend/app/assistant/`:
  - `style.py`: guía de voz (nombres de marca, «Clase A», m², separador de miles, sin exclamaciones ni emoji) y compactación por frases de relleno.
  - `summarize.py`: resumen extractivo TextRank (solo oraciones originales).
  - `review.py`: revisión de marca con puntaje 0–100 y correcciones aplicables (estilo, íconos en amarillo). El contraste no se señala en combinaciones previstas por el sistema de diseño (eyebrow, folio y nota en tonos de marca; acentos amarillos de 24 px o más).
  - `data.py`: tabla pegada → tipo de gráfica, título y hallazgos calculados solo con los datos.
  - `planner.py`: descripción → plantilla, láminas y datos detectados (cliente, superficie, energía, ciudad, parque, periodo).
- API `/api/ai/*`: status, rewrite, review, data, plan, plan/create. `AI_PROVIDER=asistente` por omisión.
- Límites: no traduce ni redacta texto nuevo libre; eso requeriría un modelo.
- Pruebas: 159 de backend; e2e `test_asistente.py` 12/12.

## Guía de la Parte 7 (2026-12-03)

- `docs/Guia-Parte-7-Entra-ID.pdf` (fuente: `docs/guia-parte7/guia.html`, impresa con Edge sin encabezados). Registro de la aplicación SPA en Entra ID, ámbito `Studio.Access`, token v2, roles `Studio.Admin/Brand/Editor/Reader`, asignación obligatoria y configuración de `.env`.
- Compromisos que la guía describe y que entrega la Parte 7: variable `ENTRA_CLIENT_ID`, botón «Iniciar sesión con Microsoft» (MSAL), página Administración › Bitácora con filtro y CSV, y reasignar presentaciones de cuentas de prueba a su dueño real. El lanzador debe usar `http://localhost:5173` (Entra no acepta `127.0.0.1` como `localhost`).

## Reporte mensual colaborativo (2026-12-03)

- Migración `0002`: `presentations.period` (AAAA-MM), `presentations.collab` (JSON: responsables y fecha límite por área) y tabla `slide_comments` (comentario, devolución, aprobación).
- Permisos: el propietario o Marca administra; quien está asignado a un área edita solo las láminas de esa área (`services/collab.area_violations`, validado al guardar). No cambia datos generales, láminas ajenas ni su orden, y no aprueba. Una lámina aprobada no se cambia sin devolverla.
- Estado nuevo «aprobada» (solo quien revisa). Devolver exige comentario; aprobar resuelve las devoluciones abiertas.
- «Nuevo mes»: copia el reporte al periodo elegido, pone el avance en «pendiente», cambia «noviembre 2026» por «diciembre 2026» (ES/EN, respetando mayúsculas) en título, textos, tablas y notas, y recorre las fechas límite un mes.
- Interfaz: pestaña «Reporte» en el editor, insignia de comentarios abiertos en las miniaturas, «Mis pendientes del reporte» en Inicio.
- Pruebas: backend 162 (+3), e2e `test_reporte_colaborativo.py` 12/12.
- Pendiente: avisos por correo o Teams de fechas límite y devoluciones (requiere Entra ID / Graph, Parte 7).

## Familia One Pager (2026-12-03)

- Base: «MEOR Industrial Growth — Teaser Afores (dic-2026)», 2 páginas carta. El PDF es escaneado con capa OCR; medidas tomadas de la imagen.
- `backend/app/library/onepager.py`: carta vertical (816 × 1056), juego de fuentes `halyard` (Halyard Display + Lato, Design System). Esqueleto de bandas reutilizables: portada con fotografía y velo, tres razones, cifras, banda navy de portafolio con mapa, tarjetas de hitos, términos, cierre «Siguiente paso» y nota legal.
- 5 páginas (`onepager/propuesta`, `plataforma`, `resumen`, `proyecto`, `corporativo`) y 5 versiones: teaser de fondo (2 págs.), resumen de fondo, propuesta de inversión, oportunidad de proyecto y MEOR en una página. ES y EN.
- Ajuste a las reglas: la banda amarilla de «Siguiente paso» del original (≈ 9 % de la página) se hizo navy con regla amarilla; todas las páginas quedan bajo el 5 % sin excepción. Cifras, nombres, contactos y términos del original quedan como texto de ejemplo (el revisor del Asistente los marca).
- El mapa es un espacio de imagen con marcadores y etiquetas editables (no hay formas libres para dibujar México).
- Frontend: tipo común `Family` y utilidades `isLetter` / `unitOf` en `api/client.ts`; One Pager en Crear, Inicio, Plantillas, filtros, paleta Ctrl+K y selector de layouts.
- Asistente MEOR: intenciones para teaser, one pager de fondo, de proyecto y corporativo.
- Corrección general de exportación: python-pptx crea formas con `effectRef idx="2"` (sombra del tema de PowerPoint). Ahora se fija en 0 en cada lámina; afectaba a todas las familias.
- Pruebas: backend 189; e2e `test_onepager.py` 7/7.

## Colaboración sencilla · fases 1, 2, 3, 5, 6 y 4 (2026-12-03)

Orden acordado con el usuario: 1, 2, 3, 5, 6 y después 4, que queda lista para esperar a Entra ID.

- **Fase 1 · Mis pendientes.** Página `/pendientes` (barra lateral, con contador amarillo o rojo si hay vencidas). Una fila por lámina: entregar (sus áreas) o revisar (reportes que administra), vencidas primero, enlace directo `/p/:id?l=N&panel=reporte`. Endpoint `GET /api/reports/tasks`. En el editor: estado escrito en cada miniatura, leyenda de estados y filtro «Solo mis áreas».
- **Fase 2 · Tablero.** `/p/:id/tablero`: avance general, áreas en filas con responsables, fecha y comentarios, una tarjeta por lámina; filtros por estado y «Solo mis áreas»; quien administra aprueba desde la tarjeta.
- **Fase 3 · Crear sin pasos confusos.** Nuevo reporte en 3 pasos (plantilla y periodo; responsables y fechas, con «misma fecha para todas»; resumen) en una sola llamada `POST /api/reports`. «Preparar el siguiente mes» con vista previa (`GET /api/presentations/:id/new-month/preview`): láminas que regresan a Pendiente, textos de mes que cambian, responsables y fechas recorridas.
- **Fase 5 · Modo «Mi área».** Para quien colabora sin administrar: abre en el panel Reporte y filtrado a sus áreas, sin Forma, Ícono, Logotipo, Capas ni Versiones. Barra de acción sobre la lámina con el siguiente paso: «Marcar como lista» (se guarda de inmediato), «Seguir editando», «Comentar», «Siguiente: NN»; quien administra ve «Aprobar» y «Devolver».
- **Fase 6 · Orientación.** Recorrido de bienvenida de 4 pantallas (primera visita; botón «Ayuda» para volver a verlo). Lenguaje llano: «Guardado» sin número de revisión, «Otra persona hizo cambios · recargue la página», sin «layout» ni «excepción». Guía para la prueba con personas reales: `docs/prueba-usabilidad.md`.
- **Fase 4 · Avisos.** Tabla `notifications` (migración 0003). Avisos dentro de la plataforma (campana «Avisos» con contador) por asignación, entrega, devolución, aprobación, comentario, nuevo mes y fecha límite (un recordatorio por área y día). Envío externo detrás de `NOTIFY_CHANNEL`: `email` por Microsoft Graph `sendMail` con credenciales de cliente, o `teams` a un flujo de Workflows. Se encola en el worker después del commit; una falla de envío no bloquea el trabajo. Servicio `beat` (perfil `avisos`) para el recordatorio diario por correo.

### Defectos encontrados y corregidos en estas fases

- Al abrir el editor, una respuesta de carga lenta y anterior podía sobrescribir en pantalla un cambio ya guardado (doble carga de React en desarrollo). Ahora solo se aplica la carga más reciente (`useDocumentEditor`).
- «Marcar como lista» esperaba el autoguardado; si se cerraba la pestaña en ese segundo, la entrega se perdía. Ahora se guarda de inmediato.
- El tablero mostraba por un instante los datos del reporte anterior al navegar entre reportes.
- La campana mostraba avisos de reportes eliminados.

### Para activar correo o Teams (cuando exista Entra ID)

Correo:
1. En el registro de aplicación de Power Meor (o uno aparte para el servidor): **Permisos de API › Microsoft Graph › Permisos de aplicación › Mail.Send** y conceder consentimiento de administrador.
2. **Certificados y secretos › Nuevo secreto de cliente**. A diferencia del inicio de sesión (que no usa secreto), el envío de correo desde el servidor sí lo requiere.
3. Recomendado: limitar el permiso a un solo buzón con una directiva de acceso de aplicación de Exchange Online (`New-ApplicationAccessPolicy`), para que solo pueda enviar desde el buzón de Power Meor.
4. En `.env`: `NOTIFY_CHANNEL=email`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `NOTIFY_SENDER=powermeor@meor.com.mx`, `PUBLIC_URL` con la dirección real.
5. `docker compose up -d api worker` y, para el recordatorio diario, `docker compose --profile avisos up -d beat`.

Teams (a un canal):
1. En el canal, **Workflows › «Publicar en un canal cuando se reciba una solicitud de webhook»** y copiar la URL.
2. En `.env`: `NOTIFY_CHANNEL=teams`, `TEAMS_WEBHOOK_URL=<url>`, `PUBLIC_URL`.

Pruebas: backend 195 (envío por Graph y Teams simulados), e2e `test_colaboracion_simple.py` 17/17.

## Revisión de errores (2026-12-04)

Método: pruebas de backend (196), análisis estático (pyflakes, TypeScript estricto, reglas de hooks de React en 49 archivos), recorrido en vivo de todas las pantallas con los cuatro roles registrando errores de JavaScript, consola y red, revisión de registros de la API y el worker, y las 8 suites de Edge.

Corregido:
- **Cambio de presentación sin desmontar el editor.** Al pasar de una presentación a otra dentro del editor (por ejemplo, desde un aviso), un guardado pendiente podía enviarse con el id de la nueva y la lámina del enlace no se aplicaba. Ahora cada presentación y enlace monta un editor nuevo (`StudioKeyed` en `main.tsx`); el anterior guarda lo suyo al salir. Verificado: el cambio queda en A, B no se toca.
- **«Por revisar» para Marca y Admin.** Recibían las revisiones de todos los reportes; ahora solo quien es dueño del reporte, igual que en Inicio. Marca sigue pudiendo aprobar desde el tablero. Prueba `test_tasks_reviewer.py`.
- **Presentación inexistente o eliminada.** Mostraba solo un mensaje sin salida; ahora explica la causa y ofrece volver a Presentaciones o a Mis pendientes.
- Advertencias de React Router en la consola (opciones de la versión 7 activadas) e importación sin uso en `registry.py`.

Sin hallazgos: recorrido por roles sin errores de JavaScript, consola ni red; API y worker sin trazas de error.
