# 11. Registro de decisiones arquitectónicas

Estado posible: **Propuesta** (falta aprobación de MEOR), **Aceptada**, **Descartada**.

## D1. Publicación del portal

- **Problema:** Vercel no publica desde este repositorio; los pushes de diciembre no llegaron al sitio.
- **Alternativas:** reconectar Vercel al repositorio; Static Web Apps Free; seguir igual.
- **Evidencia:** `git ls-remote` en `eb92bd3`; sitio con fecha del 9 de diciembre; tres páginas que no coinciden con ningún commit.
- **Costo:** $0 en las dos primeras.
- **Decisión:** Propuesta: Static Web Apps cuando exista la suscripción de Azure; mientras, reconectar Vercel.
- **Consecuencia:** un solo origen de verdad para el portal.

## D2. Monolito modular con despliegue por aplicación

- **Problema:** integrar cinco apps sin acoplar sus versiones.
- **Alternativas:** microservicios; monolito único; monolito modular con una imagen por app.
- **Evidencia:** 5 apps, menos de 100 usuarios de Power Meor previstos, equipo pequeño.
- **Ventajas:** cada app se publica sola; servicios comunes sin red entre ellas.
- **Desventajas:** una base compartida exige disciplina de esquemas.
- **Decisión:** Propuesta.

## D3. Lectura de recibos de agua: XML, después texto, después OCR

- **Problema:** extraer importe, periodo y cuenta de los recibos de agua.
- **Alternativas:** OCR de Windows; otro OCR local; OCR en la nube; texto nativo; híbrido.
- **Evidencia:** benchmark de [03](03-ocr-recibos-agua.md): 80/80 campos con texto nativo; 67/80 con OCR a 250 dpi y reglas; 32/80 en calidad de foto.
- **Costo:** $0.
- **Decisión:** Propuesta: híbrido dentro de Recibos de servicios, sin plataforma nueva.
- **Consecuencia:** el lector documental de Viáticos se vuelve una biblioteca compartida.

## D4. Lecturas de agua San Lorenzo se queda con Claude hasta probar el OCR

- **Problema:** la página lee medidores con Claude; se pidió evaluar el OCR de Windows.
- **Evidencia:** la página lee fotos de medidores, no recibos. No hay fotos de medidores en el equipo para medir.
- **Decisión:** Propuesta: prueba con 10 fotos reales; reemplazar solo con 95 % de lecturas exactas.

## D5. Documentos de proveedores con Graph delegado en la nube

- **Problema:** depende de Outlook clásico y de una PC encendida.
- **Alternativas:** Outlook local; Graph delegado; Graph de aplicación; agente local.
- **Evidencia:** COM no funciona desatendido; el Outlook nuevo no admite COM; Graph de correo no tiene costo adicional; límite de 10,000 solicitudes por 10 minutos por buzón.
- **Decisión:** Propuesta. El permiso de aplicación queda descartado como opción por defecto.
- **Consecuencia:** hace falta traer el código actual al repositorio y un registro en Entra ID (requiere autorización).

## D6. Híbrido: todo web salvo Recibos de servicios

- **Evidencia:** matriz de [05](05-web-escritorio-hibrido.md): web 51, híbrido 46, local 38; web completo no es viable por el CAPTCHA.
- **Decisión:** Propuesta.

## D7. Sin sistema propio de distribución

- **Evidencia:** Tauri con actualizador firmado ya funciona en Power Meor; las apps web no se instalan.
- **Decisión:** Propuesta: Tauri para Recibos o Intune si la licencia lo incluye.

## D8. Azure, México Central, escenario B

- **Evidencia:** Cloud Studio: $804 al mes con 50 empleados en Azure contra $1,767 en AWS; Entra ID y Graph en el mismo inquilino.
- **Excepción:** con alta disponibilidad, AWS cuesta menos. Se compara de nuevo si se pasa al escenario C.
- **Decisión:** Propuesta, reemplazada por D9.

## D9. Plataformas web en Vercel Pro

- **Problema:** las plataformas deben correr también en la web, no solo como apps locales.
- **Alternativas:** Azure (D8); Vercel Pro.
- **Decisión:** Aprobada por Gerardo Gamboa el 11 de diciembre de 2026: Vercel Pro, que él contrata. Reemplaza a D8.
- **Consecuencia:** el inicio de sesión y los datos van por Microsoft Entra ID y Graph (registro «MEOR Hub», ver
  `docs/entra`); la única plataforma con clave de API es Lecturas de agua.

## D10. Viáticos en la web con OCR combinado

- **Evidencia:** comparación del 11 de diciembre de 2026 con copias de 4 comprobantes reales y fotos simuladas: OCR de
  Windows 71 % de campos correctos en fotos, Tesseract 57 % y de 7 a 38 segundos por página. Los 4 traían QR del SAT,
  que da total y RFC exactos sin OCR.
- **Decisión:** Aprobada por Gerardo Gamboa el 15 de diciembre de 2026:
  - Las facturas pueden pasar por el servidor de Vercel.
  - Orden de lectura: XML del CFDI, texto del PDF, QR del SAT; para fotos y escaneos, OCR de Windows si el programa
    local de Viáticos está instalado en el equipo; si no, Tesseract en el navegador solo propone fecha y folio y la
    persona confirma.
- **Consecuencia:** repetir la comparación con 15 a 20 fotos reales de tickets antes de publicar.
