/**
 * Open Arena — React Hooks for API Integration
 *
 * Custom hooks that connect the frontend UI to the FastAPI backend.
 * Each hook manages state, loading, errors, and API calls for its domain.
 */

import { useState, useEffect, useCallback, useRef } from "react";

const API_BASE = "http://localhost:8000/api/v1";

// ============================================================
// Generic Fetch Helper
// ============================================================

function getToken() {
  return localStorage.getItem("arena_token") || null;
}

async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = { "Content-Type": "application/json", ...options.headers };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `API Error ${res.status}`);
  }
  return res.json();
}

// ============================================================
// Auth Hook
// ============================================================

export function useAuth() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (token) {
      apiFetch("/auth/me")
        .then(setUser)
        .catch(() => { localStorage.removeItem("arena_token"); })
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  const login = async (username, password) => {
    const res = await apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    localStorage.setItem("arena_token", res.access_token);
    setUser(res.user);
    return res;
  };

  const register = async (username, email, password) => {
    const res = await apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, email, password }),
    });
    localStorage.setItem("arena_token", res.access_token);
    setUser(res.user);
    return res;
  };

  const logout = () => {
    localStorage.removeItem("arena_token");
    setUser(null);
  };

  return { user, loading, login, register, logout, isAuthenticated: !!user };
}

// ============================================================
// Chat Hook
// ============================================================

export function useChat() {
  const [models, setModels] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [messages, setMessages] = useState([]);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState(null);

  const loadModels = useCallback(async () => {
    try {
      const res = await apiFetch("/chat/models");
      setModels(res.models || []);
    } catch (e) { setError(e.message); }
  }, []);

  const loadConversations = useCallback(async () => {
    try {
      const res = await apiFetch("/chat/conversations");
      setConversations(res);
    } catch (e) { setError(e.message); }
  }, []);

  const sendMessage = useCallback(async (message, modelIds, conversationId = null, opts = {}) => {
    setError(null);
    try {
      const res = await apiFetch("/chat/completions", {
        method: "POST",
        body: JSON.stringify({
          message,
          model_ids: modelIds,
          conversation_id: conversationId,
          temperature: opts.temperature || 0.7,
          max_tokens: opts.maxTokens || 2048,
          system_prompt: opts.systemPrompt || null,
        }),
      });
      return res;
    } catch (e) {
      setError(e.message);
      throw e;
    }
  }, []);

  const sendMessageStream = useCallback(async (message, modelId, conversationId, onChunk) => {
    setStreaming(true);
    setError(null);
    try {
      const token = getToken();
      const headers = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;

      const res = await fetch(`${API_BASE}/chat/completions/stream`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          message,
          model_ids: [modelId],
          conversation_id: conversationId,
          stream: true,
        }),
      });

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
              onChunk(data);
            } catch {}
          }
        }
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setStreaming(false);
    }
  }, []);

  return { models, conversations, messages, streaming, error, loadModels, loadConversations, sendMessage, sendMessageStream };
}

// ============================================================
// RAG Hook
// ============================================================

export function useRAG() {
  const [collections, setCollections] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadCollections = useCallback(async () => {
    try {
      const res = await apiFetch("/rag/collections");
      setCollections(res);
    } catch (e) { setError(e.message); }
  }, []);

  const loadDocuments = useCallback(async (collectionName) => {
    try {
      const q = collectionName ? `?collection_name=${collectionName}` : "";
      const res = await apiFetch(`/documents${q}`);
      setDocuments(res);
    } catch (e) { setError(e.message); }
  }, []);

  const uploadDocument = useCallback(async (file, collectionName = "default", chunkSize = 1000) => {
    setLoading(true);
    setError(null);
    try {
      const token = getToken();
      const formData = new FormData();
      formData.append("file", file);
      formData.append("collection_name", collectionName);
      formData.append("chunk_size", chunkSize);

      const headers = {};
      if (token) headers["Authorization"] = `Bearer ${token}`;

      const res = await fetch(`${API_BASE}/documents/upload`, { method: "POST", headers, body: formData });
      if (!res.ok) throw new Error((await res.json()).detail || "Upload failed");
      return await res.json();
    } catch (e) {
      setError(e.message);
      throw e;
    } finally {
      setLoading(false);
    }
  }, []);

  const query = useCallback(async (question, collectionName, modelId = "gpt-4o", topK = 5) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/rag/query", {
        method: "POST",
        body: JSON.stringify({ question, collection_name: collectionName, model_id: modelId, top_k: topK }),
      });
      return res;
    } catch (e) {
      setError(e.message);
      throw e;
    } finally {
      setLoading(false);
    }
  }, []);

  const createCollection = useCallback(async (name) => {
    try {
      return await apiFetch("/rag/collections", { method: "POST", body: JSON.stringify({ name }) });
    } catch (e) { setError(e.message); throw e; }
  }, []);

  const deleteDocument = useCallback(async (id) => {
    try {
      return await apiFetch(`/documents/${id}`, { method: "DELETE" });
    } catch (e) { setError(e.message); throw e; }
  }, []);

  return { collections, documents, loading, error, loadCollections, loadDocuments, uploadDocument, query, createCollection, deleteDocument };
}

// ============================================================
// Chains Hook
// ============================================================

export function useChains() {
  const [chains, setChains] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  const loadChains = useCallback(async () => {
    try {
      const res = await apiFetch("/chains");
      setChains(res);
    } catch (e) { setError(e.message); }
  }, []);

  const loadTemplates = useCallback(async () => {
    try {
      const res = await apiFetch("/chains/templates");
      setTemplates(res.templates || []);
    } catch (e) { setError(e.message); }
  }, []);

  const createChain = useCallback(async (data) => {
    try {
      return await apiFetch("/chains", { method: "POST", body: JSON.stringify(data) });
    } catch (e) { setError(e.message); throw e; }
  }, []);

  const runChain = useCallback(async (chainId, inputData) => {
    setRunning(true);
    setError(null);
    try {
      const res = await apiFetch(`/chains/${chainId}/run`, {
        method: "POST",
        body: JSON.stringify({ input_data: inputData }),
      });
      return res;
    } catch (e) {
      setError(e.message);
      throw e;
    } finally {
      setRunning(false);
    }
  }, []);

  const runChainStream = useCallback(async (chainId, inputData, onEvent) => {
    setRunning(true);
    setError(null);
    try {
      const token = getToken();
      const headers = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;

      const res = await fetch(`${API_BASE}/chains/${chainId}/run/stream`, {
        method: "POST",
        headers,
        body: JSON.stringify({ input_data: inputData }),
      });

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
            try { onEvent(JSON.parse(line.slice(6))); } catch {}
          }
        }
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }, []);

  const deleteChain = useCallback(async (id) => {
    try {
      return await apiFetch(`/chains/${id}`, { method: "DELETE" });
    } catch (e) { setError(e.message); throw e; }
  }, []);

  return { chains, templates, running, error, loadChains, loadTemplates, createChain, runChain, runChainStream, deleteChain };
}

// ============================================================
// Analytics Hook
// ============================================================

export function useAnalytics() {
  const [overview, setOverview] = useState(null);
  const [modelUsage, setModelUsage] = useState([]);
  const [timeline, setTimeline] = useState([]);
  const [loading, setLoading] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, mu, tl] = await Promise.all([
        apiFetch("/analytics/overview"),
        apiFetch("/analytics/models"),
        apiFetch("/analytics/timeline?days=7"),
      ]);
      setOverview(ov);
      setModelUsage(mu);
      setTimeline(tl);
    } catch {}
    setLoading(false);
  }, []);

  return { overview, modelUsage, timeline, loading, loadAll };
}

// ============================================================
// Health Hook
// ============================================================

export function useHealth() {
  const [health, setHealth] = useState(null);

  const check = useCallback(async () => {
    try {
      const res = await fetch("http://localhost:8000/health");
      setHealth(await res.json());
    } catch {
      setHealth({ status: "unreachable", services: {} });
    }
  }, []);

  return { health, check };
}
