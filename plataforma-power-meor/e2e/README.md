# Pruebas en navegador (Edge)

Prueban el uso real con ratón y teclado contra la plataforma levantada con `docker compose up -d`. Usan Microsoft Edge instalado (no descargan navegadores) y crean presentaciones de prueba con el usuario `editor.prueba@meor.com.mx`, que borran al terminar.

```powershell
python -m venv .venv-e2e
.venv-e2e\Scripts\pip install -r e2e\requirements.txt
.venv-e2e\Scripts\python e2e\test_editor.py C:\Temp            # Parte 2 · editor (17 verificaciones)
.venv-e2e\Scripts\python e2e\test_plantillas.py C:\Temp        # Parte 3 · plantillas
.venv-e2e\Scripts\python e2e\test_tablas_graficas.py C:\Temp   # Parte 4 · tablas y gráficas (12)
.venv-e2e\Scripts\python e2e\test_exportacion.py C:\Temp       # Parte 5 · exportación PPTX y PDF (9)
```

El argumento es la carpeta donde se guardan las capturas de pantalla.
