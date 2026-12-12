# -*- coding: utf-8 -*-
"""Pruebas de varios proyectos: plantilla de Excel nuevo, lista de proyectos, etiquetas genéricas y consumo de IA.

Todo corre en una carpeta temporal: no toca config.json, la bitácora real ni ningún Excel real, y no llama a la API.
Uso:  python pruebas/prueba_proyectos.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

import app  # noqa: E402
import etiqueta  # noqa: E402
import excel_agua  # noqa: E402
import lector_ia  # noqa: E402
import plantilla_agua  # noqa: E402

fallas = 0


def ok(cond, texto):
    global fallas
    print(f"  {'OK  ' if cond else 'FALLA'} {texto}")
    if not cond:
        fallas += 1


def falla_con(fn, texto, *args, **kw):
    try:
        fn(*args, **kw)
    except (plantilla_agua.ErrorPlantilla, excel_agua.ErrorExcel) as error:
        ok(True, f"{texto} ({error})")
        return
    ok(False, f"{texto}: no marcó error")


MEDIDORES = [{"clave": "A1", "nombre": "Nave A1", "inquilino": "Inquilino Uno", "cierre": 1000, "referencia": 80},
             {"clave": "b2", "nombre": "Nave B2", "cierre": "2,500", "referencia": 120},
             {"clave": "AC", "nombre": "Áreas comunes", "cierre": 300, "referencia": 20},
             {"clave": "", "nombre": ""}]

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    app.CONFIG = tmp / "config.json"
    app.DATOS_LOCALES = tmp / "local"
    app.RESPALDOS = tmp / "local" / "respaldos"
    lector_ia.DATOS_LOCALES = app.DATOS_LOCALES

    print("Plantilla de proyecto nuevo")
    limpios = plantilla_agua.validar("Parque Norte", "2027", MEDIDORES)
    ok([m["clave"] for m in limpios] == ["A1", "B2", "AC"], "claves en mayúsculas y filas vacías ignoradas")
    ok(limpios[1]["cierre"] == 2500, "acepta separador de miles")
    falla_con(plantilla_agua.validar, "nombre vacío", "", 2027, MEDIDORES)
    falla_con(plantilla_agua.validar, "año no numérico", "X", "dos mil", MEDIDORES)
    falla_con(plantilla_agua.validar, "clave repetida", "X", 2027, [{"clave": "A1"}, {"clave": "a1"}])
    falla_con(plantilla_agua.validar, "clave con «costo»", "X", 2027, [{"clave": "COSTO1"}])
    falla_con(plantilla_agua.validar, "clave con símbolos", "X", 2027, [{"clave": "A/1"}])
    falla_con(plantilla_agua.validar, "lectura negativa", "X", 2027, [{"clave": "A1", "cierre": -5}])
    falla_con(plantilla_agua.validar, "más de 40 medidores", "X", 2027, [{"clave": f"M{i}"} for i in range(41)])
    falla_con(plantilla_agua.validar, "sin medidores", "X", 2027, [{"clave": ""}])

    ruta = plantilla_agua.crear(tmp / "Control Agua Parque Norte 2027.xlsx", "Parque Norte", 2027, limpios)
    datos = excel_agua.leer(ruta)
    ok(datos["proyecto"] == "Parque Norte" and datos["anio"] == 2027, "el Excel nuevo se lee con su proyecto y año")
    ok(datos["claves"] == ["A1", "B2", "AC"], "el Excel nuevo trae sus 3 medidores")
    falla_con(plantilla_agua.crear, "no sobrescribe un Excel existente", ruta, "Parque Norte", 2027, limpios)

    print("Lista de proyectos")
    app.CONFIG.write_text(json.dumps({"excel": str(ruta), "fotos": ""}), encoding="utf-8")
    c = app.config()
    ok(len(c["proyectos"]) == 1 and c["activo"] == c["proyectos"][0]["id"], "convierte la configuración anterior (un Excel) en proyecto")

    carpeta = tmp / "nuevo"
    carpeta.mkdir()
    app.elegir = lambda tipo, inicial: str(carpeta) if tipo == "carpeta" else ""
    e = app.accion_proyecto({"accion": "crear", "nombre": "Parque Sur", "anio": "2027", "umbral": 0.25, "minimo": 10,
                             "medidores": [{"clave": "S1", "nombre": "Nave S1", "cierre": 50}]})
    ok(e["proyecto"] == "Parque Sur" and len(e["proyectos"]) == 2, "crea el proyecto nuevo y lo deja activo")
    ok((carpeta / "Control Agua Parque Sur 2027.xlsx").exists(), "el Excel se crea en la carpeta elegida")
    ok([m["clave"] for m in e["medidores"]] == ["S1"] and abs(e["umbral"] - 0.25) < 1e-9, "estado con medidores y umbral del proyecto")
    sur = e["activo"]

    app.elegir = lambda tipo, inicial: ""
    e = app.accion_proyecto({"accion": "crear", "nombre": "Cancelado", "anio": 2027, "medidores": [{"clave": "X1"}]})
    ok(e.get("cancelado") and len(e["proyectos"]) == 2, "cancelar la carpeta no agrega nada")

    norte = e["proyectos"][0]["id"]
    e = app.accion_proyecto({"accion": "activar", "id": norte})
    ok(e["proyecto"] == "Parque Norte" and len(e["medidores"]) == 3, "cambiar de proyecto cambia los medidores")

    respuesta, codigo = app.guardar({"bimestre": "Ene-Feb", "lecturas": {"A1": 1090}, "proyecto": sur})
    ok(codigo == 409, "no guarda si el proyecto activo cambió en otra ventana")
    respuesta, codigo = app.guardar({"bimestre": "Ene-Feb", "lecturas": {"A1": 1090, "B2": "2,610", "AC": 318},
                                     "proyecto": norte, "confirmar": True})
    ok(codigo == 200 and respuesta.get("ok"), f"guarda en el proyecto activo ({codigo} {respuesta.get('error', '')})")
    d = excel_agua.leer(ruta)
    ok(d["bimestres"]["Ene-Feb"]["lecturas"] == {"A1": 1090, "B2": 2610, "AC": 318}, "las lecturas quedan en su Excel")
    bit = [json.loads(x) for x in (app.DATOS_LOCALES / "bitacora.jsonl").read_text(encoding="utf-8").splitlines()]
    ok(bit[-1].get("proyecto") == "Parque Norte", "la bitácora registra el proyecto")

    e = app.accion_proyecto({"accion": "renombrar", "id": norte, "nombre": "Parque Industrial Norte"})
    ok(e["proyecto"] == "Parque Industrial Norte", "renombra el proyecto")
    e = app.accion_proyecto({"accion": "quitar", "id": norte})
    ok(len(e["proyectos"]) == 1 and e["activo"] == sur and ruta.exists(), "quitar deja el Excel en su lugar y activa otro")
    falla_con(app.accion_proyecto, "acción desconocida", {"accion": "borrar"})

    print("Etiquetas en proyectos nuevos")
    med = [{"clave": "A1", "nombre": "Nave A1"}, {"clave": "A10", "nombre": "Nave A10"}, {"clave": "AC", "nombre": "Áreas comunes"}]
    ok(etiqueta.medidor_de_texto("NAVE A1 medidor", med) == "A1", "«Nave A1» → A1")
    ok(etiqueta.medidor_de_texto("nave a10", med) == "A10", "«nave a10» → A10, no A1")
    ok(etiqueta.medidor_de_texto("Areas comunes", med) == "AC", "«Areas comunes» → AC (sin acento)")
    ok(etiqueta.medidor_de_texto("medidor general", med) is None, "sin coincidencia → sin asignar")

    print("Consumo y modelos de IA")
    hoy = dt.datetime.now()
    filas = [
        {"fecha": hoy.isoformat(timespec="seconds"), "proyecto": "Parque Norte", "medidor": "A1", "lectura": 1090,
         "modelo": "claude-opus-5-5", "tokens": {"entrada": 1300, "salida": 800}, "costo_usd": 0.0212},
        {"fecha": hoy.isoformat(timespec="seconds"), "proyecto": "San Lorenzo", "medidor": "N1", "lectura": None,
         "modelo": "claude-haiku-5-5", "tokens": {"entrada": 1300, "salida": 500}, "costo_usd": 0.0004},
        {"fecha": "2020-05-01T10:00:00", "proyecto": "San Lorenzo", "medidor": "N2", "lectura": 5,
         "modelo": "claude-opus-5-5", "tokens": {"entrada": 1, "salida": 1}, "costo_usd": 9.0},
    ]
    app.DATOS_LOCALES.mkdir(parents=True, exist_ok=True)
    (app.DATOS_LOCALES / "bitacora_ia.jsonl").write_text(
        "\n".join(json.dumps(f) for f in filas) + "\nlinea dañada\n", encoding="utf-8")
    con = lector_ia.consumo_local()
    ok(con["mes"]["lecturas"] == 2 and abs(con["mes"]["usd"] - 0.0216) < 1e-9, "suma del mes (ignora líneas dañadas)")
    ok(con["anio"]["leidas"] == 1, "cuenta las fotos con lectura")
    ok(abs(con["promedio_por_foto"] - 0.0108) < 1e-9, "promedio por foto del año")
    ok({p["proyecto"] for p in con["por_proyecto"]} == {"Parque Norte", "San Lorenzo"}, "desglose por proyecto")
    ok(len(con["por_mes"]) == 2 and len(con["recientes"]) == 3, "historial por mes y lecturas recientes")
    ok(lector_ia.modelo_valido("modelo-inventado") == lector_ia.MODELO, "un modelo desconocido vuelve al predeterminado")
    ok(lector_ia.modelo_valido("claude-haiku-5-5") == "claude-haiku-5-5", "acepta un modelo del catálogo")
    c = app.config()
    c["modelo_ia"] = "claude-sonnet-5-5"
    app.guardar_config(c)
    ok(app.estado()["ia"]["modelo"] == "claude-sonnet-5-5", "el modelo elegido queda en la configuración")

print()
print("Resultado: todo bien" if not fallas else f"Resultado: {fallas} falla(s)")
sys.exit(1 if fallas else 0)
