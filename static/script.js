const agentSelect = document.getElementById("agent");
const agentDescription = document.getElementById("agentDescription");
const messages = document.getElementById("messages");
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const newConversationButton = document.getElementById("newConversationButton");
const clearHistoryButton = document.getElementById("clearHistoryButton");
const historyList = document.getElementById("historyList");
const historySidebar = document.getElementById("historySidebar");
const toggleHistoryButton = document.getElementById("toggleHistoryButton");
const historyAgentTitle = document.getElementById("historyAgentTitle");
const quickPrompts = document.getElementById("quickPrompts");

const agentInfo = {
    agente1: {
        shortLabel: "Registro Académico",
        description: "Asistente del Área de Registro Académico. Puedes consultar sobre trámites, matrícula y constancias.",
        greeting: "Hola, soy tu asistente del Área de Registro Académico. Estoy disponible para ayudarte con trámites, matrícula y constancias.",
        prompts: [
            "Requisitos para constancia de matrícula",
            "Estado de trámite con código UNI",
            "Fechas de rectificación de matrícula"
        ]
    },
    agente2: {
        shortLabel: "Actividades Económicas",
        description: "Asistente del Área de Actividades Económicas. Puedes consultar sobre caja chica, rendiciones y requerimientos.",
        greeting: "Hola, soy tu asistente del Área de Actividades Económicas. Estoy disponible para ayudarte con caja chica, rendiciones y requerimientos.",
        prompts: [
            "Cómo rendir caja chica en la FIM",
            "Saldo de laboratorio LAB-E01",
            "Pasos para requerimiento de bienes"
        ]
    }
};

function getOrCreateClientId() {
    const storageKey = "oeraae_client_id";
    let id = localStorage.getItem(storageKey);
    if (!id) {
        id = (crypto && crypto.randomUUID)
            ? crypto.randomUUID()
            : `cli_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
        localStorage.setItem(storageKey, id);
    }
    return id;
}

const CLIENT_ID = getOrCreateClientId();
let activeConversationId = null;

function renderMessage(text, type) {
    const row = document.createElement("div");
    row.className = `message-row ${type}`;

    const bubble = document.createElement("div");
    bubble.className = `message ${type}`;
    bubble.textContent = text;
    row.appendChild(bubble);

    if (type === "bot") {
        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "copy-btn";
        copyBtn.textContent = "Copiar";
        copyBtn.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(text);
                copyBtn.textContent = "Copiado";
                setTimeout(() => {
                    copyBtn.textContent = "Copiar";
                }, 1400);
            } catch {
                copyBtn.textContent = "Error";
            }
        });
        row.appendChild(copyBtn);
    }

    messages.appendChild(row);
    messages.scrollTop = messages.scrollHeight;
    return row;
}

function renderQuickPrompts(agentKey) {
    const info = agentInfo[agentKey] || agentInfo.agente1;
    quickPrompts.replaceChildren();
    info.prompts.forEach((promptText) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "quick-prompt";
        chip.textContent = promptText;
        chip.addEventListener("click", () => {
            if (sendButton.disabled) return;
            messageInput.value = promptText;
            chatForm.requestSubmit();
        });
        quickPrompts.appendChild(chip);
    });
}

function renderConversationMessages(mensajes, agentKey, customGreeting = null) {
    const info = agentInfo[agentKey] || agentInfo.agente1;
    messages.replaceChildren();
    agentDescription.textContent = info.description;
    historyAgentTitle.textContent = info.shortLabel;
    renderMessage(customGreeting || info.greeting, "bot");

    if (Array.isArray(mensajes)) {
        mensajes.forEach((item) => {
            renderMessage(item.contenido, item.rol === "user" ? "user" : "bot");
        });
    }
}

function renderHistoryList(conversaciones, currentId) {
    historyList.replaceChildren();
    if (!Array.isArray(conversaciones) || conversaciones.length === 0) {
        const empty = document.createElement("li");
        empty.className = "history-empty";
        empty.textContent = "Sin conversaciones guardadas.";
        historyList.appendChild(empty);
        return;
    }

    conversaciones.forEach((conv) => {
        const li = document.createElement("li");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `history-item${conv.id === currentId ? " active" : ""}`;

        const title = document.createElement("span");
        title.className = "history-item-title";
        title.textContent = conv.titulo || `Conversación #${conv.id}`;

        const date = document.createElement("span");
        date.className = "history-item-date";
        date.textContent = conv.actualizada_en || "";

        btn.append(title, date);
        btn.addEventListener("click", () => openConversation(conv.id));
        li.appendChild(btn);
        historyList.appendChild(li);
    });
}

async function loadHistoryForAgent(agentKey) {
    renderQuickPrompts(agentKey);
    try {
        const params = new URLSearchParams({
            agent: agentKey,
            client_id: CLIENT_ID
        });
        const response = await fetch(`/api/historial?${params.toString()}`);
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "No se pudo cargar el historial.");
        }
        activeConversationId = data.conversacion_activa ? data.conversacion_activa.id : null;
        renderHistoryList(data.conversaciones, activeConversationId);
        renderConversationMessages(data.mensajes, agentKey);
    } catch (error) {
        renderConversationMessages([], agentKey);
        renderMessage(error.message || "No se pudo cargar el historial.", "error");
    }
}

async function openConversation(convId) {
    try {
        const params = new URLSearchParams({ client_id: CLIENT_ID });
        const response = await fetch(`/api/conversaciones/${convId}?${params.toString()}`);
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "No se pudo abrir la conversación.");
        }
        const agentKey = data.conversacion.agent_key;
        if (agentSelect.value !== agentKey) {
            agentSelect.value = agentKey;
            renderQuickPrompts(agentKey);
        }
        activeConversationId = data.conversacion.id;
        renderConversationMessages(data.mensajes, agentKey);
        await refreshHistoryList(agentKey);
    } catch (error) {
        renderMessage(error.message || "No se pudo abrir la conversación.", "error");
    }
}

async function refreshHistoryList(agentKey) {
    const params = new URLSearchParams({
        agent: agentKey,
        client_id: CLIENT_ID
    });
    const response = await fetch(`/api/historial?${params.toString()}`);
    if (!response.ok) return;
    const data = await response.json();
    renderHistoryList(data.conversaciones, activeConversationId);
}

agentSelect.addEventListener("change", () => {
    loadHistoryForAgent(agentSelect.value);
});

toggleHistoryButton.addEventListener("click", () => {
    const collapsed = historySidebar.classList.toggle("collapsed");
    toggleHistoryButton.setAttribute("aria-expanded", String(!collapsed));
});

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();
    if (!message) {
        return;
    }

    renderMessage(message, "user");
    messageInput.value = "";
    sendButton.disabled = true;

    const loadingRow = renderMessage("Consultando documentación oficial de OERAAE...", "loading");

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                agent: agentSelect.value,
                message: message,
                client_id: CLIENT_ID
            })
        });

        const data = await response.json();
        loadingRow.remove();

        if (!response.ok) {
            throw new Error(data.error || "Ocurrió un error al consultar al asistente.");
        }

        activeConversationId = data.conversacion_id || activeConversationId;
        renderMessage(data.reply, "bot");
        await refreshHistoryList(agentSelect.value);
    } catch (error) {
        loadingRow.remove();
        renderMessage(error.message || "No fue posible completar la consulta.", "error");
    } finally {
        sendButton.disabled = false;
        messageInput.focus();
    }
});

if (clearHistoryButton) {
    clearHistoryButton.addEventListener("click", async () => {
        const agentKey = agentSelect.value;
        const confirmar = window.confirm("¿Deseas eliminar todo el historial de esta área?");
        if (!confirmar) return;

        clearHistoryButton.disabled = true;
        try {
            const params = new URLSearchParams({
                agent: agentKey,
                client_id: CLIENT_ID
            });
            const response = await fetch(`/api/historial?${params.toString()}`, {
                method: "DELETE",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ agent: agentKey, client_id: CLIENT_ID })
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "No se pudo limpiar el historial.");
            }

            activeConversationId = data.conversacion_id;
            renderConversationMessages([], agentKey);
            await refreshHistoryList(agentKey);
        } catch (error) {
            renderMessage(error.message || "No se pudo limpiar el historial.", "error");
        } finally {
            clearHistoryButton.disabled = false;
        }
    });
}

newConversationButton.addEventListener("click", async () => {
    const agentKey = agentSelect.value;
    newConversationButton.disabled = true;

    try {
        const response = await fetch("/api/reset", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ agent: agentKey, client_id: CLIENT_ID })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "No fue posible reiniciar la conversación.");
        }

        activeConversationId = data.conversacion_id;
        renderConversationMessages([], agentKey);
        await refreshHistoryList(agentKey);
    } catch (error) {
        renderMessage(error.message || "No fue posible reiniciar la conversación.", "error");
    } finally {
        newConversationButton.disabled = false;
        messageInput.focus();
    }
});

loadHistoryForAgent(agentSelect.value);