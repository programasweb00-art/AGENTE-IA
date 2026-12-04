import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.environ.get("SQLITE_DB_PATH", Path(__file__).resolve().parent / "oeraae_fim.db"))


def _conectar():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_historial_db():
    with _conectar() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_key TEXT NOT NULL DEFAULT 'default',
                agent_key TEXT NOT NULL,
                titulo TEXT NOT NULL,
                last_response_id TEXT,
                creada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                actualizada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        # Migración suave si la tabla ya existía sin client_key
        columnas = [row["name"] for row in connection.execute("PRAGMA table_info(conversaciones)").fetchall()]
        if "client_key" not in columnas:
            connection.execute(
                "ALTER TABLE conversaciones ADD COLUMN client_key TEXT NOT NULL DEFAULT 'default'"
            )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS mensajes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversacion_id INTEGER NOT NULL,
                rol TEXT NOT NULL CHECK(rol IN ('user', 'assistant')),
                contenido TEXT NOT NULL,
                creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversacion_id) REFERENCES conversaciones(id) ON DELETE CASCADE
            )
            """
        )


def crear_conversacion(agent_key: str, client_key: str = "default", titulo: str = "Nueva conversación") -> int:
    init_historial_db()
    client_limpio = (client_key or "default").strip()[:80] or "default"
    titulo_limpio = (titulo or "Nueva conversación").strip()[:80] or "Nueva conversación"
    with _conectar() as connection:
        cursor = connection.execute(
            """
            INSERT INTO conversaciones (client_key, agent_key, titulo)
            VALUES (?, ?, ?)
            """,
            (client_limpio, agent_key, titulo_limpio),
        )
        return int(cursor.lastrowid)


def guardar_mensaje(conversacion_id: int, rol: str, contenido: str, actualizar_titulo_si_vacio: bool = False):
    init_historial_db()
    with _conectar() as connection:
        connection.execute(
            """
            INSERT INTO mensajes (conversacion_id, rol, contenido)
            VALUES (?, ?, ?)
            """,
            (conversacion_id, rol, contenido),
        )
        if actualizar_titulo_si_vacio and rol == "user":
            titulo_sugerido = contenido.strip().replace("\n", " ")[:60]
            if titulo_sugerido:
                connection.execute(
                    """
                    UPDATE conversaciones
                    SET titulo = CASE
                            WHEN titulo = 'Nueva conversación' THEN ?
                            ELSE titulo
                        END,
                        actualizada_en = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (titulo_sugerido, conversacion_id),
                )
                return

        connection.execute(
            """
            UPDATE conversaciones
            SET actualizada_en = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (conversacion_id,),
        )


def actualizar_response_id(conversacion_id: int, response_id: str):
    if not response_id:
        return
    init_historial_db()
    with _conectar() as connection:
        connection.execute(
            """
            UPDATE conversaciones
            SET last_response_id = ?, actualizada_en = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (response_id, conversacion_id),
        )


def listar_conversaciones(agent_key: str, client_key: str = "default", limite: int = 25):
    init_historial_db()
    client_limpio = (client_key or "default").strip()[:80] or "default"
    with _conectar() as connection:
        filas = connection.execute(
            """
            SELECT id, client_key, agent_key, titulo, last_response_id, creada_en, actualizada_en
            FROM conversaciones
            WHERE agent_key = ? AND client_key = ?
            ORDER BY actualizada_en DESC, id DESC
            LIMIT ?
            """,
            (agent_key, client_limpio, limite),
        ).fetchall()
        return [dict(fila) for fila in filas]


def obtener_mensajes(conversacion_id: int, client_key: str = "default"):
    init_historial_db()
    client_limpio = (client_key or "default").strip()[:80] or "default"
    with _conectar() as connection:
        conv = connection.execute(
            """
            SELECT id, client_key, agent_key, titulo, last_response_id, creada_en, actualizada_en
            FROM conversaciones
            WHERE id = ? AND client_key = ?
            """,
            (conversacion_id, client_limpio),
        ).fetchone()
        if not conv:
            return None

        msgs = connection.execute(
            """
            SELECT id, rol, contenido, creado_en
            FROM mensajes
            WHERE conversacion_id = ?
            ORDER BY id ASC
            """,
            (conversacion_id,),
        ).fetchall()
        return {
            "conversacion": dict(conv),
            "mensajes": [dict(m) for m in msgs],
        }


def limpiar_historial(agent_key: str, client_key: str = "default"):
    init_historial_db()
    client_limpio = (client_key or "default").strip()[:80] or "default"
    with _conectar() as connection:
        connection.execute(
            """
            DELETE FROM conversaciones
            WHERE agent_key = ? AND client_key = ?
            """,
            (agent_key, client_limpio),
        )


def _normalizar(value: str) -> str:
    return value.strip().upper()


def consultar_estado_tramite(codigo_uni: str):
    codigo = _normalizar(str(codigo_uni or ""))
    if not codigo:
        return {"encontrado": False, "mensaje": "No se proporcionó un código UNI."}

    try:
        with _conectar() as connection:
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
        with _conectar() as connection:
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