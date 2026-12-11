# 02. Arquitectura recomendada (preliminar)

## Principio

**Monolito modular con despliegue por aplicación, no microservicios.** MEOR tiene cinco aplicaciones, decenas de
usuarios y un equipo pequeño. Los microservicios suman red, contratos y monitoreo por servicio sin beneficio a esta
escala. Cada aplicación es una imagen de contenedor propia que se despliega sola (Container Apps permite revisiones
independientes), y comparte solo identidad, documentos, trabajos y bitácora.

```mermaid
flowchart TB
  subgraph Empleado
    NAV[Navegador]
    REC[Recibos de servicios<br/>app local con actualizador]
  end
  subgraph Microsoft 365 de MEOR
    ENTRA[Entra ID<br/>SSO y grupos]
    GRAPH[Graph<br/>correo y SharePoint]
    SP[(SharePoint<br/>01. - Inmuebles y proveedores)]
  end
  subgraph Azure México Central
    HUB[MEOR Hub<br/>Static Web Apps]
    subgraph Container Apps
      PM[Power Meor]
      VIA[Viáticos web]
      PROV[Documentos de proveedores]
      AGUA[Lecturas de agua]
      WK[Workers por cola]
    end
    PG[(PostgreSQL<br/>un esquema por app)]
    BLOB[(Blob Storage)]
    SB[Service Bus]
    KV[Key Vault]
    LOG[Log Analytics]
  end
  NAV --> HUB --> PM & VIA & PROV & AGUA
  NAV -.-> ENTRA
  PM & VIA & PROV & AGUA --> PG & SB & KV & LOG
  SB --> WK --> BLOB & GRAPH
  GRAPH --> SP
  REC --> SP
  REC -. registro de recibos .-> SP
```

## Servicios compartidos y su frontera

| Servicio | Compartido | Cómo | Independiente |
|---|---|---|---|
| Identidad | Sí | Entra ID; un registro por aplicación con sus roles; grupos de Entra para dar acceso | Los roles de cada app (Studio.Admin, etc.) |
| Catálogo | Sí | Un `catalogo.json` versionado en el repositorio que el portal lee: nombre, ícono, área, versión, tipo, grupo con acceso, manual | — |
| Documentos | Sí, como **biblioteca** | Paquete `comun/documentos` con XML CFDI, texto nativo, OCR y QR del SAT, extraído de Viáticos | Las reglas de cada tipo de documento |
| Trabajos en segundo plano | Sí, como **patrón** | Service Bus con una cola por aplicación | Workers de cada app |
| Base de datos | Servidor compartido | Un esquema y un usuario por aplicación; ninguna app lee el esquema de otra | Migraciones de cada app |
| Archivos | Cuenta compartida | Un contenedor por aplicación | — |
| Bitácora y monitoreo | Sí | Log Analytics con la etiqueta de la app | Alertas por app |
| Notificaciones | Sí | Graph Mail.Send desde un buzón de servicio y Teams | El texto de cada aviso |
| Comunicación entre apps | No por ahora | Ninguna app necesita llamar a otra. Si llega a hacerlo: API HTTP versionada (`/api/v1`) con token de Entra, nunca acceso directo a la base | — |

## Riesgos y limitaciones

| Riesgo | Efecto | Mitigación |
|---|---|---|
| El sitio publicado no sale del repositorio | Lo que se sube no llega a los empleados | Corregir la conexión de Vercel o pasar a Static Web Apps (decisión 11-D1) |
| Código de Documentos de proveedores fuera del repositorio | No se puede auditar ni mantener | Traerlo al repositorio antes de cualquier cambio |
| Outlook clásico caduca | El programa de proveedores deja de funcionar | Versión con Graph (04) |
| Recibos depende de CAPTCHA y de los portales | No puede ser web ni desatendido | Se queda local; distribución con actualizador |
| PDF de JMAS vacíos aceptados como válidos | Faltan recibos sin aviso | Corregir `ya_existe()` |
| Lecturas de agua depende de Claude y no está versionada | Si cambia la plataforma, se pierde | Versionar su HTML en el repositorio; probar el OCR de Windows con fotos reales |
| Licencias de tipografías para servidor | Exportaciones con Lato en lugar de Halyard | Pendiente con marca |
| Precios en dólares | El costo sube con el tipo de cambio | Presupuesto con 15 % de margen |
| Viáticos web pierde el OCR de Windows | Más costo o menos exactitud en fotos | XML y texto primero; Document Intelligence solo para imágenes (500 páginas gratis al mes) |

## Oportunidades de ahorro

Ver [09](09-costos-preliminares.md). La principal: **no subir a la nube lo que no lo necesita** (Recibos) y no pagar
alta disponibilidad mientras una hora sin servicio no tenga un costo de negocio medible.

## Qué no se recomienda

- Microservicios, API Gateway administrado o service mesh.
- Un sistema propio de distribución de software.
- Un agente local genérico que reciba órdenes del navegador.
- Electron.
- Modelos de lenguaje como lector principal de documentos.
- Permisos de aplicación sobre todos los buzones.
