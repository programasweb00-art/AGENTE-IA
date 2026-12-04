import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "oeraae_fim.db"

if DB_PATH.exists():
    DB_PATH.unlink()

connection = sqlite3.connect(DB_PATH)
cursor = connection.cursor()

cursor.executescript("""
CREATE TABLE tramites_estudiantes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_uni TEXT NOT NULL,
    nombre_estudiante TEXT NOT NULL,
    especialidad TEXT NOT NULL,
    tipo_tramite TEXT NOT NULL,
    estado TEXT NOT NULL,
    fecha_actualizacion TEXT NOT NULL,
    observaciones TEXT
);

CREATE TABLE presupuesto_laboratorios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_lab TEXT UNIQUE NOT NULL,
    nombre_laboratorio TEXT NOT NULL,
    jefe_responsable TEXT NOT NULL,
    saldo_caja_chica REAL NOT NULL,
    estado_rendicion TEXT NOT NULL
);
""")

nombres = [
    "Carlos Mendoza Quispe", "Ana Torres Ramirez", "Luis Valdez Paredes",
    "María Castillo Soto", "Jorge Huaman León", "Lucía Prado Vega",
    "Pedro Rojas Cárdenas", "Camila Flores Gutiérrez", "Diego Herrera Aliaga",
    "Sofía León Vargas", "Andrés Salazar Núñez", "Gabriela Ramos Peña",
    "José Navarro Ríos", "Daniela Pacheco Ruiz", "Ricardo Morales Díaz",
    "Valeria Espinoza Cruz", "Sebastián Guzmán Ortiz", "Paola Chávez Silva",
    "Fernando Ibarra Luna", "Nicole Medina Arce", "Bruno Cabrera Lozano",
    "Ximena Torres Cueva", "Hugo Vásquez Moya", "Claudia Aguilar Reyes",
    "Marco Lázaro Sánchez"
]
tramites = ["Solicitud de constancia", "Matrícula regular", "Rectificación de matrícula", "Reserva de matrícula", "Certificado de notas"]
estados = ["Vigente", "En revisión", "Observado", "Aprobado", "Pendiente de pago"]
especialidades = ["M3", "M4", "M5", "M6"]
observaciones = [
    "Pendiente de firma en Mesa de Partes.", "El expediente se encuentra completo.",
    "Debe adjuntar la constancia emitida por la Facultad.", "Trámite registrado y bajo revisión.",
    "Se requiere validar el pago correspondiente.", "Sin observaciones adicionales.",
]

for i, nombre in enumerate(nombres, start=1):
    codigo = "20221045A" if i == 1 else f"202210{i:02d}A"
    cursor.execute(
        """
        INSERT INTO tramites_estudiantes
        (codigo_uni, nombre_estudiante, especialidad, tipo_tramite, estado, fecha_actualizacion, observaciones)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            codigo,
            nombre,
            especialidades[(i - 1) % 4],
            tramites[(i - 1) % len(tramites)],
            estados[(i - 1) % len(estados)],
            f"2026-11-{((i - 1) % 27) + 1:02d}",
            observaciones[(i - 1) % len(observaciones)],
        ),
    )

laboratorios = [
    ("LAB-E01", "Laboratorio de Energía", "Ing. Roberto Calderón", 18500.75, "Rendición presentada"),
    ("LAB-M01", "Laboratorio de Manufactura", "Ing. Patricia Salas", 12340.50, "Pendiente de rendición"),
    ("LAB-C01", "Laboratorio de Control y Automatización", "Ing. José Pérez", 21420.00, "Rendición aprobada"),
    ("LAB-T01", "Laboratorio de Termodinámica", "Ing. Elena Rivas", 9750.25, "En revisión"),
    ("LAB-R01", "Laboratorio de Resistencia de Materiales", "Ing. Mario Fernández", 15680.80, "Rendición presentada"),
    ("LAB-S01", "Laboratorio de Sistemas Mecánicos", "Ing. Laura Campos", 8400.00, "Pendiente de rendición"),
    ("LAB-F01", "Laboratorio de Fluidodinámica", "Ing. César Vega", 11220.40, "Rendición aprobada"),
    ("LAB-V01", "Laboratorio de Vibraciones", "Ing. Sandra Molina", 13275.60, "En revisión"),
    ("LAB-A01", "Laboratorio de Automatización Industrial", "Ing. Tomás Alcántara", 19750.00, "Rendición presentada"),
    ("LAB-H01", "Laboratorio de Herramientas y Máquinas", "Ing. Diana Cornejo", 7650.35, "Pendiente de rendición"),
]

cursor.executemany(
    """
    INSERT INTO presupuesto_laboratorios
    (codigo_lab, nombre_laboratorio, jefe_responsable, saldo_caja_chica, estado_rendicion)
    VALUES (?, ?, ?, ?, ?)
    """,
    laboratorios,
)

connection.commit()
connection.close()
print(f"Base creada: {DB_PATH}")
print("25 trámites de estudiantes y 10 laboratorios registrados.")
