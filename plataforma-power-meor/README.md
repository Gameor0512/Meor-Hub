# Power Meor · Corporate Presentation Studio

Plataforma interna para crear, editar, versionar y exportar presentaciones con la identidad MEOR. Corre de tres formas con el mismo código:

| Modo | Para qué | Cómo |
|---|---|---|
| **App de escritorio** (recomendado) | Una persona en su PC, sin Python ni Docker | Instalador `PowerMeor-instalador.exe`, se actualiza solo. El modo local empaquetado con Tauri. Ver [escritorio/README.md](escritorio/README.md). |
| **Local** (MEOR Hub) | Una persona en su PC, con Python | `Instalar requisitos.bat` y el acceso **Power Meor**. SQLite, archivos en carpeta, PDF con PowerPoint. Puerto 8768. Ver [local/README.md](local/README.md). |
| **Servidor** | Varias personas, On-Premise | Docker Compose: PostgreSQL, Redis, S3 y worker. Lo que sigue en este documento. |

## App de escritorio (modo servidor con Docker)

Doble clic en **Power Meor** (Escritorio o menú Inicio). Si la plataforma no está corriendo, el lanzador inicia Docker Desktop y los servicios, y luego abre la app en su propia ventana. Si instaló el modo local, su acceso **Power Meor** abre el modo local en su lugar. Para recrear los accesos directos de Docker:

```powershell
powershell -ExecutionPolicy Bypass -File desktop\install-shortcut.ps1
```

## Arranque manual

Requisitos: Docker Desktop.

```bash
docker compose up -d --build
```

| Servicio | Dirección | Uso |
|---|---|---|
| Aplicación | http://127.0.0.1:5173 | Interfaz (Vite + React) |
| API | http://127.0.0.1:8000/api/docs | FastAPI, documentación interactiva |
| Salud | http://127.0.0.1:8000/api/health | Base de datos, Redis y almacenamiento |
| PostgreSQL | 127.0.0.1:55432 | Usuario y base `studio` (el 5432 está reservado en Windows) |
| S3 (SeaweedFS) | 127.0.0.1:8333 | Recursos y exportaciones |

En desarrollo se entra con el acceso de prueba (correo @meor.com.mx y rol). Ese acceso queda bloqueado si `ENV=production`.

## Estructura

```
brand/        Fuente de la marca para las láminas: tema, íconos, logotipos, fuentes
  themes/     meor-brandbook.json (colores Brand Book, juegos de fuentes, escala, márgenes)
  icons/      49 íconos SVG + manifest.json (generados por scripts/build_icons.py)
backend/      FastAPI + SQLAlchemy + Alembic + Celery
  app/schemas/document.py   Modelo nativo v1 (referencia única del documento)
frontend/     React + TypeScript
  src/model/document.gen.ts Tipos generados desde el modelo de Python
infra/        Configuración de servicios (SeaweedFS)
scripts/      build_icons.py, build_app_icon.py
desktop/      Ícono, lanzador y accesos directos de la app Power Meor
backend/app/library/  Layouts (comercial.py, ficha.py) y plantillas (registry.py)
docs/         decisiones.md
```

## Exportación

El worker (`backend/Dockerfile.worker`) incluye LibreOffice y no monta el código, para que las importaciones sean rápidas. Después de cambiar `backend/`:

```bash
docker compose up -d --build worker
```

## Tareas frecuentes

```bash
# Pruebas del backend
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m pytest -q

# Si cambia el modelo nativo: regenerar esquema y tipos del frontend
.venv/Scripts/python scripts/export_schema.py ../frontend/src/model/document.schema.json
cd ../frontend && npm run gen:types

# Nueva migración después de cambiar app/models.py
cd backend && DATABASE_URL=postgresql+psycopg://studio:studio@127.0.0.1:55432/studio .venv/Scripts/alembic revision --autogenerate -m "descripcion"

# Regenerar íconos después de editar scripts/build_icons.py
python scripts/build_icons.py
```

## Variables de entorno

Ver `.env.example`. En producción: `ENV=production`, `AUTH_MODE=entra`, `SECRET_KEY`, contraseñas propias de PostgreSQL y S3, `ENTRA_TENANT_ID` y `ENTRA_API_AUDIENCE`.

Modo local: `local/servidor.py` define `RUN_MODE=local`, `AUTH_MODE=local`, `DATA_DIR`, `FRONTEND_DIR`, `DATABASE_URL` (SQLite) y la persona de Windows (`LOCAL_USER_*`). `AUTH_MODE=local` solo se acepta con `RUN_MODE=local`, y en ese modo la API solo responde a `127.0.0.1` y `localhost`.
