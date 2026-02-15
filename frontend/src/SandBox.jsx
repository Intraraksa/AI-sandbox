import { useState, useEffect, useRef, useCallback } from "react";
import "./styles.css";

// ============================================================
// OPEN ARENA CLONE — TR Labs-Inspired AI Playground
// Features: Multi-model Chat | RAG | Chain Builder | Analytics
// ============================================================

// --- Dynamic colors only (used in inline style computations) ---
const colors = {
  accent: "#3b82f6",
  success: "#10b981",
  warning: "#f59e0b",
  error: "#ef4444",
  purple: "#8b5cf6",
  cyan: "#06b6d4",
  orange: "#f97316",
  textDim: "#64748b",
};

const models = [
  { id: "gpt-4o", name: "GPT-4o", provider: "OpenAI", color: "#10b981", icon: "⬡" },
  { id: "claude-sonnet", name: "Claude Sonnet", provider: "Anthropic", color: "#d97706", icon: "◈" },
  { id: "gemini-pro", name: "Gemini Pro", provider: "Google", color: "#3b82f6", icon: "◆" },
  { id: "llama-3", name: "Llama 3", provider: "Meta", color: "#8b5cf6", icon: "◎" },
];

// --- Reusable Components ---
const Icon = ({ children, size = 16 }) => (
  <span className="oa__icon" style={{ fontSize: size }}>
    {children}
  </span>
);

const Badge = ({ children, color = colors.accent, small = false }) => (
  <span
    className={`oa__badge ${small ? "oa__badge--small" : "oa__badge--normal"}`}
    style={{ background: `${color}20`, color }}
  >
    {children}
  </span>
);

const Button = ({ children, onClick, variant = "primary", style: s = {}, disabled = false }) => (
  <button
    className={`btn btn--${variant}`}
    onClick={disabled ? undefined : onClick}
    disabled={disabled}
    style={s}
  >
    {children}
  </button>
);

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
      className="oa__textarea"
      value={value}
      onChange={onChange}
      onKeyDown={onKeyDown}
      placeholder={placeholder}
      rows={rows}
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
    <div className="chat">
      {/* Model Selector */}
      <div className="chat__model-selector">
        {models.map((m) => {
          const active = selectedModels.includes(m.id);
          return (
            <button
              key={m.id}
              onClick={() => toggleModel(m.id)}
              className="chat__model-btn"
              style={{
                background: active ? `${m.color}18` : "var(--bg-card)",
                border: `1.5px solid ${active ? m.color : "var(--border)"}`,
                color: active ? m.color : "var(--text-muted)",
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
        className="chat__panels"
        style={{ gridTemplateColumns: `repeat(${Math.min(selectedModels.length, 3)}, 1fr)` }}
      >
        {selectedModels.map((modelId) => {
          const model = models.find((m) => m.id === modelId);
          const msgs = conversations[modelId] || [];
          return (
            <div key={modelId} className="chat__panel">
              {/* Panel Header */}
              <div className="chat__panel-header" style={{ background: `${model.color}08` }}>
                <span style={{ fontSize: 18, color: model.color }}>{model.icon}</span>
                <div>
                  <div className="chat__panel-name">{model.name}</div>
                  <div className="chat__panel-provider">{model.provider}</div>
                </div>
              </div>

              {/* Messages */}
              <div className="chat__messages">
                {msgs.length === 0 && (
                  <div className="chat__empty">Send a message to start...</div>
                )}
                {msgs.map((msg, i) => (
                  <div
                    key={i}
                    className="chat__msg"
                    style={{
                      background: msg.role === "user" ? `${colors.accent}12` : `${model.color}08`,
                      borderLeft: `3px solid ${msg.role === "user" ? colors.accent : model.color}`,
                    }}
                  >
                    <div className="chat__msg-header">
                      {msg.role === "user" ? "You" : model.name}
                      {msg.latency && (
                        <span className="chat__msg-meta">
                          {msg.latency}ms · {msg.tokens} tokens
                        </span>
                      )}
                    </div>
                    {msg.content}
                  </div>
                ))}
                {isLoading && (
                  <div className="chat__loading" style={{ color: model.color }}>
                    <span className="chat__loading-dot">● </span>
                    Generating...
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Input */}
      <div className="chat__input-row">
        <div className="chat__input-wrap">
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
    <div className="rag">
      {/* Left: Document Manager */}
      <div className="rag__sidebar">
        <div className="rag__sidebar-header">
          <div className="rag__sidebar-title">📁 Knowledge Base</div>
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
        <div className="rag__doc-list">
          {docs.map((doc) => (
            <div key={doc.id} className="rag__doc-item">
              <div className="rag__doc-name">{doc.name}</div>
              <div className="rag__doc-meta">
                <Badge small color={doc.status === "indexed" ? colors.success : colors.warning}>
                  {doc.status}
                </Badge>
                <span className="rag__doc-meta-text">
                  {doc.chunks} chunks · {doc.size}
                </span>
              </div>
            </div>
          ))}
        </div>

        {/* RAG Settings */}
        <div className="rag__settings">
          <div className="rag__settings-title">RETRIEVAL SETTINGS</div>
          <div className="rag__field">
            <label className="rag__label">Model</label>
            <select
              className="rag__select"
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
            >
              {models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="rag__label">Top-K: {topK}</label>
            <input
              className="rag__range"
              type="range"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
            />
          </div>
        </div>
      </div>

      {/* Right: Query & Results */}
      <div className="rag__main">
        {/* Query Input */}
        <div className="rag__query-row">
          <div className="rag__query-wrap">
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
          <div className="rag__results">
            {/* Answer */}
            <div className="rag__answer">
              <div className="rag__answer-header">
                <span style={{ fontSize: 16 }}>💡</span>
                <span className="rag__answer-title">Generated Answer</span>
                <Badge color={colors.success}>{results.metrics.totalTokens} tokens</Badge>
              </div>
              <p className="rag__answer-text">{results.answer}</p>
              <div className="rag__answer-metrics">
                <span>⚡ Retrieval: {results.metrics.retrievalTime}ms</span>
                <span>🧠 Generation: {results.metrics.generationTime}ms</span>
              </div>
            </div>

            {/* Sources */}
            <div className="rag__sources-title">
              📋 Retrieved Sources ({results.sources.length})
            </div>
            {results.sources.map((src, i) => (
              <div
                key={i}
                className="rag__source-card"
                style={{
                  borderLeft: `3px solid ${
                    src.score > 0.9 ? colors.success : src.score > 0.8 ? colors.warning : colors.textDim
                  }`,
                }}
              >
                <div className="rag__source-header">
                  <span className="rag__source-name">
                    {src.doc} → {src.chunk}
                  </span>
                  <Badge
                    small
                    color={src.score > 0.9 ? colors.success : src.score > 0.8 ? colors.warning : colors.textDim}
                  >
                    Score: {src.score.toFixed(2)}
                  </Badge>
                </div>
                <p className="rag__source-text">"{src.text}"</p>
              </div>
            ))}
          </div>
        )}

        {!results && (
          <div className="rag__empty">
            <span className="rag__empty-icon">🔍</span>
            <span className="rag__empty-title">Upload documents and ask questions</span>
            <span className="rag__empty-subtitle">RAG pipeline: Embed → Retrieve → Generate</span>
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
  { type: "prompt", label: "Prompt", icon: "💬", color: colors.accent, desc: "LLM prompt template" },
  { type: "llm", label: "LLM Call", icon: "🧠", color: colors.purple, desc: "Call AI model" },
  { type: "retriever", label: "Retriever", icon: "🔍", color: colors.cyan, desc: "Search knowledge base" },
  { type: "transform", label: "Transform", icon: "⚙️", color: colors.orange, desc: "Process data" },
  { type: "output", label: "Output", icon: "📤", color: colors.success, desc: "Final output" },
  { type: "condition", label: "Condition", icon: "🔀", color: colors.warning, desc: "If/else branch" },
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
    <div className="chain">
      {/* Node Palette */}
      <div className="chain__palette">
        <div className="chain__palette-title">Components</div>
        {nodeTypes.map((nt) => (
          <button
            key={nt.type}
            onClick={() => addNode(nt.type)}
            className="chain__palette-btn"
            style={{
              background: `${nt.color}10`,
              border: `1px solid ${nt.color}30`,
            }}
          >
            <span style={{ fontSize: 16 }}>{nt.icon}</span>
            <div>
              <div className="chain__palette-btn-label">{nt.label}</div>
              <div className="chain__palette-btn-desc">{nt.desc}</div>
            </div>
          </button>
        ))}
        <div className="chain__palette-actions">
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
        className="chain__canvas"
        onMouseMove={handleCanvasMouseMove}
        onMouseUp={() => setDragging(null)}
        onMouseLeave={() => setDragging(null)}
      >
        {/* Connection Lines (SVG) */}
        <svg className="chain__svg">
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
                  stroke={active ? colors.success : colors.textDim}
                  strokeWidth={active ? 2.5 : 1.5}
                  strokeDasharray={active ? "none" : "6 3"}
                  opacity={active ? 1 : 0.4}
                />
                {/* Arrow */}
                <circle cx={x2} cy={y2} r={3} fill={active ? colors.success : colors.textDim} opacity={active ? 1 : 0.4} />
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
              className="chain__node"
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
                left: node.x,
                top: node.y,
                background: active ? `${colors.success}20` : undefined,
                border: `2px solid ${active ? colors.success : selected ? nt.color : "var(--border)"}`,
                boxShadow: active
                  ? `0 0 16px ${colors.success}40`
                  : selected
                  ? `0 0 12px ${nt.color}30`
                  : "0 2px 8px rgba(0,0,0,0.3)",
              }}
            >
              <div className="chain__node-header">
                <span style={{ fontSize: 14 }}>{nt.icon}</span>
                <span className="chain__node-label">{nt.label}</span>
              </div>
              <div className="chain__node-config">
                {node.config?.model || node.config?.template?.slice(0, 20) || node.config?.source || node.config?.format || "Configure..."}
              </div>
              {active && <div className="chain__node-active-dot" />}
            </div>
          );
        })}

        {nodes.length === 0 && (
          <div className="chain__empty">
            <span className="chain__empty-icon">🔗</span>
            <span className="chain__empty-title">Click components to add nodes</span>
            <span className="chain__empty-subtitle">Drag to reposition · Click Run to execute</span>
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
    { label: "Monthly Active Users", value: "19,247", change: "+12.3%", icon: "👥", color: colors.accent },
    { label: "Total Queries", value: "847,293", change: "+28.7%", icon: "💬", color: colors.purple },
    { label: "Avg Response Time", value: "1.2s", change: "-18.4%", icon: "⚡", color: colors.success },
    { label: "Knowledge Base Docs", value: "2,847", change: "+6.2%", icon: "📄", color: colors.cyan },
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
    <div className="analytics">
      {/* Stats Row */}
      <div className="analytics__stats-row">
        {stats.map((stat, i) => (
          <div key={i} className="analytics__stat-card">
            <div className="analytics__stat-top">
              <div>
                <div className="analytics__stat-label">{stat.label}</div>
                <div className="analytics__stat-value">{stat.value}</div>
              </div>
              <span className="analytics__stat-icon">{stat.icon}</span>
            </div>
            <div
              className="analytics__stat-change"
              style={{ color: stat.change.startsWith("+") ? colors.success : colors.error }}
            >
              {stat.change} vs last month
            </div>
          </div>
        ))}
      </div>

      <div className="analytics__grid">
        {/* Weekly Activity Chart */}
        <div className="analytics__card">
          <div className="analytics__card-title">📊 Weekly Query Volume</div>
          <div className="analytics__chart">
            {weeklyData.map((d, i) => (
              <div key={i} className="analytics__chart-col">
                <span className="analytics__chart-label">{(d.queries / 1000).toFixed(1)}k</span>
                <div
                  className="analytics__chart-bar"
                  style={{ height: `${(d.queries / maxQueries) * 100}px` }}
                />
                <span className="analytics__chart-day">{d.day}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Model Usage */}
        <div className="analytics__card">
          <div className="analytics__card-title">🧠 Model Usage Distribution</div>
          {/* Stacked bar */}
          <div className="analytics__stacked-bar">
            {modelUsage.map((m, i) => (
              <div
                key={i}
                className="analytics__stacked-segment"
                style={{ width: `${m.pct}%`, background: m.color }}
              >
                {m.pct}%
              </div>
            ))}
          </div>
          <div className="analytics__model-list">
            {modelUsage.map((m, i) => (
              <div key={i} className="analytics__model-item">
                <div className="analytics__model-dot" style={{ background: m.color }} />
                <span className="analytics__model-name">{m.model}</span>
                <span className="analytics__model-queries">
                  {(m.queries / 1000).toFixed(0)}k queries
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="analytics__grid">
        {/* Top Use Cases */}
        <div className="analytics__card">
          <div className="analytics__card-title analytics__card-title--sm">🏆 Top Use Cases</div>
          {topUseCases.map((uc, i) => (
            <div key={i} className="analytics__usecase-item">
              <span className="analytics__usecase-rank">{i + 1}</span>
              <span className="analytics__usecase-name">{uc.name}</span>
              <span className="analytics__usecase-count">
                {(uc.count / 1000).toFixed(1)}k
              </span>
              <Badge small color={colors.success}>{uc.growth}</Badge>
            </div>
          ))}
        </div>

        {/* Department Adoption */}
        <div className="analytics__card">
          <div className="analytics__card-title analytics__card-title--sm">🏢 Department Adoption Rate</div>
          {departments.map((dept, i) => (
            <div key={i} className="analytics__dept">
              <div className="analytics__dept-header">
                <span className="analytics__dept-name">{dept.name}</span>
                <span className="analytics__dept-meta">
                  {dept.users.toLocaleString()} users · {dept.pct}%
                </span>
              </div>
              <div className="analytics__dept-bar-bg">
                <div
                  className="analytics__dept-bar-fill"
                  style={{
                    width: `${dept.pct}%`,
                    background: dept.pct > 80 ? colors.success : dept.pct > 70 ? colors.accent : colors.warning,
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

export default function SandBox() {
  const [activeTab, setActiveTab] = useState("chat");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  return (
    <div className="oa">
      {/* Sidebar */}
      <div className={`oa__sidebar ${sidebarCollapsed ? "oa__sidebar--collapsed" : ""}`}>
        {/* Logo */}
        <div className="oa__sidebar-logo" onClick={() => setSidebarCollapsed(!sidebarCollapsed)}>
          <div className="oa__logo-icon">◈</div>
          {!sidebarCollapsed && (
            <div>
              <div className="oa__logo-title">Open Arena</div>
              <div className="oa__logo-subtitle">AI Playground v1.0</div>
            </div>
          )}
        </div>

        {/* Nav Tabs */}
        <div className="oa__nav">
          {tabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`oa__nav-btn ${active ? "oa__nav-btn--active" : ""}`}
              >
                <span className="oa__nav-icon">{tab.icon}</span>
                {!sidebarCollapsed && (
                  <div>
                    <div>{tab.label}</div>
                    <div className="oa__nav-desc">{tab.desc}</div>
                  </div>
                )}
              </button>
            );
          })}
        </div>

        {/* User */}
        {!sidebarCollapsed && (
          <div className="oa__user">
            <div className="oa__user-avatar">NI</div>
            <div>
              <div className="oa__user-name">Nate Intraraksa</div>
              <div className="oa__user-role">AI Engineer</div>
            </div>
          </div>
        )}
      </div>

      {/* Main Content */}
      <div className="oa__main">
        {/* Header */}
        <div className="oa__header">
          <div>
            <h1 className="oa__header-title">
              {tabs.find((t) => t.id === activeTab)?.icon}{" "}
              {tabs.find((t) => t.id === activeTab)?.label}
            </h1>
            <p className="oa__header-desc">
              {tabs.find((t) => t.id === activeTab)?.desc}
            </p>
          </div>
          <div className="oa__header-badges">
            <Badge color={colors.success}>4 Models Connected</Badge>
            <Badge color={colors.cyan}>2 Knowledge Bases</Badge>
          </div>
        </div>

        {/* Content */}
        <div className="oa__content">
          {activeTab === "chat" && <MultiModelChat />}
          {activeTab === "rag" && <RAGPlayground />}
          {activeTab === "chains" && <ChainBuilder />}
          {activeTab === "analytics" && <AnalyticsDashboard />}
        </div>
      </div>
    </div>
  );
}
