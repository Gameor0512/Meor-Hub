# Arquitectura de MEOR Hub

Fase 1 (auditoría) y primera parte de la fase 2 (investigación de OCR de agua y de Outlook). Corte: 11 de
diciembre de 2026.

| Documento | Estado |
|---|---|
| [01. Diagnóstico](01-diagnostico.md): estado real, inventario, diagrama actual, matriz | Listo |
| [02. Arquitectura recomendada](02-arquitectura-preliminar.md): servicios compartidos, riesgos | Preliminar |
| [03. OCR de recibos de agua](03-ocr-recibos-agua.md): benchmark con recibos reales | Listo, incluida la prueba con 30 fotos de medidores |
| [04. Descarga masiva de Outlook](04-descarga-outlook.md) | Listo, con el código auditado; falta versionarlo en el repositorio |
| [05. Web, escritorio o híbrido](05-web-escritorio-hibrido.md) | Preliminar |
| 06. Sistema de aplicaciones (catálogo) | Pendiente, fase 3 |
| 07. Sistema de actualizaciones | Pendiente, fase 3 |
| 08. Infraestructura | Cubierto por el artefacto Cloud Studio; falta integrarlo aquí |
| [09. Costos](09-costos-preliminares.md) | Preliminar |
| 10. Plan de implementación | Pendiente, después de aprobar las decisiones |
| [11. Decisiones](11-decisiones.md) | 8 propuestas |
| [evidencia/bench_agua.py](evidencia/bench_agua.py) | Script reproducible del benchmark (sin datos reales) |

## Respuestas preliminares a las 15 preguntas

1. **¿Solo web?** No: Recibos necesita la PC por el CAPTCHA. Todo lo demás, sí.
2. **¿Tienda de aplicaciones?** Como catálogo con permisos, sí. Como tienda de instaladores, no: solo una app se instalaría.
3. **¿Apps Windows independientes?** Solo Recibos. Power Meor escritorio se mantiene para el modo sin servidor.
4. **¿Actualización automática de lo instalado?** Sí, con el actualizador de Tauri ya probado o con Intune si la licencia lo incluye.
5. **¿PWA y servicios web?** Sí para 4 de 5 apps.
6. **¿Qué necesita procesamiento local?** Recibos de servicios. El OCR de Windows deja de ser necesario si Viáticos pasa a la nube.
7. **¿OCR de Windows en Recibos?** Sí, como respaldo: 84 % de campos a 250 dpi. Antes van el XML y el texto nativo, que resuelven los recibos de CESPM y SADM sin OCR.
8. **¿Outlook en la nube?** Sí, con Graph delegado.
9. **¿Graph frente a Outlook COM?** Sí: no requiere PC, no caduca con el Outlook nuevo y no cuesta más.
10. **¿Qué compartir?** Identidad, catálogo, biblioteca de documentos, colas, bitácora, notificaciones.
11. **¿Qué mantener independiente?** Lógica, esquema de datos, roles, despliegue y versión de cada app.
12. **¿Más económica a 3 y 5 años?** Local cuesta $0 en nube pero no se puede actualizar. Entre las viables, híbrida en Azure: $29,687 a 3 años y $50,338 a 5 con 50 empleados.
13. **¿Más sencilla de mantener?** Híbrida: una sola app local.
14. **¿Incorporar apps sin reconstruir?** Catálogo más una imagen de contenedor por app con el mismo inicio de sesión.
15. **¿Menos riesgo?** Migrar por etapas, conservando cada app local hasta que su versión web pase la prueba con los mismos datos.

## Siguientes pasos que no requieren autorización

- Corregir `ya_existe()` en Recibos (PDF vacíos de JMAS) en esta rama, con prueba.
- Extraer el lector documental de Viáticos a una biblioteca compartida sin cambiar su comportamiento.
- Reglas de CESPM y SADM para Recibos, verificadas con el banco de pruebas.
- Validación determinista en Lecturas de agua con las mismas reglas de la hoja "Validaciones" del Excel maestro.
- Versionar Documentos de proveedores en `plataforma-proveedores/`, sin datos de proveedores y con el buzón
  configurable.

## Evidencia

- [evidencia/bench_agua.py](evidencia/bench_agua.py): OCR de Windows contra texto nativo en 17 recibos.
- [evidencia/bench_medidores.py](evidencia/bench_medidores.py): OCR de Windows sobre 30 fotos de medidores.
  Ninguno de los dos scripts guarda datos reales en el repositorio; leen copias locales.

## Requieren autorización

- Subir esta rama o fusionarla en `main`.
- Registro de aplicaciones en Entra ID, permisos `Mail.Read` y `Sites.Selected`.
- Suscripción de Azure y cualquier gasto.
- Descargas masivas reales de correo.
