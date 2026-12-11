# 09. Estudio de costos (preliminar)

Precios de lista consultados el 10 y 11 de diciembre de 2026 en la API de precios minoristas de Azure y en la API de
listas de precios de AWS, región México Central. Tipo de cambio FIX de Banxico del 10 de diciembre de 2026:
19.8703 MXN por USD. Montos **sin IVA**. No incluye salarios ni horas de desarrollo. El modelo de cálculo es el del
artefacto *Cloud Architecture & DevOps Engineering Studio*, que permite cambiar cada supuesto.

## Supuestos por tamaño

| Supuesto | Regla | Estado |
|---|---|---|
| Usuarios de Power Meor | 60 % de los empleados | Supuesto |
| Concurrencia | Pico de 6 personas por cada 30 usuarios | Supuesto |
| PDF por día hábil | 1.33 por usuario | Supuesto, derivado de 40 al día con 30 usuarios |
| Tiempo por PDF | 35 s | Medido: 30 a 37 s por 13 láminas |
| Archivos | 1 GB por usuario y 0.7 GB más por año | Supuesto |
| Páginas de OCR de Viáticos | 10 por empleado al mes | Supuesto |
| Recibos y Lecturas de agua | Sin costo de nube (local y artefacto) | Decisión de 05 |
| Documentos de proveedores | Dentro del saldo gratuito de Container Apps; destino SharePoint | Ver 04 |

## Arquitectura en la nube por número de empleados (escenario B; C arriba de 80 usuarios)

| Empleados | Escenario | Azure al mes | Azure al año | Azure 3 años | Azure 5 años | AWS al mes | AWS 5 años |
|---|---|---|---|---|---|---|---|
| 25 | B | $692 | $8,308 | $25,318 | $42,648 | $1,706 | $103,292 |
| 50 | B | $804 | $9,645 | $29,687 | $50,338 | $1,767 | $107,782 |
| 100 | B | $1,093 | $13,121 | $40,868 | $69,832 | $1,914 | $118,396 |
| 150 | C | $9,206 | $110,469 | $333,662 | $558,681 | $4,953 | $302,508 |

- El salto a 150 empleados viene de la **regla de pasar a alta disponibilidad**, no de la carga. Con 90 usuarios,
  el escenario B con la base subida a B2s (2 vCore, 4 GiB, 54.60 USD al mes) cuesta unos $2,000 al mes. La alta
  disponibilidad solo se justifica si una caída de una hora tiene un costo de negocio mayor que la diferencia.
- Con alta disponibilidad, **AWS es más barato** porque permite Multi-AZ en una base pequeña; Azure exige el nivel
  General Purpose.
- Inversión inicial de infraestructura: un mes de ambiente de pruebas, unos $660. No hay licencias ni pagos iniciales.

## Los cinco presupuestos

| Escenario | Qué incluye | Costo de nube al mes (50 empleados) | Costo oculto |
|---|---|---|---|
| 1. Plataforma web | Todo en la nube salvo Recibos, que no se puede | No viable completo | — |
| 2. Aplicaciones locales (hoy) | 5 apps en cada PC | $0 | Cada actualización es una reinstalación por PC; datos y credenciales dispersos; Outlook clásico caduca |
| 3. Híbrida (recomendada) | Portal, Power Meor, Viáticos, Outlook y Lecturas en la nube; Recibos local con actualizador | $804 | Certificado de firma si se usa MSIX (pendiente de cotización) |
| 4. Nube completa | Lo anterior más Recibos en la nube | No viable: CAPTCHA manual y bloqueo de IP | — |
| 5. Nube más infraestructura propia | Servidor en oficina con Docker Compose | Hardware y luz pendientes de cotización | Respaldo, parches, disponibilidad y acceso externo a cargo de MEOR |

La arquitectura propia (5) solo conviene si ya existe un servidor con respaldo y conexión estable. Con $804 al mes en
la nube, el ahorro posible es menor que el costo de operar un servidor.

## Costos que no salen de la nube

| Concepto | Estado |
|---|---|
| Microsoft 365, Entra ID, Graph, SharePoint | Incluidos en las licencias actuales |
| Intune | Pendiente: depende del plan de licencias de MEOR |
| Certificado de firma de código | Pendiente de cotización |
| Dominio `meor.com.mx` | Ya existe; Azure DNS cuesta 0.50 USD al mes por zona si se administra ahí |
| Vercel | Hobby, $0. Se reemplaza por Static Web Apps Free, $0 |
| Licencias de tipografías para servidor (Halyard, GT America) | Pendiente desde la Parte 5 de Power Meor |

## Oportunidades de ahorro

- Cola administrada en lugar de Redis: 17.67 USD al mes menos.
- API que se apaga sin uso: el escenario A cuesta 13 % menos que B.
- Destino SharePoint para Outlook en lugar de Blob Storage: almacenamiento adicional $0.
- XML y texto nativo antes que OCR: 0 páginas de OCR en la nube para recibos de CESPM y SADM.
- No pasar a alta disponibilidad por número de usuarios, sino por costo de una caída.
