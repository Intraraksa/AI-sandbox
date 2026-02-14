/**
 * Open Arena — API Client Service
 *
 * Handles all communication between React frontend and FastAPI backend.
 * Includes JWT authentication, error handling, and SSE streaming support.
 */

const API_BASE = import.meta.env?.VITE_API_URL || "http://localhost:8000/api/v1";

class ApiClient {
  constructor() {
    this.token = localStorage.getItem("arena_token") || null;
  }

  // --- Auth ---
  setToken(token) {
    this.token = token;
    if (token) {
      localStorage.setItem("arena_token", token);
    } else {
      localStorage.removeItem("arena_token");
    }
  }

  getHeaders() {
    const headers = { "Content-Type": "application/json" };
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }
    return headers;
  }

  async request(method, path, body = null) {
    const options = { method, headers: this.getHeaders() };
    if (body) options.body = JSON.stringify(body);

    const res = await fetch(`${API_BASE}${path}`, options);
    if (!res.ok) {
      const error = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(error.detail || `API Error: ${res.status}`);
    }
    return res.json();
  }

  async uploadFile(path, file, fields = {}) {
    const formData = new FormData();
    formData.append("file", file);
    Object.entries(fields).forEach(([k, v]) => formData.append(k, v));

    const headers = {};
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;

    const res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers,
      body: formData,
    });
    if (!res.ok) {
      const error = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(error.detail || "Upload failed");
    }
    return res.json();
  }

  streamSSE(path, body, onEvent) {
    return fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify(body),
    }).then(async (res) => {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              onEvent(data);
            } catch {}
          }
        }
      }
    });
  }

  // --- Auth endpoints ---
  register(data) { return this.request("POST", "/auth/register", data); }
  login(data) { return this.request("POST", "/auth/login", data); }
  getProfile() { return this.request("GET", "/auth/me"); }

  // --- Chat ---
  chatComplete(data) { return this.request("POST", "/chat/completions", data); }
  chatStream(data, onEvent) { return this.streamSSE("/chat/completions/stream", data, onEvent); }
  getModels() { return this.request("GET", "/chat/models"); }
  getConversations() { return this.request("GET", "/chat/conversations"); }
  deleteConversation(id) { return this.request("DELETE", `/chat/conversations/${id}`); }

  // --- RAG ---
  ragQuery(data) { return this.request("POST", "/rag/query", data); }
  ragStream(data, onEvent) { return this.streamSSE("/rag/query/stream", data, onEvent); }
  getCollections() { return this.request("GET", "/rag/collections"); }
  createCollection(data) { return this.request("POST", "/rag/collections", data); }
  deleteCollection(name) { return this.request("DELETE", `/rag/collections/${name}`); }

  // --- Documents ---
  uploadDocument(file, settings = {}) {
    return this.uploadFile("/documents/upload", file, settings);
  }
  getDocuments(collection) {
    const q = collection ? `?collection_name=${collection}` : "";
    return this.request("GET", `/documents${q}`);
  }
  deleteDocument(id) { return this.request("DELETE", `/documents/${id}`); }
  getDocumentChunks(id) { return this.request("GET", `/documents/${id}/chunks`); }

  // --- Chains ---
  createChain(data) { return this.request("POST", "/chains", data); }
  getChains() { return this.request("GET", "/chains"); }
  getChain(id) { return this.request("GET", `/chains/${id}`); }
  updateChain(id, data) { return this.request("PUT", `/chains/${id}`, data); }
  deleteChain(id) { return this.request("DELETE", `/chains/${id}`); }
  runChain(id, data) { return this.request("POST", `/chains/${id}/run`, data); }
  runChainStream(id, data, onEvent) {
    return this.streamSSE(`/chains/${id}/run/stream`, data, onEvent);
  }
  getChainTemplates() { return this.request("GET", "/chains/templates"); }
  getChainRuns(id) { return this.request("GET", `/chains/${id}/runs`); }

  // --- Analytics ---
  getAnalyticsOverview() { return this.request("GET", "/analytics/overview"); }
  getModelUsage() { return this.request("GET", "/analytics/models"); }
  getUsageTimeline(days = 7) { return this.request("GET", `/analytics/timeline?days=${days}`); }

  // --- Health ---
  health() { return fetch(`${API_BASE.replace("/api/v1", "")}/health`).then(r => r.json()); }
}

export const api = new ApiClient();
export default api;
