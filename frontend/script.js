const API_BASE = window.location.origin;

let currentStory = "";

async function generateStory() {
    const genre = document.getElementById("genre").value;
    const age_group = document.getElementById("age_group").value;
    const theme = document.getElementById("theme").value;
    const length = document.getElementById("length").value;
    const custom_instructions = document.getElementById("custom_instructions").value;

    // UI state
    showLoading(true);
    hideError();
    hideStory();

    try {
        const response = await fetch(`${API_BASE}/generate`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ genre, age_group, theme, length, custom_instructions }),
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || `Server error (${response.status})`);
        }

        currentStory = data.story;

        // Display story
        document.getElementById("story-text").innerText = data.story;
        document.getElementById("story-genre").textContent = data.genre;
        document.getElementById("story-age").textContent = data.age_group;
        document.getElementById("story-theme").textContent = data.theme;

        // Show model badge
        const modelBadge = document.getElementById("story-model");
        if (data.model) {
            modelBadge.textContent = `⚡ ${data.model}`;
            modelBadge.classList.remove("hidden");
        } else {
            modelBadge.classList.add("hidden");
        }

        showStory();
    } catch (err) {
        showError(err.message);
    } finally {
        showLoading(false);
    }
}

async function generateAudio() {
    if (!currentStory) return;

    const audioBtn = document.getElementById("audio-btn");
    audioBtn.disabled = true;
    audioBtn.textContent = "⏳ Generating audio...";

    try {
        const response = await fetch(`${API_BASE}/generate-audio`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: currentStory }),
        });

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.error || "Audio generation failed");
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);

        const audioEl = document.getElementById("story-audio");
        audioEl.src = url;
        document.getElementById("audio-player").classList.remove("hidden");
        audioEl.play();
    } catch (err) {
        showError("Audio error: " + err.message);
    } finally {
        audioBtn.disabled = false;
        audioBtn.textContent = "🔊 Listen";
    }
}

function copyStory() {
    if (!currentStory) return;
    navigator.clipboard.writeText(currentStory).then(() => {
        showToast("Story copied to clipboard!");
    });
}

function downloadStory() {
    if (!currentStory) return;
    const blob = new Blob([currentStory], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "story.txt";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------------------
// UI Helpers
// ---------------------------------------------------------------------------

function showLoading(show) {
    document.getElementById("loading").classList.toggle("hidden", !show);
    document.getElementById("generate-btn").disabled = show;
}

function showError(msg) {
    const el = document.getElementById("error");
    el.textContent = msg;
    el.classList.remove("hidden");
}

function hideError() {
    document.getElementById("error").classList.add("hidden");
}

function showStory() {
    document.getElementById("story-output").classList.remove("hidden");
}

function hideStory() {
    document.getElementById("story-output").classList.add("hidden");
    document.getElementById("audio-player").classList.add("hidden");
}

function showToast(message) {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    document.body.appendChild(toast);

    requestAnimationFrame(() => toast.classList.add("show"));

    setTimeout(() => {
        toast.classList.remove("show");
        setTimeout(() => document.body.removeChild(toast), 300);
    }, 2000);
}