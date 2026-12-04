const agentSelect = document.getElementById("agent");
const agentDescription = document.getElementById("agentDescription");
const messages = document.getElementById("messages");
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const newConversationButton = document.getElementById("newConversationButton");

const agentInfo = {
    agente1: {
        description: "Asistente del Área de Registro Académico. Puedes consultar sobre trámites, matrícula y constancias.",
        greeting: "Hola, soy tu asistente del Área de Registro Académico. Estoy disponible para ayudarte con trámites, matrícula y constancias."
    },
    agente2: {
        description: "Asistente del Área de Actividades Económicas. Puedes consultar sobre caja chica, rendiciones y requerimientos.",
        greeting: "Hola, soy tu asistente del Área de Actividades Económicas. Estoy disponible para ayudarte con caja chica, rendiciones y requerimientos."
    }
};

function renderMessage(text, type) {
    const bubble = document.createElement("div");
    bubble.className = `message ${type}`;
    bubble.textContent = text;
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
    return bubble;
}

function resetChat(agentKey) {
    messages.replaceChildren();
    agentDescription.textContent = agentInfo[agentKey].description;
    renderMessage(agentInfo[agentKey].greeting, "bot");
}

agentSelect.addEventListener("change", () => {
    resetChat(agentSelect.value);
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

    const loadingBubble = renderMessage("Consultando documentación oficial de OERAAE...", "loading");

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                agent: agentSelect.value,
                message: message
            })
        });

        const data = await response.json();
        loadingBubble.remove();

        if (!response.ok) {
            throw new Error(data.error || "Ocurrió un error al consultar al asistente.");
        }

        renderMessage(data.reply, "bot");
    } catch (error) {
        loadingBubble.remove();
        renderMessage(error.message || "No fue posible completar la consulta.", "error");
    } finally {
        sendButton.disabled = false;
        messageInput.focus();
    }
});

newConversationButton.addEventListener("click", async () => {
    const agentKey = agentSelect.value;
    newConversationButton.disabled = true;

    try {
        const response = await fetch("/api/reset", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ agent: agentKey })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "No fue posible reiniciar la conversación.");
        }

        messages.replaceChildren();
        agentDescription.textContent = agentInfo[agentKey].description;
        renderMessage("Se ha iniciado una nueva conversación. El contexto anterior fue reiniciado.", "bot");
    } catch (error) {
        renderMessage(error.message || "No fue posible reiniciar la conversación.", "error");
    } finally {
        newConversationButton.disabled = false;
        messageInput.focus();
    }
});
