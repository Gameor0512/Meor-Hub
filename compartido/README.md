# Código compartido de MEOR Hub

## graph_meor: Microsoft Graph

Módulo común para las versiones web de las plataformas. No usa dependencias externas para hablar con Graph
(solo la biblioteca estándar); `msal` y `PyJWT` se cargan únicamente al pedir tokens reales.

| Archivo | Qué hace |
|---|---|
| `config.py` | Lee la configuración de variables de entorno. Nada va en el código. |
| `cliente.py` | Llamadas a Graph: reintentos con `Retry-After`, páginas con `@odata.nextLink`, errores en español. |
| `tokens.py` | Validación del token de la página y cambio por uno de Graph (On-Behalf-Of); token de aplicación para avisos. |
| `correo.py` | Correos con adjuntos de Outlook por periodo y remitente o dominio, buzones compartidos, sin duplicados. |
| `sharepoint.py` | Abrir y guardar Excel en el sitio autorizado sin pisar cambios de otros (eTag e `If-Match`). |
| `avisos.py` | Correo de avisos de Power Meor desde el buzón autorizado. |
| `simulador.py` | Graph en memoria con los mismos códigos y formas de respuesta, para pruebas sin red ni credenciales. |

### Variables de entorno (Vercel › Project Settings › Environment Variables)

| Variable | Valor |
|---|---|
| `MEOR_TENANT_ID` | Directory (tenant) ID |
| `MEOR_CLIENT_ID` | Application (client) ID del registro «MEOR Hub» |
| `MEOR_CLIENT_SECRET` | Secreto del servidor (solo en Vercel; vence y se rota) |
| `MEOR_SHAREPOINT_SITIO` | `<inquilino>.sharepoint.com:/sites/<sitio>` |
| `MEOR_BUZON_AVISOS` | Buzón de avisos de Power Meor (opcional) |
| `MEOR_GRAPH_SIMULADO` | `1` para usar el simulador sin credenciales |

Los permisos y pasos para Sistemas están en `docs/entra/Registro de MEOR Hub en Microsoft Entra ID.pdf`.

### Pruebas

```powershell
python compartido\pruebas\prueba_graph.py   # Graph simulado: sin red, sin credenciales, sin datos reales
```

Cubren correo (periodo, remitentes, dominios, buzón compartido, adjuntos en línea, duplicados, páginas),
límites (429), sesión vencida (401), SharePoint (sitio autorizado, 403 en otro sitio, 412, 423, 409) y avisos
(remitente autorizado, 403 con otro). La última prueba descarga un Excel de agua del SharePoint simulado, lo edita con
`plataforma-agua` y lo vuelve a subir.
