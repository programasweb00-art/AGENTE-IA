import os
import json
from flask import Flask, request, jsonify, session
from dotenv import load_dotenv
from azure.identity import ClientSecretCredential, InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient
from db_tools import consultar_estado_tramite, consultar_saldo_laboratorio

load_dotenv()

app = Flask(__name__, static_folder="static")
app.secret_key = "oeraae-fim-uni-secret-key"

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


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.post("/api/reset")
def reset_conversation():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    conversation_state = session.get("conversation_state", {})
    conversation_state.pop(agent_key, None)
    session["conversation_state"] = conversation_state
    return jsonify({"ok": True, "message": "Memoria conversacional reiniciada."})


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")
    message = data.get("message")

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Mensaje no válido"}), 400

    try:
        client = project.get_openai_client(agent_name=AGENTS[agent_key])
        conversation_state = session.get("conversation_state", {})
        previous_response_id = conversation_state.get(agent_key)

        # No envíes "tools" aquí: el agente de Foundry ya gestiona su configuración
        create_args = {"input": message.strip()}
        if previous_response_id:
            create_args["previous_response_id"] = previous_response_id

        response = client.responses.create(**create_args)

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
            conversation_state[agent_key] = response.id
            session["conversation_state"] = conversation_state

        return jsonify({"reply": reply})
    except Exception as exc:
        app.logger.exception("Error al consultar Foundry")
        return jsonify({
            "error": f"No se pudo consultar el agente: {exc}"
        }), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)