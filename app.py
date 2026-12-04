import os
import json
from flask import Flask, request, jsonify, session
from dotenv import load_dotenv
from azure.identity import ClientSecretCredential, InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient
from db_tools import (
    init_historial_db,
    crear_conversacion,
    guardar_mensaje,
    actualizar_response_id,
    listar_conversaciones,
    obtener_mensajes,
    limpiar_historial,
    consultar_estado_tramite,
    consultar_saldo_laboratorio,
)

load_dotenv()

app = Flask(__name__, static_folder="static")
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "oeraae-fim-uni-secret-key")

init_historial_db()

tenant_id = os.environ.get("AZURE_TENANT_ID", "").strip()
client_id = os.environ.get("AZURE_CLIENT_ID", "").strip()
client_secret = os.environ.get("AZURE_CLIENT_SECRET", "").strip()

if tenant_id and client_id and client_secret:
    credential = ClientSecretCredential(
        tenant_id=tenant_id,
        client_id=client_id,
        client_secret=client_secret,
    )
else:
    credential = InteractiveBrowserCredential()

project = AIProjectClient(
    endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"].strip(),
    credential=credential,
)

AGENTS = {
    "agente1": os.environ["AGENT_1_NAME"].strip(),
    "agente2": os.environ["AGENT_2_NAME"].strip(),
}

TOOLS = [
    {
        "type": "function",
        "name": "consultar_estado_tramite",
        "description": "Consulta el estado real de los trámites vigentes de un estudiante mediante su código UNI.",
        "parameters": {
            "type": "object",
            "properties": {
                "codigo_uni": {
                    "type": "string",
                    "description": "Código UNI del estudiante, por ejemplo 20221045A."
                }
            },
            "required": ["codigo_uni"],
            "additionalProperties": False
        }
    },
    {
        "type": "function",
        "name": "consultar_saldo_laboratorio",
        "description": "Consulta el saldo disponible de caja chica y el estado de rendición de un laboratorio de la FIM.",
        "parameters": {
            "type": "object",
            "properties": {
                "codigo_lab": {
                    "type": "string",
                    "description": "Código del laboratorio, por ejemplo LAB-E01."
                }
            },
            "required": ["codigo_lab"],
            "additionalProperties": False
        }
    }
]


def execute_tool(call):
    if isinstance(call, dict):
        name = call.get("name")
        arguments_raw = call.get("arguments", "{}")
    else:
        name = getattr(call, "name", None)
        arguments_raw = getattr(call, "arguments", "{}")
    try:
        arguments = json.loads(arguments_raw) if isinstance(arguments_raw, str) else arguments_raw
    except json.JSONDecodeError:
        arguments = {}

    if name == "consultar_estado_tramite":
        return consultar_estado_tramite(arguments.get("codigo_uni", ""))
    if name == "consultar_saldo_laboratorio":
        return consultar_saldo_laboratorio(arguments.get("codigo_lab", ""))
    return {"encontrado": False, "mensaje": "Herramienta no reconocida."}


def _get_client_key(payload: dict | None = None) -> str:
    raw = ""
    if payload:
        raw = str(payload.get("client_id") or "")
    if not raw:
        raw = str(request.args.get("client_id") or request.headers.get("X-Client-Id") or "")
    limpio = "".join(ch for ch in raw.strip() if ch.isalnum() or ch in ("-", "_"))
    return limpio[:80] or "default"


def _obtener_o_crear_conversacion_activa(agent_key: str, client_key: str) -> dict:
    active_map = session.get("active_conversations", {})
    conv_id = active_map.get(f"{client_key}:{agent_key}")

    if conv_id:
        data = obtener_mensajes(int(conv_id), client_key=client_key)
        if data and data["conversacion"]["agent_key"] == agent_key:
            return data

    conversaciones = listar_conversaciones(agent_key, client_key=client_key, limite=1)
    if conversaciones:
        conv_id = conversaciones[0]["id"]
    else:
        conv_id = crear_conversacion(agent_key, client_key=client_key)

    active_map[f"{client_key}:{agent_key}"] = conv_id
    session["active_conversations"] = active_map
    return obtener_mensajes(conv_id, client_key=client_key)


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.get("/api/historial")
def historial():
    agent_key = request.args.get("agent", "agente1")
    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    client_key = _get_client_key()
    conversaciones = listar_conversaciones(agent_key, client_key=client_key)
    activa = _obtener_o_crear_conversacion_activa(agent_key, client_key=client_key)
    return jsonify({
        "conversaciones": conversaciones,
        "conversacion_activa": activa["conversacion"],
        "mensajes": activa["mensajes"],
    })


@app.delete("/api/historial")
def borrar_historial():
    data = request.get_json(silent=True) or {}
    agent_key = request.args.get("agent") or data.get("agent")
    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    client_key = _get_client_key(data)
    limpiar_historial(agent_key, client_key=client_key)
    nueva_id = crear_conversacion(agent_key, client_key=client_key)

    active_map = session.get("active_conversations", {})
    active_map[f"{client_key}:{agent_key}"] = nueva_id
    session["active_conversations"] = active_map

    return jsonify({
        "ok": True,
        "conversacion_id": nueva_id,
        "message": "Historial eliminado."
    })


@app.get("/api/conversaciones/<int:conv_id>")
def ver_conversacion(conv_id: int):
    client_key = _get_client_key()
    data = obtener_mensajes(conv_id, client_key=client_key)
    if not data:
        return jsonify({"error": "Conversación no encontrada"}), 404

    agent_key = data["conversacion"]["agent_key"]
    active_map = session.get("active_conversations", {})
    active_map[f"{client_key}:{agent_key}"] = conv_id
    session["active_conversations"] = active_map

    return jsonify({
        "conversacion": data["conversacion"],
        "mensajes": data["mensajes"],
    })


@app.post("/api/reset")
def reset_conversation():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    client_key = _get_client_key(data)
    nueva_id = crear_conversacion(agent_key, client_key=client_key)
    active_map = session.get("active_conversations", {})
    active_map[f"{client_key}:{agent_key}"] = nueva_id
    session["active_conversations"] = active_map

    return jsonify({
        "ok": True,
        "conversacion_id": nueva_id,
        "message": "Nueva conversación iniciada."
    })


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")
    message = data.get("message")

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Mensaje no válido"}), 400

    client_key = _get_client_key(data)
    texto_usuario = message.strip()
    activa = _obtener_o_crear_conversacion_activa(agent_key, client_key=client_key)
    conv_id = activa["conversacion"]["id"]
    previous_response_id = activa["conversacion"].get("last_response_id")

    guardar_mensaje(conv_id, "user", texto_usuario, actualizar_titulo_si_vacio=True)

    try:
        client = project.get_openai_client(agent_name=AGENTS[agent_key])

        create_args = {"input": texto_usuario}
        if previous_response_id:
            create_args["previous_response_id"] = previous_response_id

        try:
            response = client.responses.create(**create_args)
        except Exception:
            if not previous_response_id:
                raise
            response = client.responses.create(input=texto_usuario)

        function_calls = []
        for item in getattr(response, "output", []) or []:
            item_type = getattr(item, "type", None)
            if item_type is None and isinstance(item, dict):
                item_type = item.get("type")
            if item_type == "function_call":
                function_calls.append(item)

        if function_calls:
            tool_outputs = []
            for call in function_calls:
                result = execute_tool(call)
                call_id = call.get("call_id", "") if isinstance(call, dict) else getattr(call, "call_id", "")
                tool_outputs.append({
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": json.dumps(result, ensure_ascii=False)
                })

            follow_up_args = {
                "input": tool_outputs,
            }
            if getattr(response, "id", None):
                follow_up_args["previous_response_id"] = response.id

            response = client.responses.create(**follow_up_args)

        reply = getattr(response, "output_text", None) or "Sin respuesta"

        if getattr(response, "id", None):
            actualizar_response_id(conv_id, response.id)

        guardar_mensaje(conv_id, "assistant", reply)

        return jsonify({
            "reply": reply,
            "conversacion_id": conv_id,
        })
    except Exception as exc:
        app.logger.exception("Error al consultar Foundry")
        return jsonify({
            "error": f"No se pudo consultar el agente: {exc}"
        }), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)