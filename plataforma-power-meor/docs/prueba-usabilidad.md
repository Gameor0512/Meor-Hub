# Prueba de usabilidad · Colaboración en el reporte mensual

Objetivo: comprobar que una persona de cualquier área encuentra su pendiente, lo entrega y entiende la revisión sin ayuda.

## Participantes

- De 3 a 5 personas de áreas distintas (Regulatorio, Desarrollo y Property, Finanzas, Comercial y quien administra el reporte).
- Que no hayan usado Power Meor antes, o que lo hayan usado poco.
- 20 minutos por persona, una a la vez.

## Preparación (quien conduce)

1. Crear un reporte de prueba con **Crear › Reporte a inversionistas** y asignar a cada participante su área con fecha límite. Dejar una fecha ya vencida.
2. Marcar una lámina como «Lista» en el área de quien administra, para que tenga algo que revisar.
3. Borrar el recorrido visto del navegador del participante (o usar una ventana nueva) para que aparezca la bienvenida.

## Tareas

Leer cada tarea en voz alta, sin explicar dónde está nada. Pedir que piensen en voz alta.

| # | Tarea | Éxito |
|---|---|---|
| 1 | «Averigüe qué le toca entregar y para cuándo.» | Llega a Mis pendientes y menciona la fecha vencida. |
| 2 | «Abra la lámina más urgente y cambie la cifra principal.» | Abre la lámina desde la lista y edita el texto. |
| 3 | «Entregue la lámina.» | Presiona «Marcar como lista». |
| 4 | «Deje una pregunta a quien revisa.» | Escribe un comentario en la lámina. |
| 5 | «Vaya a la siguiente lámina que le falta.» | Usa «Siguiente» o vuelve a Mis pendientes. |
| 6 | Solo quien administra: «Revise el avance y apruebe o devuelva una lámina.» | Usa el Tablero; aprueba o devuelve con comentario. |
| 7 | Solo quien administra: «Prepare el reporte del mes siguiente.» | Usa «Siguiente mes» y entiende la vista previa. |

## Qué medir

| Medida | Meta |
|---|---|
| Tiempo para la tarea 1 | Menos de 30 segundos |
| Clics de Inicio a la lámina pendiente (tarea 2) | 2 |
| Tareas completadas sin ayuda | 6 de 7 o más |
| Dudas sobre qué significa un estado | Ninguna |
| Calificación de facilidad (1 a 5) al final | 4 o más |

## Al terminar, preguntar

1. ¿Qué fue lo más confuso?
2. ¿Hubo algún botón o palabra que no entendió?
3. ¿Qué le gustaría que la plataforma le avisara?

## Registro

| Participante | Área | T1 (s) | Clics T2 | Tareas sin ayuda | Facilidad | Comentarios |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |
| | | | | | | |

Compartir el registro con el equipo de Power Meor para ajustar textos, orden de botones y avisos.

## Referencia automática

La prueba `e2e/test_colaboracion_simple.py` verifica en Edge el mismo recorrido: dos clics de Inicio a la lámina, contador en rojo con vencidas, modo «Mi área», entrega, aprobación desde el tablero, siguiente mes y recorrido de ayuda.
