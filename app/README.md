# Gemma 4 Developer Agent Bench (`app/`)

A zero-dependency, sandboxed local workbench for running clean top-performing SWE-agent engines from the Kaggle **Gemma 4 Developer Agent Competition** against bundled practical use cases or any local repository.

## Run

```bash
python3 app/server.py              # opens http://127.0.0.1:8765/?t=<token>
python3 app/server.py --no-open    # print URL without opening a browser
```

Requires Python 3.9+ (`pytest` recommended for running the bundled verification checks).

## Providers & Security
- **Offline Demo (`mock`):** Zero API key needed; runs all 3 bundled use cases (`app/examples/`) through the real sandbox, git diff capture, and `pytest`.
- **Local Gemma 4 (`local_gemma`):** Connects to local `vLLM` (`http://127.0.0.1:8000/v1`) or `Ollama` (`http://127.0.0.1:11434/v1`) with no API key required.
- **Cloud APIs (`gemini`, `deepseek`, `openai`):** Click **API Keys** in the UI to add your own key. Keys are stored locally at `~/.gemma4-agent/providers.json` (`chmod 0600`), never committed to git, never returned to the browser, and stripped from sandboxed command environments.
