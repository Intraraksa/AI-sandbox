import { useState, useEffect, useRef, useCallback } from "react";

// ============================================================
// OPEN ARENA CLONE — TR Labs-Inspired AI Playground
// Features: Multi-model Chat | RAG | Chain Builder | Analytics
// ============================================================

// --- Theme & Design Tokens ---
const theme = {
  bg: "#0a0e17",
  bgCard: "#111827",
  bgCardHover: "#1a2235",
  bgSidebar: "#0d1220",
  border: "#1e293b",
  borderActive: "#3b82f6",
  text: "#e2e8f0",
  textMuted: "#94a3b8",
  textDim: "#64748b",
  accent: "#3b82f6",
  accentGlow: "rgba(59, 130, 246, 0.15)",
  accentLight: "#60a5fa",
  success: "#10b981",
  warning: "#f59e0b",
  error: "#ef4444",
  purple: "#8b5cf6",
  pink: "#ec4899",
  cyan: "#06b6d4",
  orange: "#f97316",
};

const models = [
  { id: "gpt-4o", name: "GPT-4o", provider: "OpenAI", color: "#10b981", icon: "⬡" },
  { id: "claude-sonnet", name: "Claude Sonnet", provider: "Anthropic", color: "#d97706", icon: "◈" },
  { id: "gemini-pro", name: "Gemini Pro", provider: "Google", color: "#3b82f6", icon: "◆" },
  { id: "llama-3", name: "Llama 3", provider: "Meta", color: "#8b5cf6", icon: "◎" },
];

// --- Reusable Components ---
const Icon = ({ children, size = 16 }) => (
  <span style={{ fontSize: size, lineHeight: 1, display: "inline-flex", alignItems: "center" }}>
    {children}
  </span>
);

const Badge = ({ children, color = theme.accent, small = false }) => (
  <span
    style={{
      background: `${color}20`,
      color: color,
      padding: small ? "2px 6px" : "3px 10px",
      borderRadius: 6,
      fontSize: small ? 10 : 11,
      fontWeight: 600,
      letterSpacing: "0.03em",
      textTransform: "uppercase",
      whiteSpace: "nowrap",
    }}
  >
    {children}
  </span>
);

const Button = ({ children, onClick, variant = "primary", style: s = {}, disabled = false }) => {
  const [hovered, setHovered] = useState(false);
  const base = {
    border: "none",
    borderRadius: 8,
    padding: "8px 16px",
    fontSize: 13,
    fontWeight: 600,
    cursor: disabled ? "not-allowed" : "pointer",
    transition: "all 0.2s",
    display: "inline-flex",
    alignItems: "center",
    gap: 6,
    opacity: disabled ? 0.5 : 1,
    fontFamily: "inherit",
  };
  const variants = {
    primary: {
      background: hovered ? "#2563eb" : theme.accent,
      color: "#fff",
      boxShadow: hovered ? `0 0 20px ${theme.accentGlow}` : "none",
    },
    ghost: {
      background: hovered ? `${theme.accent}15` : "transparent",
      color: theme.textMuted,
      border: `1px solid ${hovered ? theme.accent : theme.border}`,
    },
    danger: {
      background: hovered ? "#dc2626" : `${theme.error}15`,
      color: hovered ? "#fff" : theme.error,
    },
  };
  return (
    <button
      onClick={disabled ? undefined : onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{ ...base, ...variants[variant], ...s }}
    >
      {children}
    </button>
  );
};

const TextArea = ({ value, onChange, placeholder, onKeyDown, rows = 1 }) => {
  const ref = useRef(null);
  useEffect(() => {
    if (ref.current) {
      ref.current.style.height = "auto";
      ref.current.style.height = Math.min(ref.current.scrollHeight, 160) + "px";
    }
  }, [value]);
  return (
    <textarea
      ref={ref}
      value={value}
      onChange={onChange}
      onKeyDown={onKeyDown}
      placeholder={placeholder}
      rows={rows}
      style={{
        width: "100%",
        background: theme.bgCard,
        border: `1px solid ${theme.border}`,
        borderRadius: 10,
        padding: "12px 16px",
        color: theme.text,
        fontSize: 14,
        fontFamily: "inherit",
        resize: "none",
        outline: "none",
        lineHeight: 1.5,
        transition: "border 0.2s",
      }}
      onFocus={(e) => (e.target.style.borderColor = theme.accent)}
      onBlur={(e) => (e.target.style.borderColor = theme.border)}
    />
  );
};

// ============================================================
// 1. MULTI-MODEL CHAT
// ============================================================
const MultiModelChat = () => {
  const [selectedModels, setSelectedModels] = useState(["gpt-4o", "claude-sonnet"]);
  const [input, setInput] = useState("");
  const [conversations, setConversations] = useState({});
  const [isLoading, setIsLoading] = useState(false);

  const toggleModel = (id) => {
    setSelectedModels((prev) =>
      prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]
    );
  };

  const simulateResponse = (modelId, prompt) => {
    const responses = {
      "gpt-4o": `Based on my analysis of "${prompt.slice(0, 30)}...", I would recommend a structured approach. First, consider the key variables involved. The data suggests multiple pathways for optimization. Let me break this down into actionable steps with supporting evidence from recent research.`,
      "claude-sonnet": `That's a fascinating question about "${prompt.slice(0, 30)}...". Let me think through this carefully. There are several important dimensions to consider here. I'd approach this by examining the underlying principles first, then exploring practical applications. The nuance here matters significantly.`,
      "gemini-pro": `Analyzing "${prompt.slice(0, 30)}..." — I can identify several key patterns here. Drawing from my training data, this connects to broader trends in the field. Here's a comprehensive breakdown with multiple perspectives and supporting data points to consider.`,
      "llama-3": `Regarding "${prompt.slice(0, 30)}..." — this is an interesting area. From an open-source perspective, I see opportunities for community-driven solutions. Let me share insights that combine technical depth with practical applicability for your use case.`,
    };
    return responses[modelId] || "Response generated.";
  };

  const sendMessage = () => {
    if (!input.trim() || selectedModels.length === 0) return;
    setIsLoading(true);
    const userMsg = { role: "user", content: input, timestamp: Date.now() };

    const newConvos = { ...conversations };
    selectedModels.forEach((modelId) => {
      if (!newConvos[modelId]) newConvos[modelId] = [];
      newConvos[modelId] = [...newConvos[modelId], userMsg];
    });
    setConversations(newConvos);
    setInput("");

    setTimeout(() => {
      const withResponses = { ...newConvos };
      selectedModels.forEach((modelId) => {
        const response = {
          role: "assistant",
          content: simulateResponse(modelId, userMsg.content),
          timestamp: Date.now(),
          latency: Math.floor(Math.random() * 2000 + 500),
          tokens: Math.floor(Math.random() * 300 + 100),
        };
        withResponses[modelId] = [...(withResponses[modelId] || []), response];
      });
      setConversations(withResponses);
      setIsLoading(false);
    }, 1500);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", gap: 16 }}>
      {/* Model Selector */}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {models.map((m) => {
          const active = selectedModels.includes(m.id);
          return (
            <button
              key={m.id}
              onClick={() => toggleModel(m.id)}
              style={{
                background: active ? `${m.color}18` : theme.bgCard,
                border: `1.5px solid ${active ? m.color : theme.border}`,
                borderRadius: 10,
                padding: "8px 14px",
                color: active ? m.color : theme.textMuted,
                cursor: "pointer",
                display: "flex",
                alignItems: "center",
                gap: 8,
                fontSize: 13,
                fontWeight: 600,
                transition: "all 0.2s",
                fontFamily: "inherit",
              }}
            >
              <span style={{ fontSize: 16 }}>{m.icon}</span>
              {m.name}
              {active && (
                <span style={{ fontSize: 10, opacity: 0.7 }}>✓</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Chat Panels */}
      <div
        style={{
          flex: 1,
          display: "grid",
          gridTemplateColumns: `repeat(${Math.min(selectedModels.length, 3)}, 1fr)`,
          gap: 12,
          overflow: "hidden",
        }}
      >
        {selectedModels.map((modelId) => {
          const model = models.find((m) => m.id === modelId);
          const msgs = conversations[modelId] || [];
          return (
            <div
              key={modelId}
              style={{
                background: theme.bgCard,
                borderRadius: 12,
                border: `1px solid ${theme.border}`,
                display: "flex",
                flexDirection: "column",
                overflow: "hidden",
              }}
            >
              {/* Panel Header */}
              <div
                style={{
                  padding: "10px 14px",
                  borderBottom: `1px solid ${theme.border}`,
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                  background: `${model.color}08`,
                }}
              >
                <span style={{ fontSize: 18, color: model.color }}>{model.icon}</span>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 700, color: theme.text }}>
                    {model.name}
                  </div>
                  <div style={{ fontSize: 10, color: theme.textDim }}>{model.provider}</div>
                </div>
              </div>

              {/* Messages */}
              <div
                style={{
                  flex: 1,
                  overflow: "auto",
                  padding: 12,
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                {msgs.length === 0 && (
                  <div
                    style={{
                      color: theme.textDim,
                      fontSize: 12,
                      textAlign: "center",
                      marginTop: 40,
                      fontStyle: "italic",
                    }}
                  >
                    Send a message to start...
                  </div>
                )}
                {msgs.map((msg, i) => (
                  <div
                    key={i}
                    style={{
                      padding: "10px 12px",
                      borderRadius: 10,
                      background:
                        msg.role === "user" ? `${theme.accent}12` : `${model.color}08`,
                      borderLeft: `3px solid ${msg.role === "user" ? theme.accent : model.color}`,
                      fontSize: 13,
                      lineHeight: 1.6,
                      color: theme.text,
                    }}
                  >
                    <div style={{ fontSize: 10, color: theme.textDim, marginBottom: 4, fontWeight: 600 }}>
                      {msg.role === "user" ? "You" : model.name}
                      {msg.latency && (
                        <span style={{ marginLeft: 8, color: theme.textDim }}>
                          {msg.latency}ms · {msg.tokens} tokens
                        </span>
                      )}
                    </div>
                    {msg.content}
                  </div>
                ))}
                {isLoading && (
                  <div style={{ color: model.color, fontSize: 12, padding: 8 }}>
                    <span style={{ animation: "pulse 1.5s infinite" }}>● </span>
                    Generating...
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Input */}
      <div style={{ display: "flex", gap: 8 }}>
        <div style={{ flex: 1 }}>
          <TextArea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Compare model responses side-by-side..."
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), sendMessage())}
          />
        </div>
        <Button onClick={sendMessage} disabled={isLoading || !input.trim()} style={{ alignSelf: "flex-end" }}>
          ▶ Send to {selectedModels.length} model{selectedModels.length !== 1 ? "s" : ""}
        </Button>
      </div>
    </div>
  );
};

// ============================================================
// 2. RAG — Upload Docs & Ask Questions
// ============================================================
const RAGPlayground = () => {
  const [docs, setDocs] = useState([
    { id: 1, name: "TR_Trust_Principles.pdf", size: "2.4 MB", chunks: 47, status: "indexed" },
    { id: 2, name: "CoCounsel_Whitepaper.pdf", size: "1.8 MB", chunks: 32, status: "indexed" },
  ]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState(null);
  const [selectedModel, setSelectedModel] = useState("claude-sonnet");
  const [topK, setTopK] = useState(5);
  const [isSearching, setIsSearching] = useState(false);

  const simulateRAG = () => {
    if (!query.trim()) return;
    setIsSearching(true);
    setTimeout(() => {
      setResults({
        answer:
          "Based on the retrieved documents, Thomson Reuters' Trust Principles were established in 1941 to preserve independence, integrity, and freedom from bias. These principles are fundamental to the entire business and impose obligations on all employees. The Trust Principles ensure that Reuters news reporting maintains the highest standards of accuracy and objectivity, which has been a cornerstone of the company's 150+ year history.",
        sources: [
          {
            doc: "TR_Trust_Principles.pdf",
            chunk: "Section 2.1",
            score: 0.94,
            text: "The Trust Principles were created in 1941 in the midst of the Second World War with the express purpose of preserving Reuters' independence...",
          },
          {
            doc: "TR_Trust_Principles.pdf",
            chunk: "Section 1.3",
            score: 0.89,
            text: "The Thomson Reuters Trust Principles impose obligations on the company and its employees to act at all times with integrity, independence...",
          },
          {
            doc: "CoCounsel_Whitepaper.pdf",
            chunk: "Section 4.2",
            score: 0.76,
            text: "CoCounsel's design philosophy reflects Thomson Reuters' commitment to trusted, verifiable AI outputs with full citation trails...",
          },
        ],
        metrics: { retrievalTime: 142, generationTime: 1834, totalTokens: 487 },
      });
      setIsSearching(false);
    }, 2000);
  };

  return (
    <div style={{ display: "flex", gap: 16, height: "100%" }}>
      {/* Left: Document Manager */}
      <div
        style={{
          width: 280,
          background: theme.bgCard,
          borderRadius: 12,
          border: `1px solid ${theme.border}`,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        <div style={{ padding: 14, borderBottom: `1px solid ${theme.border}` }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: theme.text, marginBottom: 10 }}>
            📁 Knowledge Base
          </div>
          <Button
            variant="ghost"
            style={{ width: "100%", justifyContent: "center" }}
            onClick={() => {
              const newDoc = {
                id: Date.now(),
                name: `Document_${docs.length + 1}.pdf`,
                size: `${(Math.random() * 3 + 0.5).toFixed(1)} MB`,
                chunks: Math.floor(Math.random() * 50 + 10),
                status: "indexing",
              };
              setDocs([...docs, newDoc]);
              setTimeout(() => {
                setDocs((prev) =>
                  prev.map((d) => (d.id === newDoc.id ? { ...d, status: "indexed" } : d))
                );
              }, 2000);
            }}
          >
            + Upload Document
          </Button>
        </div>
        <div style={{ flex: 1, overflow: "auto", padding: 8 }}>
          {docs.map((doc) => (
            <div
              key={doc.id}
              style={{
                padding: "10px 12px",
                borderRadius: 8,
                marginBottom: 4,
                background: `${theme.accent}08`,
                border: `1px solid ${theme.border}`,
              }}
            >
              <div style={{ fontSize: 12, fontWeight: 600, color: theme.text, marginBottom: 4 }}>
                {doc.name}
              </div>
              <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <Badge small color={doc.status === "indexed" ? theme.success : theme.warning}>
                  {doc.status}
                </Badge>
                <span style={{ fontSize: 10, color: theme.textDim }}>
                  {doc.chunks} chunks · {doc.size}
                </span>
              </div>
            </div>
          ))}
        </div>

        {/* RAG Settings */}
        <div style={{ padding: 14, borderTop: `1px solid ${theme.border}` }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: theme.textMuted, marginBottom: 8 }}>
            RETRIEVAL SETTINGS
          </div>
          <div style={{ marginBottom: 8 }}>
            <label style={{ fontSize: 11, color: theme.textDim, display: "block", marginBottom: 4 }}>
              Model
            </label>
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              style={{
                width: "100%",
                background: theme.bg,
                border: `1px solid ${theme.border}`,
                borderRadius: 6,
                padding: "6px 8px",
                color: theme.text,
                fontSize: 12,
                fontFamily: "inherit",
              }}
            >
              {models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label style={{ fontSize: 11, color: theme.textDim, display: "block", marginBottom: 4 }}>
              Top-K: {topK}
            </label>
            <input
              type="range"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              style={{ width: "100%", accentColor: theme.accent }}
            />
          </div>
        </div>
      </div>

      {/* Right: Query & Results */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 12 }}>
        {/* Query Input */}
        <div style={{ display: "flex", gap: 8 }}>
          <div style={{ flex: 1 }}>
            <TextArea
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a question about your documents..."
              onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), simulateRAG())}
            />
          </div>
          <Button onClick={simulateRAG} disabled={isSearching} style={{ alignSelf: "flex-end" }}>
            {isSearching ? "⟳ Searching..." : "🔍 Query"}
          </Button>
        </div>

        {/* Results */}
        {results && (
          <div style={{ flex: 1, overflow: "auto", display: "flex", flexDirection: "column", gap: 12 }}>
            {/* Answer */}
            <div
              style={{
                background: theme.bgCard,
                borderRadius: 12,
                border: `1px solid ${theme.border}`,
                padding: 16,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
                <span style={{ fontSize: 16 }}>💡</span>
                <span style={{ fontSize: 14, fontWeight: 700, color: theme.text }}>
                  Generated Answer
                </span>
                <Badge color={theme.success}>
                  {results.metrics.totalTokens} tokens
                </Badge>
              </div>
              <p style={{ fontSize: 14, lineHeight: 1.7, color: theme.text, margin: 0 }}>
                {results.answer}
              </p>
              <div
                style={{
                  marginTop: 12,
                  display: "flex",
                  gap: 16,
                  fontSize: 11,
                  color: theme.textDim,
                }}
              >
                <span>⚡ Retrieval: {results.metrics.retrievalTime}ms</span>
                <span>🧠 Generation: {results.metrics.generationTime}ms</span>
              </div>
            </div>

            {/* Sources */}
            <div style={{ fontSize: 13, fontWeight: 700, color: theme.text }}>
              📋 Retrieved Sources ({results.sources.length})
            </div>
            {results.sources.map((src, i) => (
              <div
                key={i}
                style={{
                  background: theme.bgCard,
                  borderRadius: 10,
                  border: `1px solid ${theme.border}`,
                  padding: 14,
                  borderLeft: `3px solid ${
                    src.score > 0.9 ? theme.success : src.score > 0.8 ? theme.warning : theme.textDim
                  }`,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                  <span style={{ fontSize: 12, fontWeight: 600, color: theme.text }}>
                    {src.doc} → {src.chunk}
                  </span>
                  <Badge
                    small
                    color={src.score > 0.9 ? theme.success : src.score > 0.8 ? theme.warning : theme.textDim}
                  >
                    Score: {src.score.toFixed(2)}
                  </Badge>
                </div>
                <p
                  style={{
                    fontSize: 12,
                    lineHeight: 1.6,
                    color: theme.textMuted,
                    margin: 0,
                    fontStyle: "italic",
                  }}
                >
                  "{src.text}"
                </p>
              </div>
            ))}
          </div>
        )}

        {!results && (
          <div
            style={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexDirection: "column",
              gap: 8,
              color: theme.textDim,
            }}
          >
            <span style={{ fontSize: 48, opacity: 0.3 }}>🔍</span>
            <span style={{ fontSize: 14 }}>Upload documents and ask questions</span>
            <span style={{ fontSize: 12 }}>RAG pipeline: Embed → Retrieve → Generate</span>
          </div>
        )}
      </div>
    </div>
  );
};

// ============================================================
// 3. CHAIN BUILDER — Drag-and-drop Workflows
// ============================================================
const nodeTypes = [
  { type: "prompt", label: "Prompt", icon: "💬", color: theme.accent, desc: "LLM prompt template" },
  { type: "llm", label: "LLM Call", icon: "🧠", color: theme.purple, desc: "Call AI model" },
  { type: "retriever", label: "Retriever", icon: "🔍", color: theme.cyan, desc: "Search knowledge base" },
  { type: "transform", label: "Transform", icon: "⚙️", color: theme.orange, desc: "Process data" },
  { type: "output", label: "Output", icon: "📤", color: theme.success, desc: "Final output" },
  { type: "condition", label: "Condition", icon: "🔀", color: theme.warning, desc: "If/else branch" },
];

const ChainBuilder = () => {
  const [nodes, setNodes] = useState([
    { id: 1, type: "prompt", x: 60, y: 80, config: { template: "Summarize the following: {input}" } },
    { id: 2, type: "retriever", x: 60, y: 200, config: { topK: 5, source: "Knowledge Base" } },
    { id: 3, type: "llm", x: 340, y: 140, config: { model: "claude-sonnet", temperature: 0.7 } },
    { id: 4, type: "output", x: 620, y: 140, config: { format: "markdown" } },
  ]);
  const [connections, setConnections] = useState([
    { from: 1, to: 3 },
    { from: 2, to: 3 },
    { from: 3, to: 4 },
  ]);
  const [dragging, setDragging] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [chainRunning, setChainRunning] = useState(false);
  const [activeNodes, setActiveNodes] = useState(new Set());
  const canvasRef = useRef(null);

  const handleCanvasMouseMove = (e) => {
    if (!dragging || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    setNodes((prev) =>
      prev.map((n) =>
        n.id === dragging.id
          ? { ...n, x: e.clientX - rect.left - dragging.offsetX, y: e.clientY - rect.top - dragging.offsetY }
          : n
      )
    );
  };

  const runChain = () => {
    setChainRunning(true);
    setActiveNodes(new Set());
    const order = [1, 2, 3, 4];
    order.forEach((id, i) => {
      setTimeout(() => {
        setActiveNodes((prev) => new Set([...prev, id]));
        if (i === order.length - 1) {
          setTimeout(() => {
            setChainRunning(false);
            setActiveNodes(new Set());
          }, 1000);
        }
      }, i * 800);
    });
  };

  const addNode = (type) => {
    const newNode = {
      id: Date.now(),
      type,
      x: 200 + Math.random() * 200,
      y: 100 + Math.random() * 200,
      config: {},
    };
    setNodes([...nodes, newNode]);
  };

  return (
    <div style={{ display: "flex", height: "100%", gap: 12 }}>
      {/* Node Palette */}
      <div
        style={{
          width: 180,
          background: theme.bgCard,
          borderRadius: 12,
          border: `1px solid ${theme.border}`,
          padding: 12,
          display: "flex",
          flexDirection: "column",
          gap: 6,
        }}
      >
        <div style={{ fontSize: 12, fontWeight: 700, color: theme.textMuted, marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.05em" }}>
          Components
        </div>
        {nodeTypes.map((nt) => (
          <button
            key={nt.type}
            onClick={() => addNode(nt.type)}
            style={{
              background: `${nt.color}10`,
              border: `1px solid ${nt.color}30`,
              borderRadius: 8,
              padding: "8px 10px",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              gap: 8,
              fontSize: 12,
              color: theme.text,
              fontFamily: "inherit",
              textAlign: "left",
              transition: "all 0.15s",
            }}
          >
            <span style={{ fontSize: 16 }}>{nt.icon}</span>
            <div>
              <div style={{ fontWeight: 600 }}>{nt.label}</div>
              <div style={{ fontSize: 10, color: theme.textDim }}>{nt.desc}</div>
            </div>
          </button>
        ))}
        <div style={{ marginTop: "auto", display: "flex", flexDirection: "column", gap: 6 }}>
          <Button onClick={runChain} disabled={chainRunning} style={{ width: "100%", justifyContent: "center" }}>
            {chainRunning ? "⟳ Running..." : "▶ Run Chain"}
          </Button>
          <Button
            variant="ghost"
            onClick={() => {
              setNodes([]);
              setConnections([]);
            }}
            style={{ width: "100%", justifyContent: "center" }}
          >
            🗑 Clear
          </Button>
        </div>
      </div>

      {/* Canvas */}
      <div
        ref={canvasRef}
        onMouseMove={handleCanvasMouseMove}
        onMouseUp={() => setDragging(null)}
        onMouseLeave={() => setDragging(null)}
        style={{
          flex: 1,
          background: `${theme.bgCard}`,
          borderRadius: 12,
          border: `1px solid ${theme.border}`,
          position: "relative",
          overflow: "hidden",
          backgroundImage: `radial-gradient(circle, ${theme.border} 1px, transparent 1px)`,
          backgroundSize: "24px 24px",
        }}
      >
        {/* Connection Lines (SVG) */}
        <svg
          style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%", pointerEvents: "none" }}
        >
          {connections.map((conn, i) => {
            const fromNode = nodes.find((n) => n.id === conn.from);
            const toNode = nodes.find((n) => n.id === conn.to);
            if (!fromNode || !toNode) return null;
            const x1 = fromNode.x + 120;
            const y1 = fromNode.y + 30;
            const x2 = toNode.x;
            const y2 = toNode.y + 30;
            const midX = (x1 + x2) / 2;
            const active = activeNodes.has(conn.from) && activeNodes.has(conn.to);
            return (
              <g key={i}>
                <path
                  d={`M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`}
                  fill="none"
                  stroke={active ? theme.success : theme.textDim}
                  strokeWidth={active ? 2.5 : 1.5}
                  strokeDasharray={active ? "none" : "6 3"}
                  opacity={active ? 1 : 0.4}
                />
                {/* Arrow */}
                <circle cx={x2} cy={y2} r={3} fill={active ? theme.success : theme.textDim} opacity={active ? 1 : 0.4} />
              </g>
            );
          })}
        </svg>

        {/* Nodes */}
        {nodes.map((node) => {
          const nt = nodeTypes.find((t) => t.type === node.type);
          const active = activeNodes.has(node.id);
          const selected = selectedNode === node.id;
          return (
            <div
              key={node.id}
              onMouseDown={(e) => {
                const rect = e.currentTarget.getBoundingClientRect();
                setDragging({
                  id: node.id,
                  offsetX: e.clientX - rect.left,
                  offsetY: e.clientY - rect.top,
                });
                setSelectedNode(node.id);
              }}
              style={{
                position: "absolute",
                left: node.x,
                top: node.y,
                width: 120,
                background: active ? `${theme.success}20` : theme.bg,
                border: `2px solid ${active ? theme.success : selected ? nt.color : theme.border}`,
                borderRadius: 10,
                padding: "10px 12px",
                cursor: "grab",
                userSelect: "none",
                transition: "border-color 0.3s, background 0.3s",
                boxShadow: active
                  ? `0 0 16px ${theme.success}40`
                  : selected
                  ? `0 0 12px ${nt.color}30`
                  : "0 2px 8px rgba(0,0,0,0.3)",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
                <span style={{ fontSize: 14 }}>{nt.icon}</span>
                <span style={{ fontSize: 11, fontWeight: 700, color: theme.text }}>{nt.label}</span>
              </div>
              <div style={{ fontSize: 10, color: theme.textDim }}>
                {node.config?.model || node.config?.template?.slice(0, 20) || node.config?.source || node.config?.format || "Configure..."}
              </div>
              {active && (
                <div
                  style={{
                    position: "absolute",
                    top: -6,
                    right: -6,
                    width: 12,
                    height: 12,
                    borderRadius: "50%",
                    background: theme.success,
                    boxShadow: `0 0 8px ${theme.success}`,
                  }}
                />
              )}
            </div>
          );
        })}

        {nodes.length === 0 && (
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexDirection: "column",
              gap: 8,
              color: theme.textDim,
            }}
          >
            <span style={{ fontSize: 48, opacity: 0.3 }}>🔗</span>
            <span style={{ fontSize: 14 }}>Click components to add nodes</span>
            <span style={{ fontSize: 12 }}>Drag to reposition · Click Run to execute</span>
          </div>
        )}
      </div>
    </div>
  );
};

// ============================================================
// 4. ANALYTICS DASHBOARD
// ============================================================
const AnalyticsDashboard = () => {
  const stats = [
    { label: "Monthly Active Users", value: "19,247", change: "+12.3%", icon: "👥", color: theme.accent },
    { label: "Total Queries", value: "847,293", change: "+28.7%", icon: "💬", color: theme.purple },
    { label: "Avg Response Time", value: "1.2s", change: "-18.4%", icon: "⚡", color: theme.success },
    { label: "Knowledge Base Docs", value: "2,847", change: "+6.2%", icon: "📄", color: theme.cyan },
  ];

  const modelUsage = [
    { model: "GPT-4o", queries: 312847, pct: 37, color: "#10b981" },
    { model: "Claude Sonnet", queries: 254103, pct: 30, color: "#d97706" },
    { model: "Gemini Pro", queries: 168234, pct: 20, color: "#3b82f6" },
    { model: "Llama 3", queries: 112109, pct: 13, color: "#8b5cf6" },
  ];

  const weeklyData = [
    { day: "Mon", queries: 4200 },
    { day: "Tue", queries: 5100 },
    { day: "Wed", queries: 5800 },
    { day: "Thu", queries: 4900 },
    { day: "Fri", queries: 5400 },
    { day: "Sat", queries: 2100 },
    { day: "Sun", queries: 1800 },
  ];
  const maxQueries = Math.max(...weeklyData.map((d) => d.queries));

  const topUseCases = [
    { name: "Legal Research", count: 23847, growth: "+15%" },
    { name: "Tax Compliance Q&A", count: 18293, growth: "+22%" },
    { name: "Document Summarization", count: 15847, growth: "+8%" },
    { name: "Contract Analysis", count: 12384, growth: "+31%" },
    { name: "News Verification", count: 9847, growth: "+5%" },
  ];

  const departments = [
    { name: "Legal", users: 4200, pct: 85 },
    { name: "Tax & Accounting", users: 3800, pct: 78 },
    { name: "Engineering", users: 2100, pct: 92 },
    { name: "Product", users: 1800, pct: 88 },
    { name: "Customer Support", users: 3200, pct: 72 },
    { name: "Content Ops", users: 2400, pct: 68 },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, overflow: "auto", height: "100%" }}>
      {/* Stats Row */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12 }}>
        {stats.map((stat, i) => (
          <div
            key={i}
            style={{
              background: theme.bgCard,
              borderRadius: 12,
              border: `1px solid ${theme.border}`,
              padding: 16,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "start" }}>
              <div>
                <div style={{ fontSize: 11, color: theme.textDim, marginBottom: 6, fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.04em" }}>
                  {stat.label}
                </div>
                <div style={{ fontSize: 26, fontWeight: 800, color: theme.text, letterSpacing: "-0.02em" }}>
                  {stat.value}
                </div>
              </div>
              <span style={{ fontSize: 24, opacity: 0.6 }}>{stat.icon}</span>
            </div>
            <div
              style={{
                marginTop: 8,
                fontSize: 12,
                fontWeight: 600,
                color: stat.change.startsWith("+") ? theme.success : theme.error,
              }}
            >
              {stat.change} vs last month
            </div>
          </div>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        {/* Weekly Activity Chart */}
        <div
          style={{
            background: theme.bgCard,
            borderRadius: 12,
            border: `1px solid ${theme.border}`,
            padding: 16,
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 700, color: theme.text, marginBottom: 16 }}>
            📊 Weekly Query Volume
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 140 }}>
            {weeklyData.map((d, i) => (
              <div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 6 }}>
                <span style={{ fontSize: 10, color: theme.textDim }}>{(d.queries / 1000).toFixed(1)}k</span>
                <div
                  style={{
                    width: "100%",
                    height: `${(d.queries / maxQueries) * 100}px`,
                    background: `linear-gradient(to top, ${theme.accent}, ${theme.accentLight})`,
                    borderRadius: 6,
                    transition: "height 0.5s",
                    minHeight: 8,
                  }}
                />
                <span style={{ fontSize: 11, color: theme.textMuted, fontWeight: 600 }}>{d.day}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Model Usage */}
        <div
          style={{
            background: theme.bgCard,
            borderRadius: 12,
            border: `1px solid ${theme.border}`,
            padding: 16,
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 700, color: theme.text, marginBottom: 16 }}>
            🧠 Model Usage Distribution
          </div>
          {/* Stacked bar */}
          <div style={{ display: "flex", borderRadius: 8, overflow: "hidden", height: 28, marginBottom: 16 }}>
            {modelUsage.map((m, i) => (
              <div
                key={i}
                style={{
                  width: `${m.pct}%`,
                  background: m.color,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 10,
                  fontWeight: 700,
                  color: "#fff",
                }}
              >
                {m.pct}%
              </div>
            ))}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {modelUsage.map((m, i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ width: 10, height: 10, borderRadius: 3, background: m.color }} />
                <span style={{ fontSize: 12, color: theme.text, fontWeight: 600, flex: 1 }}>{m.model}</span>
                <span style={{ fontSize: 12, color: theme.textDim }}>
                  {(m.queries / 1000).toFixed(0)}k queries
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        {/* Top Use Cases */}
        <div
          style={{
            background: theme.bgCard,
            borderRadius: 12,
            border: `1px solid ${theme.border}`,
            padding: 16,
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 700, color: theme.text, marginBottom: 12 }}>
            🏆 Top Use Cases
          </div>
          {topUseCases.map((uc, i) => (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                padding: "8px 0",
                borderBottom: i < topUseCases.length - 1 ? `1px solid ${theme.border}` : "none",
              }}
            >
              <span
                style={{
                  width: 22,
                  height: 22,
                  borderRadius: 6,
                  background: `${theme.accent}20`,
                  color: theme.accent,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 11,
                  fontWeight: 800,
                  marginRight: 10,
                }}
              >
                {i + 1}
              </span>
              <span style={{ fontSize: 13, color: theme.text, flex: 1 }}>{uc.name}</span>
              <span style={{ fontSize: 12, color: theme.textDim, marginRight: 10 }}>
                {(uc.count / 1000).toFixed(1)}k
              </span>
              <Badge small color={theme.success}>
                {uc.growth}
              </Badge>
            </div>
          ))}
        </div>

        {/* Department Adoption */}
        <div
          style={{
            background: theme.bgCard,
            borderRadius: 12,
            border: `1px solid ${theme.border}`,
            padding: 16,
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 700, color: theme.text, marginBottom: 12 }}>
            🏢 Department Adoption Rate
          </div>
          {departments.map((dept, i) => (
            <div key={i} style={{ marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                <span style={{ fontSize: 12, color: theme.text, fontWeight: 600 }}>{dept.name}</span>
                <span style={{ fontSize: 11, color: theme.textDim }}>
                  {dept.users.toLocaleString()} users · {dept.pct}%
                </span>
              </div>
              <div
                style={{
                  height: 6,
                  background: `${theme.accent}15`,
                  borderRadius: 3,
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    height: "100%",
                    width: `${dept.pct}%`,
                    background: dept.pct > 80 ? theme.success : dept.pct > 70 ? theme.accent : theme.warning,
                    borderRadius: 3,
                    transition: "width 0.5s",
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

// ============================================================
// MAIN APP
// ============================================================
const tabs = [
  { id: "chat", label: "Multi-Model Chat", icon: "💬", desc: "Compare models side-by-side" },
  { id: "rag", label: "RAG Playground", icon: "🔍", desc: "Upload docs & ask questions" },
  { id: "chains", label: "Chain Builder", icon: "🔗", desc: "Visual workflow designer" },
  { id: "analytics", label: "Analytics", icon: "📊", desc: "Usage & performance metrics" },
];

export default function OpenArena() {
  const [activeTab, setActiveTab] = useState("chat");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  return (
    <div
      style={{
        display: "flex",
        height: "100vh",
        width: "100vw",
        background: theme.bg,
        color: theme.text,
        fontFamily: "'DM Sans', 'Segoe UI', system-ui, sans-serif",
        overflow: "hidden",
      }}
    >
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');
        * { box-sizing: border-box; margin: 0; padding: 0; }
        ::-webkit-scrollbar { width: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: ${theme.border}; border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: ${theme.textDim}; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }
        select option { background: ${theme.bg}; color: ${theme.text}; }
      `}</style>

      {/* Sidebar */}
      <div
        style={{
          width: sidebarCollapsed ? 60 : 220,
          background: theme.bgSidebar,
          borderRight: `1px solid ${theme.border}`,
          display: "flex",
          flexDirection: "column",
          transition: "width 0.3s",
          overflow: "hidden",
          flexShrink: 0,
        }}
      >
        {/* Logo */}
        <div
          style={{
            padding: sidebarCollapsed ? "16px 12px" : "16px 18px",
            borderBottom: `1px solid ${theme.border}`,
            display: "flex",
            alignItems: "center",
            gap: 10,
            cursor: "pointer",
          }}
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
        >
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 8,
              background: `linear-gradient(135deg, ${theme.accent}, ${theme.purple})`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 16,
              fontWeight: 800,
              color: "#fff",
              flexShrink: 0,
            }}
          >
            ◈
          </div>
          {!sidebarCollapsed && (
            <div>
              <div style={{ fontSize: 15, fontWeight: 800, color: theme.text, letterSpacing: "-0.02em" }}>
                Open Arena
              </div>
              <div style={{ fontSize: 10, color: theme.textDim, fontWeight: 500 }}>
                AI Playground v1.0
              </div>
            </div>
          )}
        </div>

        {/* Nav Tabs */}
        <div style={{ flex: 1, padding: "12px 8px", display: "flex", flexDirection: "column", gap: 4 }}>
          {tabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                style={{
                  background: active ? `${theme.accent}15` : "transparent",
                  border: "none",
                  borderRadius: 8,
                  padding: sidebarCollapsed ? "10px 0" : "10px 12px",
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  color: active ? theme.accent : theme.textMuted,
                  fontFamily: "inherit",
                  fontSize: 13,
                  fontWeight: active ? 700 : 500,
                  transition: "all 0.15s",
                  textAlign: "left",
                  justifyContent: sidebarCollapsed ? "center" : "flex-start",
                  borderLeft: active ? `3px solid ${theme.accent}` : "3px solid transparent",
                }}
              >
                <span style={{ fontSize: 18 }}>{tab.icon}</span>
                {!sidebarCollapsed && (
                  <div>
                    <div>{tab.label}</div>
                    <div style={{ fontSize: 10, color: theme.textDim, fontWeight: 400 }}>{tab.desc}</div>
                  </div>
                )}
              </button>
            );
          })}
        </div>

        {/* User */}
        {!sidebarCollapsed && (
          <div
            style={{
              padding: "12px 16px",
              borderTop: `1px solid ${theme.border}`,
              display: "flex",
              alignItems: "center",
              gap: 10,
            }}
          >
            <div
              style={{
                width: 30,
                height: 30,
                borderRadius: "50%",
                background: `linear-gradient(135deg, ${theme.cyan}, ${theme.accent})`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: 12,
                fontWeight: 700,
                color: "#fff",
              }}
            >
              NI
            </div>
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, color: theme.text }}>Nate Intraraksa</div>
              <div style={{ fontSize: 10, color: theme.textDim }}>AI Engineer</div>
            </div>
          </div>
        )}
      </div>

      {/* Main Content */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        {/* Header */}
        <div
          style={{
            padding: "12px 24px",
            borderBottom: `1px solid ${theme.border}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div>
            <h1
              style={{
                fontSize: 20,
                fontWeight: 800,
                color: theme.text,
                letterSpacing: "-0.02em",
                margin: 0,
              }}
            >
              {tabs.find((t) => t.id === activeTab)?.icon}{" "}
              {tabs.find((t) => t.id === activeTab)?.label}
            </h1>
            <p style={{ fontSize: 12, color: theme.textDim, marginTop: 2 }}>
              {tabs.find((t) => t.id === activeTab)?.desc}
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <Badge color={theme.success}>4 Models Connected</Badge>
            <Badge color={theme.cyan}>2 Knowledge Bases</Badge>
          </div>
        </div>

        {/* Content */}
        <div style={{ flex: 1, padding: 20, overflow: "hidden" }}>
          {activeTab === "chat" && <MultiModelChat />}
          {activeTab === "rag" && <RAGPlayground />}
          {activeTab === "chains" && <ChainBuilder />}
          {activeTab === "analytics" && <AnalyticsDashboard />}
        </div>
      </div>
    </div>
  );
}
