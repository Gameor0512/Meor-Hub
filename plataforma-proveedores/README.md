# Documentos de proveedores

Descarga los adjuntos de los correos de proveedores desde Outlook clásico y los ordena por proyecto, proveedor,
año y mes. Auditoría y plan de migración a Microsoft Graph: [docs/arquitectura/04-descarga-outlook.md](../docs/arquitectura/04-descarga-outlook.md).

## Qué hay en esta carpeta

| Ruta | Contenido |
|---|---|
| `Programa/` | El programa: motor (`buscar_documentos_proveedor.py`), ventana (`interfaz.py`), base de proveedores (`base_datos_excel.py`), lanzador `.pyw` e instalador corto |
| `config-ejemplo/` | Plantillas de configuración **sin datos**: proveedores, nombres, proyectos, búsquedas especiales y revisión |
| `instalador/` | `plantilla_instalador.py` y `construir_instalador.py`, que arma el instalador de un solo archivo |

## Qué no se sube al repositorio

La configuración real (`Programa/*.txt`, con correos de proveedores), `Base_de_datos_proveedores.xlsx` (RFC,
teléfonos y correos), los documentos descargados, `registro.csv`, los índices `_*.json`, los respaldos de
`_sistema/` y el instalador armado (`dist/`). Lo controla `.gitignore`.

## Cambios frente a la versión que se distribuía

- `BUZON` ya no trae fijo el buzón de un empleado: por defecto usa el buzón principal de quien lo abre, y la
  ventana permite elegir otro y lo guarda en `buzon.txt`.
- Los ejemplos del código ya no usan correos reales de proveedores.
- Nada más cambió: misma lógica, misma ventana.

## Armar el instalador

```powershell
python plataforma-proveedores\instalador\construir_instalador.py
```

Genera `dist\Instalar Documentos Meor.py`. Al instalar en una computadora que ya tiene el programa, **la
configuración del empleado se conserva**: solo se copian las plantillas que no existan.

## Requisitos

Windows, Python 3.13 o posterior, `pywin32`, `openpyxl` y Outlook clásico con el buzón configurado.
