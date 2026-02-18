document.addEventListener("DOMContentLoaded", () => {
  const chat = document.getElementById("chat");
  const form = document.getElementById("composerForm");
  const input = document.getElementById("messageInput");
  const sendBtn = document.getElementById("sendBtn");
  const clearBtn = document.getElementById("clearBtn");
  const statusEl = document.getElementById("status");

  function setStatus(text) {
    statusEl.textContent = text || "";
  }

  function scrollToBottom() {
    chat.scrollTop = chat.scrollHeight;
  }

  function createBubble(role, content) {
    const row = document.createElement("div");
    row.className = "row " + (role === "user" ? "row-right" : "row-left");

    const bubble = document.createElement("div");
    bubble.className = "bubble " + (role === "user" ? "bubble-user" : "bubble-ai");

    const body = document.createElement("div");
    body.className = "content";
    body.textContent = content;

    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = role === "user" ? "You" : "Gemini";

    bubble.appendChild(body);
    bubble.appendChild(meta);
    row.appendChild(bubble);
    return row;
  }

  async function sendMessage(text) {
    if (!text.trim()) return;

    // Optimistically show user message
    const userBubble = createBubble("user", text);
    chat.appendChild(userBubble);
    scrollToBottom();

    setStatus("Thinking…");
    sendBtn.disabled = true;
    input.disabled = true;

    try {
      const res = await fetch("/api/message", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      if (!res.ok) {
        throw new Error("Server error " + res.status);
      }

      const data = await res.json();
      const reply = data.assistant?.content || "(no response)";

      const aiBubble = createBubble("assistant", reply);
      chat.appendChild(aiBubble);
      scrollToBottom();
      setStatus("");
    } catch (err) {
      const aiBubble = createBubble(
        "assistant",
        "Error talking to Gemini: " + err.message
      );
      chat.appendChild(aiBubble);
      scrollToBottom();
      setStatus("Error, try again.");
    } finally {
      sendBtn.disabled = false;
      input.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value;
    input.value = "";
    sendMessage(text);
  });

  clearBtn.addEventListener("click", async () => {
    try {
      await fetch("/api/clear", { method: "POST" });
      while (chat.firstChild) {
        chat.removeChild(chat.firstChild);
      }
      setStatus("Cleared history.");
      setTimeout(() => setStatus(""), 1500);
    } catch {
      setStatus("Could not clear history.");
    }
  });

  scrollToBottom();
});

