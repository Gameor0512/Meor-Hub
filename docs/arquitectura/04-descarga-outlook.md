# 04. Estudio de la Descarga masiva de Outlook

## Código auditado

El código fuente llegó el 11 de diciembre de 2026 en la carpeta `Escritorio\base de datos` y en
`ana-programas.zip`; las dos copias son idénticas. Son 3,941 líneas de Python: `buscar_documentos_proveedor.py`
(motor, 2,366), `interfaz.py` (ventana Tkinter con el MEOR Design System, 1,210), `base_datos_excel.py` (lectura y
escritura de la base de proveedores, 293) e `Instalar.py`. **Todavía no está en el repositorio** (ver "Pasos").

## Cómo funciona hoy (comprobado en el código)

| Aspecto | Hoy |
|---|---|
| Conexión | `win32com.client.Dispatch("Outlook.Application")`, espacio MAPI. Requiere Outlook clásico abierto |
| Autenticación | La sesión de Outlook del empleado. **No guarda contraseñas ni tokens** (revisado: no hay credenciales en el código ni en los paquetes) |
| Buzón | Constante `BUZON` fija en el código con la dirección de un empleado. Se busca como cuenta o como buzón compartido; si no está en ese Outlook, el programa se detiene con un aviso |
| Dónde busca | Todas las carpetas del buzón salvo eliminados, correo no deseado, borradores, salida, RSS y conflictos; más "Archivo" y "Archivo en línea" |
| Filtro | `Items.Restrict` y `GetTable` con `urn:schemas:httpmail:hasattachment = 1`: solo correos con adjuntos. Sin límite de fechas (`DIAS_ATRAS = None`) |
| Selección | 5 modos: (1) proveedores de `proveedores.txt`, (2) búsquedas especiales de `busquedas_especiales.txt` (correos más palabras clave, también en la conversación completa), (3) ambas, (4) revisar uno por uno y catalogar, (5) todo de un proveedor |
| Clasificación | Proyecto por palabras clave (`proyectos.txt`, en orden); razón social por correo, dominio o **RFC leído del XML de las facturas**, contra `Base_de_datos_proveedores.xlsx` |
| Resultado | `<datos>\Prueba_Proveedores\<Proyecto>\<proveedor>\<año>\<mes>\archivo` o `<BÚSQUEDA>\<año>\<01 - ENERO>\archivo`, con `registro.csv` |
| Duplicados | Por huella del contenido (hash) y por identificador del mensaje; no por nombre |
| Adjuntos | Todos (`DESCARGAR_TODO = True`) menos las imágenes de firma; ZIP descomprimidos hasta 3 niveles; ZIP con contraseña se reportan |
| Cancelación | La ventana puede detener el proceso entre correos |
| Base de proveedores | Excel con FISO, razón social, RFC, teléfono y correo; respaldo automático antes de cada guardado |

Hallazgos del código:

- **El buzón está fijo en el código.** Cada empleado que lo instala depende de tener ese buzón agregado en su
  Outlook. Debe ser configurable (o, con Graph, el buzón del propio empleado más los compartidos que tenga).
- **La configuración mezcla código y datos.** Los `.txt` y el Excel traen correos y RFC de proveedores reales y
  viajan dentro del zip de instalación. Al versionar el programa, esos archivos deben quedar fuera del repositorio
  (como ya se hace con `credenciales.json` en Recibos).
- **Hay un registro de error de otra computadora** (`error_interfaz.txt`, Python 3.15, un `grid` dentro de un
  `pack`). La versión actual de `interfaz.py` corre en esta computadora; el registro es viejo, pero confirma que el
  programa se probó en versiones de Python distintas sin un entorno fijo.
- **No hay pruebas automáticas.** Toda la verificación depende de correr el programa contra un buzón real.
- **Versiones desalineadas.** El `Recibos-Meor.zip` que tiene Ana es la versión v21 del script anterior
  (`meor_recibos.py`), no la plataforma actual de Recibos (`plataforma-recibos`). Esto confirma la necesidad de un
  canal de actualización (documento 07).

Limitaciones comprobadas con documentación de Microsoft:

- El modelo de objetos de Outlook **no funciona sin sesión interactiva**: falla como servicio o tarea desatendida.
- El **Outlook nuevo no admite COM ni VBA**. Desde abril de 2026 el Outlook nuevo es el predeterminado; el clásico
  tiene soporte al menos hasta 2029. El programa actual tiene fecha de caducidad.

## Alternativas

| Criterio | A. Graph delegado (el empleado autoriza) | A'. Graph de aplicación (sin usuario) | B. Outlook local (hoy) | C. Servicio en la nube | D. Híbrido |
|---|---|---|---|---|---|
| Permiso | `Mail.Read` (o `Mail.Read.Shared` para buzones compartidos) | `Mail.Read` de aplicación, limitado con RBAC para aplicaciones de Exchange | Ninguno nuevo | El de A o A' | El de A |
| Consentimiento del administrador | No, salvo que el inquilino lo exija | **Sí** | No | Según A o A' | No |
| PC encendida | No | No | **Sí** | No | No para descargar |
| Outlook instalado | No | No | Sí, clásico | No | No |
| Costo de Graph | 0: las API de correo son estándar, incluidas en la licencia | 0 | 0 | 0 | 0 |
| Límite | 10,000 solicitudes por 10 minutos y 4 simultáneas, por aplicación y buzón | Igual | El de Outlook | Igual | Igual |
| Riesgo | Bajo: solo lee lo que el empleado ve | Alto si no se limita: lee todos los buzones | Medio: caduca con el Outlook nuevo | Depende del permiso | Bajo |

Cifras de capacidad: un adjunto cuesta 2 solicitudes (lista de mensajes por páginas de 50, más el adjunto). Con el
límite de 10,000 por 10 minutos se pueden bajar unos **4,000 adjuntos por buzón cada 10 minutos**. El volumen de
MEOR es menor en órdenes de magnitud; el límite real son las 4 solicitudes simultáneas.

## Recomendación: Graph delegado, ejecutado en la nube

```mermaid
sequenceDiagram
  participant E as Empleado
  participant H as MEOR Hub
  participant API as API de trabajos
  participant Q as Cola
  participant W as Worker
  participant G as Microsoft Graph
  participant SP as SharePoint
  E->>H: Abre Documentos de proveedores
  H->>E: Inicio de sesión de Entra ID (Mail.Read)
  E->>H: Correos o dominios, periodo, carpeta destino
  H->>API: Crea trabajo
  API->>Q: Encola
  W->>Q: Toma el trabajo
  loop por páginas de 50 mensajes
    W->>G: messages?$filter=from y fecha&$select=id,subject,receivedDateTime
    W->>G: attachments/{id}/$value (uno por uno, máximo 4 a la vez)
    W->>SP: Guarda en Proyecto\Proveedor\Año\Mes si el hash no existe
    W->>API: Avance y punto de reanudación
  end
  API->>E: Listo: N archivos, M duplicados omitidos
```

Por qué:

- **Quita la dependencia de la PC y de Outlook clásico**, que es la limitación principal y caduca.
- **No requiere permisos globales.** Con permisos delegados, el programa solo ve lo que el empleado ve. El permiso
  de aplicación queda como alternativa solo si se necesita bajar buzones sin que su dueño inicie sesión; entonces
  se limita con RBAC para aplicaciones de Exchange a un grupo de buzones (las Application Access Policies son el
  mecanismo anterior y no deben usarse en configuraciones nuevas).
- **El destino sigue siendo SharePoint**, donde ya trabajan, en lugar de un almacenamiento nuevo. El permiso
  `Sites.Selected` limita la escritura a la biblioteca elegida. Costo de almacenamiento adicional: 0, dentro de la
  cuota de SharePoint del inquilino (pendiente de confirmar la cuota disponible).
- **Idempotente:** la clave de cada adjunto es `messageId + attachmentId` y el SHA-256 del contenido. Un trabajo
  interrumpido se reanuda desde la última página guardada.
- **Los correos no se guardan.** Solo adjuntos y metadatos (remitente, asunto, fecha, ruta) en el registro, igual que
  `registro.csv` hoy. Retención del registro: la que defina Contraloría.
- **Tokens:** el token de actualización de Entra ID se guarda cifrado en Key Vault, se usa solo para ese trabajo y
  se borra al terminar. Nunca se guarda la contraseña de Microsoft 365.

Por qué se descartan las otras:

- **B (local):** funciona hoy, pero no puede correr desatendida y deja de funcionar cuando el Outlook nuevo sustituya
  al clásico. Se mantiene mientras se construye la versión con Graph.
- **A' (aplicación) como opción por defecto:** daría a un servicio acceso de lectura a todos los buzones de MEOR.
  Sin necesidad demostrada, es un riesgo innecesario.
- **D (agente local):** no resuelve nada que Graph no resuelva y suma otro programa que actualizar.
- **Graph Data Connect:** está pensado para extracciones masivas de toda la organización; excede la necesidad.

## Costos

| Concepto | Costo mensual |
|---|---|
| Microsoft Graph (correo) | 0: incluido en la licencia de Microsoft 365 |
| Worker en Container Apps (unas 2 horas al día, 0.5 vCPU) | Dentro del saldo gratuito mensual del ambiente de Power Meor |
| Cola | Centavos (la misma de Power Meor) |
| Almacenamiento | 0 si el destino es SharePoint |
| Key Vault | Centavos (el mismo de Power Meor) |

El costo real está en el desarrollo y en las pruebas, no en la infraestructura.

## Pasos y autorizaciones

1. ~~Conseguir el código~~ (hecho, auditado arriba). Versionarlo en `plataforma-proveedores/` con los `.txt` y el
   Excel de proveedores fuera del repositorio, solo como plantillas sin datos, y con `BUZON` configurable.
2. Separar la lógica que no depende de Outlook (clasificación por proyecto, nombres, RFC del XML, huella de
   duplicados, ZIP, estructura de carpetas) del acceso a Outlook. Esa parte se reutiliza tal cual con Graph; solo
   cambia la capa que lista correos y baja adjuntos.
3. Prototipo local con Graph delegado contra un buzón de prueba, sin descargas masivas reales.
4. Comparar resultados con el programa actual sobre el mismo periodo y remitente, usando `registro.csv` de ambos.
5. **Requiere autorización:** registro de aplicación en Entra ID, permisos `Mail.Read` y `Sites.Selected`, y
   la primera descarga real.
