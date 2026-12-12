# -*- coding: utf-8 -*-
"""Pruebas de excel_agua con un libro sintético (sin datos reales) que imita al «Control Agua San Lorenzo».

Uso:  python pruebas/prueba_excel_agua.py [ruta a una COPIA del Excel real]
Con la ruta opcional, además compara las alertas contra las que calculó el propio libro en su hoja Calculo.
"""
import hashlib
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))
import excel_agua as x  # noqa: E402

FALLAS = []


def comprobar(condicion, texto):
    print(("  ok   " if condicion else "  FALLA ") + texto)
    if not condicion:
        FALLAS.append(texto)


def libro_sintetico(ruta: Path) -> None:
    import openpyxl
    from openpyxl.chart import BarChart, Reference

    wb = openpyxl.Workbook()
    wb.active.title = "Inicio"
    cap = wb.create_sheet("Captura")
    par = wb.create_sheet("Parametros")
    par["B6"], par["C6"] = "Año", 2030
    par["B8"], par["C8"] = "Umbral de desviación", 0.3
    par["B10"], par["C10"] = "Mínimo m³ para alerta", 15
    par.append([])
    for i, (c, n, ref) in enumerate([("N1", "Nave 1", 50), ("N2", "Nave 2", 40), ("N3A", "Nave 3A", 10),
                                     ("N3B", "Nave 3B", 100), ("N4", "Nave 4", 180), ("N4WC", "Nave 4 WC", 9),
                                     ("N4LL", "Nave 4 Llave", 1), ("MACRO", "Macro", 30)]):
        fila = 19 + i
        par[f"B{fila}"], par[f"C{fila}"], par[f"E{fila}"], par[f"F{fila}"], par[f"L{fila}"] = c, n, "Inquilino", "Facturable", ref
    enc = ["Bimestre"] + x.CLAVES_SAN_LORENZO
    for k, v in enumerate(enc):
        cap.cell(5, 2 + k, v)
        cap.cell(16, 2 + k, v)
    cap["B6"] = "Cierre 2029"
    for k, v in enumerate([1000, 5000, 100, 2000, 3000, 2000, 50, 9000]):
        cap.cell(6, 3 + k, v)
    for i, b in enumerate(x.BIMESTRES):
        cap.cell(7 + i, 2, b)
        cap.cell(17 + i, 2, b)
        cap.cell(7 + i, 11, 100000)                       # costo de pipas
        cap.cell(7 + i, 13, f"=COUNT(C{7 + i}:J{7 + i})")  # fórmula que no debe tocarse
    for k, v in enumerate([1050, 5040, 110, 2100, 3180, 2009, 51, 9030]):
        cap.cell(7, 3 + k, v)                              # Ene-Feb capturado
    graf = BarChart()
    graf.add_data(Reference(cap, min_col=3, min_row=6, max_col=10, max_row=7))
    wb["Inicio"].add_chart(graf, "B2")
    wb.save(ruta)


def principal():
    tmp = Path(tempfile.mkdtemp(prefix="agua_"))
    ruta = tmp / "Control.xlsx"
    libro_sintetico(ruta)
    print("Lectura")
    d = x.leer(ruta)
    comprobar(d["anio"] == 2030 and d["umbral"] == 0.3 and d["minimo_m3"] == 15, "parámetros")
    comprobar([m["clave"] for m in d["medidores"]] == x.CLAVES_SAN_LORENZO, "8 medidores en orden")
    comprobar(d["bimestres"]["Ene-Feb"]["lecturas"]["N1"] == 1050, "lectura capturada")

    print("Validación")
    normal = {"N1": 1100, "N2": 5080, "N3A": 120, "N3B": 2200, "N4": 3360, "N4WC": 2018, "N4LL": 52, "MACRO": 9060}
    r = x.revisar(d, "Mar-Abr", normal)
    comprobar(not r["errores"] and not r["avisos"], "consumos normales sin avisos")
    comprobar(r["filas"][0]["inicial"] == 1050 and r["filas"][0]["consumo"] == 50, "inicial = última lectura conocida")
    comprobar(r["filas"][0]["base"] == 50, "base = promedio histórico del medidor")
    r = x.revisar(d, "Mar-Abr", dict(normal, N1=1040))
    comprobar(any("Menor a la lectura anterior" in e for e in r["errores"]), "lectura menor a la anterior bloquea")
    r = x.revisar(d, "Mar-Abr", dict(normal, N4=3500))
    comprobar(any("Consumo alto" in a for a in r["avisos"]), "consumo alto pide confirmación")
    r = x.revisar(d, "Mar-Abr", dict(normal, N4LL=60))
    comprobar(not any("Nave 4 Llave" in a for a in r["avisos"]), "medidor chico: no avisa si no pasa los m³ mínimos")
    r = x.revisar(d, "Mar-Abr", d["bimestres"]["Ene-Feb"]["lecturas"])
    comprobar(any("repetida" in e for e in r["errores"]), "captura repetida bloquea")
    r = x.revisar(d, "Mar-Abr", dict(normal, N3A=None))
    comprobar(any("Faltan 1" in a for a in r["avisos"]), "bimestre incompleto avisa")
    r = x.revisar(d, "Ene-Feb", dict(d["bimestres"]["Ene-Feb"]["lecturas"], N1=1060))
    comprobar(any("reemplazan" in a for a in r["avisos"]), "reemplazar una lectura existente avisa")

    print("Escritura")
    antes = {n: hashlib.md5(zipfile.ZipFile(ruta).read(n)).hexdigest() for n in zipfile.ZipFile(ruta).namelist()}
    res = x.escribir(ruta, "Mar-Abr", dict(normal, N3A=None), tmp / "respaldos")
    despues = {n: hashlib.md5(zipfile.ZipFile(ruta).read(n)).hexdigest() for n in zipfile.ZipFile(ruta).namelist()}
    cambiadas = sorted(n for n in antes if antes[n] != despues[n])
    comprobar(list(antes) == list(despues), "mismas partes del archivo")
    hoja_captura = x._ruta_hoja(zipfile.ZipFile(ruta), "Captura")
    comprobar(hoja_captura in cambiadas and set(cambiadas) <= {hoja_captura, "xl/workbook.xml"},
              f"solo cambian la hoja Captura y workbook.xml ({cambiadas})")
    comprobar(any("chart" in n for n in despues) and all(antes[n] == despues[n] for n in antes if "chart" in n), "gráfica intacta")
    comprobar(Path(res["respaldo"]).is_file(), "respaldo creado")
    d2 = x.leer(ruta)
    comprobar(d2["bimestres"]["Mar-Abr"]["lecturas"]["N1"] == 1100, "valor escrito")
    comprobar(d2["bimestres"]["Mar-Abr"]["lecturas"]["N3A"] is None, "lectura vacía no se escribe")
    import openpyxl
    ws = openpyxl.load_workbook(ruta)["Captura"]
    comprobar(ws["M8"].value == "=COUNT(C8:J8)", "fórmula de la fila conservada")
    comprobar('fullCalcOnLoad="1"' in zipfile.ZipFile(ruta).read("xl/workbook.xml").decode(), "Excel recalcula al abrir")
    try:
        x.escribir(ruta, "Mar-Abr", {}, tmp / "respaldos")
        comprobar(False, "sin lecturas no escribe")
    except x.ErrorExcel:
        comprobar(True, "sin lecturas no escribe")

    if len(sys.argv) > 1:
        print("Contra el Excel real (copia)")
        import openpyxl
        copia = tmp / "real.xlsx"
        shutil.copy2(sys.argv[1], copia)
        dr = x.leer(copia)
        calc = openpyxl.load_workbook(copia, data_only=True)["Calculo"]
        for numero, bim in enumerate(x.BIMESTRES, start=1):
            lect = dr["bimestres"][bim]["lecturas"]
            if not any(v is not None for v in lect.values()):
                continue
            nuestras = {f["clave"]: f for f in x.revisar(dr, bim, lect)["filas"]}
            for fila in calc.iter_rows(min_row=6, max_row=53, values_only=True):
                if fila[0] != numero:
                    continue
                f, alerta = nuestras[fila[2]], str(fila[20] or "")
                esperado = ("sin" if "Sin lectura" in alerta else "error" if alerta.startswith("✖")
                            else "aviso" if "Consumo" in alerta else "ok")
                comprobar(f["estado"] == esperado and abs(f["base"] - round(fila[18] or 0, 1)) < 0.05,
                          f"{bim} {fila[2]}: {f['estado']} / libro: {alerta}")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{'Todo bien' if not FALLAS else str(len(FALLAS)) + ' falla(s)'}")
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(principal())
