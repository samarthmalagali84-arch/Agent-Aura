# Agent-Aura (PRATHI-AURA)

A cross-platform, real-time multimodal desktop AI assistant built with **Python**, **PyQt6**, and the **Gemini Live API** — with optional support for fully local or third-party speech-to-text, LLM, and text-to-speech pipelines.

> For full feature deep-dives and architecture notes, see [`AURA main/readme.md`](AURA%20main/readme.md) and [`AURA_AUDIT_REPORT.md`](AURA_AUDIT_REPORT.md).

---

## Project Architecture

```text
Agent-Aura/
├── main.py                  # Root launcher (auto-uses AURA main/.venv + UTF-8/Qt env)
├── aura_ui.py               # Root UI entry alias (delegates to main.py)
├── AURA_AUDIT_REPORT.md     # Engineering audit, fixes & test verification summary
├── index.html / script.js / style.css  # Standalone Cosmic Energy Orb web canvas
└── AURA main/               # Core application package
    ├── main.py              # Asyncio + Gemini Live session, audio I/O, tool dispatch
    ├── ui.py                # PyQt6 holographic HUD, avatar, waveform, modal overlays
    ├── setup.py             # OS-aware dependency + Playwright installer
    ├── requirements.txt     # Core & OS-marked Python dependencies
    ├── actions/             # 23 built-in computer/system/web/media skill modules
    ├── core/                # Avatar mesh/visemes, audio devices, echo guard, wake word,
    │                        #   clap detector, undo stack, confirmation gate, loaders
    ├── providers/           # Optional STT/LLM/TTS engines (Ollama, OpenAI-compat,
    │                        #   faster-whisper, Piper, ElevenLabs, system TTS)
    ├── memory/              # Config manager (api_keys.json) & long-term memory
    ├── plugins/             # Drop-in user plugins (_template.py included)
    ├── config/              # App icons & local api_keys.json (gitignored)
    └── tests/               # Automated unit & subsystem tests
```

---

## Prerequisites

| Requirement | Details |
|---|---|
| **OS** | Windows 10/11, macOS, or Linux (X11 recommended; Wayland restricts GUI input/screen capture) |
| **Python** | **3.11, 3.12, or 3.13** (`setup.py` explicitly blocks Python 3.14+ for PyQt6 `<6.10` compatibility) |
| **Audio** | Microphone + speakers/headphones for voice mode |
| **API Key** | Free **Gemini API key** ([Google AI Studio](https://aistudio.google.com/app/apikey)), or a local/third-party provider configured inside the app |

---

## How to Access & Run

### 1. Clone the Repository

```bash
git clone https://github.com/samarthmalagali84-arch/Agent-Aura.git
cd Agent-Aura
```

### 2. Create a Virtual Environment (Recommended Location)

Create the virtual environment inside `AURA main/.venv` so the root `main.py` launcher picks it up automatically.

**Windows (PowerShell):**
```powershell
cd "AURA main"
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(Python 3.11 or 3.13 also works, e.g. `py -3.13 -m venv .venv`.)*

**macOS / Linux:**
```bash
cd "AURA main"
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies (One-Time Setup)

From `AURA main/` with your virtual environment activated:

```bash
python setup.py
```

`setup.py` verifies your Python version (`3.11`–`3.13`), installs OS-filtered packages from `requirements.txt`, and installs Playwright (`chromium` and `firefox`) for browser automation.

If you prefer installing Python packages manually without Playwright setup:
```bash
pip install -r requirements.txt
```

### 4. Launch AURA

**Option A — From the repository root (`Agent-Aura/`):**
```bash
python main.py
```
*(Or `py main.py` on Windows, or `python aura_ui.py`.)*  
The root launcher automatically invokes `AURA main/.venv/Scripts/python.exe` (when present), sets UTF-8 console encoding, and configures Qt multimedia flags.

**Option B — Directly from `AURA main/` (with `.venv` active):**
```bash
cd "AURA main"
python main.py
```

### 5. First-Time Configuration

- On first launch (when `AURA main/config/api_keys.json` does not exist yet), AURA opens the **Setup** overlay.
- Paste your **Gemini API key** and select your OS to start using Gemini Live immediately.
- **Using local or custom providers instead of Gemini Live:** Open **⚙ → ENGINE & PROVIDERS** inside the HUD to configure:
  - **Hearing (STT):** `faster-whisper` (one-click install from the panel) or a transcription API
  - **Thinking (LLM):** Any `/v1/chat/completions` endpoint (Ollama, LM Studio, llama.cpp, vLLM, OpenAI, Groq, DeepSeek, OpenRouter, etc.)
  - **Speaking (TTS):** `piper-tts` (neural offline voices, one-click install), OS system voices, or ElevenLabs
- **Optional Wake Word ("Hey AURA"):** Enable and download from **⚙ → WAKE WORD** inside the app.

---

## Running Tests

From `AURA main/` with `.venv` active:

```bash
# Unit & subsystem tests (UI dialogs, voice subsystem, music player, clap detector, news)
python -m unittest discover -s tests

# Local/third-party provider pipeline self-tests (no API key or network required)
python -m providers._tests
```

---

## Privacy & Security

- Local secrets (`AURA main/config/api_keys.json`, OAuth tokens, TLS certs, WhatsApp sessions) and personal assistant memory (`AURA main/memory/long_term.json`) are excluded via `.gitignore` and never committed to the repository.
