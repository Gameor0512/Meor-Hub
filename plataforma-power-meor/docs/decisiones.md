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
