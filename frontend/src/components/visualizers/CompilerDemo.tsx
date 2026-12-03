import { useState } from "react";
import CodeEditor from "../editor/CodeEditor";
import SamplePicker from "../editor/SamplePicker";
import DependencyGraph from "./DependencyGraph";
import type { DependencyResult, Token } from "../../types";

type TokenCategory = "keyword" | "identifier" | "number" | "string" | "operator" | "delimiter" | "other";

const OPERATOR_KINDS = new Set([
  "PLUS", "MINUS", "STAR", "DIV", "MOD", "ASSIGN", "EQ", "NE", "LT", "GT", "LE", "GE",
  "AND", "OR", "NOT", "BIT_AND", "BIT_OR", "BIT_XOR", "BIT_NOT", "LSHIFT", "RSHIFT",
  "INCREMENT", "DECREMENT", "PLUS_ASSIGN", "MINUS_ASSIGN", "STAR_ASSIGN", "DIV_ASSIGN",
  "MOD_ASSIGN", "AND_ASSIGN", "OR_ASSIGN", "XOR_ASSIGN", "LSHIFT_ASSIGN", "RSHIFT_ASSIGN",
  "ARROW", "QUESTION",
]);

const DELIMITER_KINDS = new Set([
  "LPAREN", "RPAREN", "LBRACKET", "RBRACKET", "LBRACE", "RBRACE", "SEMICOLON", "COMMA", "DOT", "COLON", "HASH",
]);

const CATEGORY_META: Record<TokenCategory, { color: string; label: string }> = {
  keyword: { color: "#7c4dff", label: "关键字" },
  identifier: { color: "#1565c0", label: "标识符" },
  number: { color: "#e65100", label: "数字" },
  string: { color: "#2e7d32", label: "字符串" },
  operator: { color: "#c62828", label: "运算符" },
  delimiter: { color: "#00838f", label: "分隔符" },
  other: { color: "#607d8b", label: "其他" },
};

function categorize(kind: string): TokenCategory {
  if (kind === "KEYWORD") return "keyword";
  if (kind === "IDENTIFIER") return "identifier";
  if (kind === "INTEGER" || kind === "FLOAT") return "number";
  if (kind === "STRING" || kind === "CHAR_LITERAL") return "string";
  if (OPERATOR_KINDS.has(kind)) return "operator";
  if (DELIMITER_KINDS.has(kind)) return "delimiter";
  return "other";
}

const EDGE_META: Record<string, { color: string; label: string }> = {
  RAW: { color: "#e53935", label: "RAW 真依赖" },
  WAR: { color: "#fb8c00", label: "WAR 反依赖" },
  WAW: { color: "#8e24aa", label: "WAW 输出依赖" },
};

const DEFAULT_SOURCE = `for (int i = 1; i < 256; i++) {
    a[i] = a[i-1] + b[i];
}`;

export default function CompilerDemo() {
  const [source, setSource] = useState(DEFAULT_SOURCE);
  const [tokens, setTokens] = useState<Token[] | null>(null);
  const [result, setResult] = useState<DependencyResult | null>(null);
  const [loading, setLoading] = useState<"" | "lex" | "dep">("");
  const [error, setError] = useState<string | null>(null);

  async function runLex() {
    setLoading("lex");
    setError(null);
    try {
      const res = await fetch("/api/v1/analysis/lex", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      const body = (await res.json()) as { tokens?: Token[]; detail?: string };
      if (!res.ok) throw new Error(body.detail || `服务返回 ${res.status}`);
      setTokens(body.tokens ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "词法分析失败");
    } finally {
      setLoading("");
    }
  }

  async function runDependency() {
    setLoading("dep");
    setError(null);
    try {
      const res = await fetch("/api/v1/analysis/dependency", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      const body = (await res.json()) as DependencyResult & { detail?: string };
      if (!res.ok) throw new Error(body.detail || `服务返回 ${res.status}`);
      setResult(body);
    } catch (e) {
      setError(e instanceof Error ? e.message : "依赖分析失败");
    } finally {
      setLoading("");
    }
  }

  return (
    <main style={{ padding: 20, display: "grid", gridTemplateColumns: "1fr 1.2fr", gap: 20, minHeight: "70vh" }}>
      <section style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <h3>编译可视化演示</h3>
        <p className="panel-intro" style={{ margin: 0 }}>
          用确定性工具观察循环中的依赖关系：词法器给出 token 流，依赖分析器给出读写实例与依赖边。
        </p>
        <SamplePicker onSelect={(code) => { setSource(code); setResult(null); setTokens(null); }} />
        <CodeEditor value={source} onChange={(value) => { setSource(value); setResult(null); setTokens(null); }} />
        <div style={{ display: "flex", gap: 10 }}>
          <button onClick={runLex} disabled={loading !== ""}>
            {loading === "lex" ? "分析中…" : "词法分析"}
          </button>
          <button onClick={runDependency} disabled={loading !== ""}>
            {loading === "dep" ? "分析中…" : "依赖分析"}
          </button>
        </div>
        {error && <p style={{ color: "#c62828", margin: 0 }}>{error}</p>}
      </section>

      <section style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {result && (
          <>
            <div
              style={{
                padding: "10px 14px",
                borderRadius: 6,
                background: result.parallelizable === true ? "#e8f5e9" : result.parallelizable === false ? "#fbe9e7" : "#eceff1",
                border: "1px solid",
                borderColor: result.parallelizable === true ? "#2e7d32" : result.parallelizable === false ? "#c62828" : "#90a4ae",
              }}
            >
              <strong>
                {result.parallelizable === true
                  ? "✓ 可并行化"
                  : result.parallelizable === false
                  ? "✗ 不可直接并行化"
                  : "⚠ 超出分析子集"}
              </strong>
              <div style={{ marginTop: 4 }}>{result.verdict}</div>
            </div>
            <DependencyGraph result={result} />
            {result.edges.length > 0 && (
              <div>
                <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginBottom: 6 }}>
                  {Object.entries(EDGE_META).map(([type, meta]) => (
                    <span key={type} style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 12 }}>
                      <span style={{ width: 10, height: 10, borderRadius: 2, background: meta.color }} />
                      {meta.label}
                    </span>
                  ))}
                </div>
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {result.edges.map((e, i) => (
                    <li key={i}>
                      <span style={{ color: EDGE_META[e.type]?.color }}>{e.type}</span> · {e.source} → {e.target} · 距离 {e.distance}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}

        {tokens && (
          <div>
            <strong>Token 流</strong>
            <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginTop: 8 }}>
              {(Object.keys(CATEGORY_META) as TokenCategory[])
                .filter((cat) => tokens.some((t) => categorize(t.kind) === cat))
                .map((cat) => (
                  <span key={cat} style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 12 }}>
                    <span style={{ width: 10, height: 10, borderRadius: 2, background: CATEGORY_META[cat].color }} />
                    {CATEGORY_META[cat].label}
                  </span>
                ))}
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 8 }}>
              {tokens.map((t, i) => {
                const meta = CATEGORY_META[categorize(t.kind)];
                return (
                  <span
                    key={i}
                    style={{
                      padding: "2px 8px",
                      borderRadius: 4,
                      background: `${meta.color}20`,
                      color: meta.color,
                      fontFamily: "monospace",
                      fontSize: 13,
                    }}
                    title={`${t.kind} (${t.line}:${t.col})`}
                  >
                    {t.value || "EOF"}
                  </span>
                );
              })}
            </div>
          </div>
        )}
      </section>
    </main>
  );
}
