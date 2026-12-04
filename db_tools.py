import sqlite3
import json
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "oeraae_fim.db"


def _normalizar(value: str) -> str:
    return value.strip().upper()


def consultar_estado_tramite(codigo_uni: str):
    codigo = _normalizar(str(codigo_uni or ""))
    if not codigo:
        return {"encontrado": False, "mensaje": "No se proporcionó un código UNI."}

    try:
        with sqlite3.connect(DB_PATH) as connection:
            connection.row_factory = sqlite3.Row
            filas = connection.execute(
                """
                SELECT codigo_uni, nombre_estudiante, especialidad, tipo_tramite,
                       estado, fecha_actualizacion, observaciones
                FROM tramites_estudiantes
                WHERE codigo_uni = ?
                ORDER BY fecha_actualizacion DESC
                """,
                (codigo,),
            ).fetchall()

        if not filas:
            return {
                "encontrado": False,
                "mensaje": f"No se encontró ningún registro para el código UNI {codigo}."
            }

        tramites = [dict(fila) for fila in filas]
        return {
            "encontrado": True,
            "codigo_uni": codigo,
            "tramites": tramites,
        }
    except (sqlite3.Error, OSError) as exc:
        return {
            "encontrado": False,
            "mensaje": f"No fue posible consultar la base de datos: {exc}"
        }


def consultar_saldo_laboratorio(codigo_lab: str):
    codigo = _normalizar(str(codigo_lab or ""))
    if not codigo:
        return {"encontrado": False, "mensaje": "No se proporcionó un código de laboratorio."}

    try:
        with sqlite3.connect(DB_PATH) as connection:
            connection.row_factory = sqlite3.Row
            fila = connection.execute(
                """
                SELECT codigo_lab, nombre_laboratorio, jefe_responsable,
                       saldo_caja_chica, estado_rendicion
                FROM presupuesto_laboratorios
                WHERE codigo_lab = ?
                """,
                (codigo,),
            ).fetchone()

        if not fila:
            return {
                "encontrado": False,
                "mensaje": f"No se encontró ningún laboratorio con el código {codigo}."
            }

        resultado = dict(fila)
        resultado["encontrado"] = True
        return resultado
    except (sqlite3.Error, OSError) as exc:
        return {
            "encontrado": False,
            "mensaje": f"No fue posible consultar la base de datos: {exc}"
        }
