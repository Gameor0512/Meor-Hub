# 04. Estudio de la Descarga masiva de Outlook

## Limitación de la auditoría

**El código fuente de "Documentos de proveedores" no está en el repositorio ni en esta computadora.** Se distribuye
como zip desde el OneDrive de otra persona (`descargas.js`, clave `proveedores`). Lo siguiente sale de la guía
publicada (`proveedores/index.html`), que describe la interfaz con detalle. Antes de cualquier cambio hay que traer
el código al repositorio y auditarlo.

## Cómo funciona hoy (según la guía)

| Aspecto | Hoy |
|---|---|
| Conexión | Outlook clásico abierto, con el buzón configurado. Usa el modelo de objetos de Outlook (COM) |
| Autenticación | La sesión de Outlook del empleado; el programa no guarda contraseñas |
| Buzones | Campo BUZÓN: cualquier buzón visible en ese Outlook |
| Selección | Correos o dominios (`@empresa.com`), lista `proveedores.txt`, tipo (Proveedores, Clientes, Otros) y año inicial; búsquedas especiales por fideicomiso |
| Resultado | `Proyecto\Proveedor\Año\Mes\archivo` o `FIDEICOMISO\Año\Mes\archivo`, más `registro.csv` |
| Duplicados | Si el archivo ya existe, no se guarda otra vez |
| Adjuntos | Guarda ZIP y los descomprime, incluso ZIP dentro de ZIP |
| Base de proveedores | `Base_de_datos_proveedores.xlsx`, se edita en la pestaña propia |
| Fallas | Pendiente de validación: la guía no lo describe |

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

1. Traer el código actual al repositorio y auditarlo (necesita a quien lo administra).
2. Prototipo local con Graph delegado contra un buzón de prueba, sin descargas masivas reales.
3. Comparar resultados con el programa actual sobre el mismo periodo y remitente.
4. **Requiere autorización:** registro de aplicación en Entra ID, permisos `Mail.Read` y `Sites.Selected`, y
   la primera descarga real.
