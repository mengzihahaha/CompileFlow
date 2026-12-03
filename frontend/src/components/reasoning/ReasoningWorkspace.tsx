import { useReasoningRun } from "../../hooks/useReasoningRun";
import { toPlainText } from "../../lib/format";
import FormattedContent from "../../lib/FormattedContent";
import { ModelQuickSettings } from "../models/ModelSettings";
import StudyAttachments from "./StudyAttachments";
import type { ReasoningStepKind } from "../../types";
import "./ReasoningWorkspace.css";

const STEP_LABELS: Record<ReasoningStepKind, string> = {
  interpret: "理解",
  recall_rule: "规则",
  derive: "推导",
  calculate: "计算",
  verify: "验证",
  conclude: "结论",
};

const MODULE_LABELS: Record<string, string> = {
  lexing: "词法分析",
  syntax_ast: "语法与 AST",
  dependency: "数据依赖",
  riscv: "RISC-V 指令",
  pipeline: "五级流水线",
  rvv: "RVV 向量化",
};

const SOURCE_LABELS = {
  corpus: "知识库片段", attachment_text: "附件提取文字",
  attachment_image: "原始页面图片", attachment_recognition: "视觉模型转写（需核对）",
};

export default function ReasoningWorkspace({ onOpenModels }: { onOpenModels: () => void }) {
  const state = useReasoningRun();
  const activeStep = state.run?.steps[state.cursor] ?? null;

  return (
    <main className="reasoning-workspace">
      <aside className="question-panel">
        <div className="eyebrow">LEARNFLOW / MATERIALS & REASONING</div>
        <h2>带着资料与问题，一步一步学明白</h2>
        <p className="panel-intro">
          选择课程题目，或上传课件、笔记和截图。你选择的模型负责讲解，资料与工具提供可回查的依据。
        </p>

        <label className="field-label" htmlFor="question-picker">课程题目</label>
        <select
          id="question-picker"
          className="question-picker"
          value={state.questionId ?? ""}
          onChange={(event) => state.selectQuestion(event.target.value)}
          disabled={state.isLoading || state.isPreparing}
        >
          <option value="">自定义问题</option>
          {state.questions.map((item) => (
            <option key={item.id} value={item.id}>
              {MODULE_LABELS[item.module] || item.module} · {item.title}
            </option>
          ))}
        </select>

        <label className="field-label" htmlFor="question">学习问题</label>
        <textarea
          id="question"
          className="question-input"
          value={state.question}
          onChange={(event) => state.setQuestion(event.target.value)}
          disabled={state.isLoading}
        />

        <label className="field-label learner-label" htmlFor="learner-answer">你的初步答案（可选）</label>
        <textarea
          id="learner-answer"
          className="learner-input"
          value={state.learnerAnswer}
          placeholder="先写下你的理解。题库题按规则反馈；附件问题用于帮助模型针对性解释。"
          onChange={(event) => state.setLearnerAnswer(event.target.value)}
          disabled={state.isLoading}
        />

        <StudyAttachments items={state.attachments} disabled={state.isLoading} busy={state.isPreparing}
          onBusy={state.setIsPreparing} onAdd={state.addAttachments} onRemove={state.removeAttachment} />

        <div className="strategy-grid" aria-label="推理策略">
          <button
            className={state.strategy === "direct" ? "strategy-card selected" : "strategy-card"}
            onClick={() => state.setStrategy("direct")}
            disabled={state.isLoading}
          >
            <strong>Direct</strong>
            <span>低成本直接回答</span>
          </button>
          <button
            className={state.strategy === "structured" ? "strategy-card selected" : "strategy-card"}
            onClick={() => state.setStrategy("structured")}
            disabled={state.isLoading}
          >
            <strong>Structured</strong>
            <span>结构化教学步骤</span>
          </button>
          <button
            className={state.strategy === "rag_structured" ? "strategy-card selected" : "strategy-card"}
            onClick={() => state.setStrategy("rag_structured")}
            disabled={state.isLoading}
          >
            <strong>RAG</strong>
            <span>检索增强与引用</span>
          </button>
        </div>

        {state.strategy === "rag_structured" && (
          <p className="rag-scope-note">
            {state.attachments.length > 0
              ? "本次 RAG 以学习附件为资料范围，不混入全局课程语料。"
              : state.questionId
              ? "RAG 会在本题所属模块的知识片段中检索。"
              : "RAG 会在整个语料库中检索，包括你上传的知识片段。"}
          </p>
        )}

        <label className="thinking-toggle">
          <input
            type="checkbox"
            checked={state.thinking}
            onChange={(event) => state.setThinking(event.target.checked)}
            disabled={state.strategy === "direct" || state.isLoading || !state.modelSettings.mainCapabilities.thinking}
          />
          <span>{state.modelSettings.mainCapabilities.thinking ? "启用模型支持的增强推理" : "此模型使用默认推理方式"}</span>
        </label>

        <ModelQuickSettings onOpen={onOpenModels} disabled={state.isLoading || state.isPreparing} />

        <div className="action-row">
          <button className="primary-action" onClick={state.execute} disabled={state.isLoading || state.isPreparing}>
            {state.isPreparing ? "读取附件中…" : state.isLoading ? "正在分析..." : "开始分析"}
          </button>
          <button className="secondary-action" onClick={state.reset} disabled={state.isLoading}>
            清空结果
          </button>
        </div>

        {state.error && <div className="run-error">{state.error}</div>}
      </aside>

      <section className="reasoning-stage">
        {!state.run ? (
          <div className="empty-stage">
            <div className="empty-mark">RF</div>
            <h3>ReasoningFlow 等待运行</h3>
            <p>提交问题后，这里会展示可回放的教学步骤和最终结论。</p>
          </div>
        ) : (
          <>
            <div className="run-heading">
              <div>
                <div className="eyebrow">RUN {state.run.id.slice(-8).toUpperCase()}</div>
                <h2>推理轨迹</h2>
              </div>
              <div className="run-metrics">
                <span>{state.run.model}</span>
                <span>{state.run.duration_ms} ms</span>
                <span>{state.run.usage.total_tokens} tokens</span>
                <span>{state.runHistory.length} collected runs</span>
              </div>
            </div>

            {((state.run.attachments?.length ?? 0) > 0 || (state.run.notices?.length ?? 0) > 0) && (
              <section className="material-result">
                <h3>本次资料怎样被读取</h3>
                {state.run.attachments?.map((item, index) => <div key={index}>
                  <p><strong>{item.name}</strong> · {item.processing}</p>
                  <ul>{item.notes.map((note, i) => <li key={i}>{note}</li>)}</ul>
                </div>)}
                {state.run.notices?.map((notice, i) => <p key={i}>{notice}</p>)}
              </section>
            )}
            {(state.run.model_calls?.length ?? 0) > 0 && (
              <details className="material-result">
                <summary>模型调用与用量（总计 {state.run.usage.total_tokens} tokens）</summary>
                {state.run.model_calls?.map((call, i) => <p key={i}>
                  {call.role === "recognition" ? "资料识别" : call.role === "format_repair" ? "格式修复" : "教学讲解"}
                  {call.material ? ` · ${call.material}` : ""} · {call.provider} / {call.model} · {call.usage.total_tokens} tokens
                </p>)}
              </details>
            )}

            {state.canCompare && (
              <div className="comparison-bar">
                <span>已收集多个运行，可比较策略的正确性、延迟和 Token 成本。</span>
                <button onClick={state.compareRuns}>生成对比报告</button>
              </div>
            )}

            {state.evaluation && (
              <section className="evaluation-table">
                <div className="eyebrow">STRATEGY EVALUATION</div>
                <div className="evaluation-grid evaluation-head">
                  <span>策略</span><span>得分</span><span>Token</span><span>延迟</span><span>引用覆盖</span>
                </div>
                {state.evaluation.strategies.map((metric) => (
                  <div className="evaluation-grid" key={metric.strategy}>
                    <strong>{metric.strategy}</strong>
                    <span>{(metric.average_score * 100).toFixed(0)}%</span>
                    <span>{metric.average_tokens.toFixed(0)}</span>
                    <span>{metric.average_latency_ms.toFixed(0)} ms</span>
                    <span>{(metric.citation_coverage * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </section>
            )}

            <div className="step-rail">
              {state.run.steps.map((step, index) => (
                <button
                  key={step.id}
                  className={`step-node ${index === state.cursor ? "active" : ""} ${index < state.cursor ? "visited" : ""}`}
                  onClick={() => state.setCursor(index)}
                >
                  <span className="step-index">{String(index + 1).padStart(2, "0")}</span>
                  <span className="step-kind">{STEP_LABELS[step.kind]}</span>
                  <strong>{step.title}</strong>
                </button>
              ))}
            </div>

            {activeStep && (
              <article className={`step-inspector ${activeStep.status}`}>
                <div className="step-inspector-meta">
                  <span>{STEP_LABELS[activeStep.kind]}</span>
                  <span>{activeStep.status === "valid" ? "可用" : "待验证"}</span>
                </div>
                <h3>{activeStep.title}</h3>
                <FormattedContent text={activeStep.explanation} />
                {activeStep.citation_ids.length > 0 && (
                  <div className="step-citations">
                    {activeStep.citation_ids.map((id) => <a key={id} href={`#${id}`}>{id}</a>)}
                  </div>
                )}
              </article>
            )}

            <div className="playback-controls">
              <button onClick={() => state.setCursor(0)} aria-label="跳到第一步">|&lt;</button>
              <button onClick={() => state.setCursor(state.cursor - 1)} aria-label="上一步">&lt;</button>
              <button
                className="play-button"
                onClick={() => state.setIsPlaying(!state.isPlaying)}
                disabled={state.run.steps.length < 2}
              >
                {state.isPlaying ? "暂停" : "播放"}
              </button>
              <button onClick={() => state.setCursor(state.cursor + 1)} aria-label="下一步">&gt;</button>
              <button onClick={() => state.setCursor(state.run!.steps.length - 1)} aria-label="跳到最后一步">&gt;|</button>
              <span className="playback-count">{state.cursor + 1} / {state.run.steps.length}</span>
              <label>
                <span>速度</span>
                <input
                  type="range"
                  min="300"
                  max="1800"
                  step="100"
                  value={state.speed}
                  onChange={(event) => state.setSpeed(Number(event.target.value))}
                />
              </label>
            </div>

            <article className="answer-card">
              <div className="eyebrow">FINAL ANSWER</div>
              <FormattedContent text={state.run.answer} />
              {state.run.has_private_reasoning && (
                <small>本次模型启用了内部推理；界面仅展示结构化、可审计的教学解释。</small>
              )}
            </article>

            <div className="evidence-grid">
              <section className="evidence-card">
                <div className="eyebrow">VERIFICATION</div>
                {state.run.verification ? (
                  <>
                    <strong className={`verdict ${state.run.verification.status}`}>
                      模型答案：{state.run.verification.status}
                    </strong>
                    <p>{toPlainText(state.run.verification.explanation)}</p>
                  </>
                ) : <p>自定义问题暂无确定性验证器。</p>}
                {state.run.learner_verification && (
                  <>
                    <strong className={`verdict ${state.run.learner_verification.status}`}>
                      你的答案：{state.run.learner_verification.status}
                    </strong>
                    <p>{toPlainText(state.run.learner_verification.explanation)}</p>
                    {state.run.learner_diagnosis?.correction && (
                      <small>{toPlainText(state.run.learner_diagnosis.correction)}</small>
                    )}
                  </>
                )}
              </section>

              <section className="evidence-card">
                <div className="eyebrow">DIAGNOSIS</div>
                <p>{toPlainText(state.run.diagnosis?.explanation || "没有发现需要修正的公开步骤。")}</p>
                {state.run.diagnosis?.correction && <small>{toPlainText(state.run.diagnosis.correction)}</small>}
                {state.questionId && (
                  <button
                    className="hint-button"
                    onClick={state.requestHint}
                    disabled={(state.hint?.level ?? 0) >= 3 || state.isHintLoading}
                  >
                    {state.isHintLoading ? "加载提示..." : state.hint ? `继续提示（${state.hint.level}/3）` : "给我一个提示"}
                  </button>
                )}
                {state.hint && <div className="hint-box">提示 {state.hint.level}：{toPlainText(state.hint.content)}</div>}
              </section>
            </div>

            {state.run.citations.length > 0 && (
              <section className="citation-list">
                <div className="eyebrow">MATERIALS & RETRIEVAL</div>
                {state.run.citations.map((citation) => (
                  <article key={citation.id} id={citation.id}>
                    <div><strong>{citation.locator}</strong><span>{citation.source}</span></div>
                    <small className="source-kind">{SOURCE_LABELS[citation.origin ?? "corpus"]}</small>
                    <FormattedContent text={citation.quote} />
                  </article>
                ))}
              </section>
            )}
          </>
        )}
      </section>
    </main>
  );
}
