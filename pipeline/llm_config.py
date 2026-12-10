"""Zentrale LLM-Konfiguration für TRACE Pipeline."""

# oMLX Server
LLM_BASE_URL = "http://127.0.0.1:4711/v1"
LLM_ENDPOINT = f"{LLM_BASE_URL}/chat/completions"
EMBEDDING_ENDPOINT = f"{LLM_BASE_URL}/embeddings"
LLM_API_KEY = "5201"
LLM_HEADERS = {"Authorization": f"Bearer {LLM_API_KEY}"}
LLM_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"

# Vorheriger Stand (LM Studio):
# LLM_BASE_URL = "http://127.0.0.1:1234/v1"
# LLM_API_KEY = None
# LLM_MODEL = "Qwen3.6-35B-A3B-oQ4e-MTP"
