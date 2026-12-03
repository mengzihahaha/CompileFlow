import { useEffect, useId, useRef, useState } from "react";
import { useModelSettings } from "../../hooks/useModelSettings";
import type { ModelConnection, ProviderKind } from "../../types";
import "./ModelSettings.css";

interface ConnectionFormProps {
  title: string;
  value: ModelConnection | null;
  onChange: (value: ModelConnection | null) => void;
}

function ConnectionForm({ title, value, onChange }: ConnectionFormProps) {
  const settings = useModelSettings();
  const selected = settings.effective(value);
  const caps = settings.capabilities(value);
  const preset = settings.catalog?.providers.find((p) => p.id === selected.provider);
  const [remoteModels, setRemoteModels] = useState<string[]>([]);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const id = useId();

  useEffect(() => {
    requestRef.current?.abort();
    setBusy(""); setNotice(null); setError(null); setRemoteModels([]);
    return () => requestRef.current?.abort();
  }, [value]);

  async function runOperation(operation: "test" | "list") {
    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setBusy(operation); setNotice(null); setError(null);
    try {
      const response = await fetch(`/api/v1/models/${operation}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ connection: value }), signal: controller.signal,
      });
      const body = await response.json() as { detail?: string; model?: string; latency_ms?: number; notice?: string; models?: string[] };
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : `服务返回 ${response.status}`);
      if (controller.signal.aborted) return;
      if (operation === "list") {
        setRemoteModels(body.models ?? []);
        setNotice(`已获取 ${body.models?.length ?? 0} 个模型，可在模型名称输入框中选择。模型列表不提供完整能力信息。`);
      } else {
        setNotice(`连接成功：${body.model}，${body.latency_ms} ms。${body.notice ?? ""}`);
      }
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "连接失败");
    } finally {
      if (requestRef.current === controller && !controller.signal.aborted) setBusy("");
    }
  }

  const options = [...new Set([...(preset?.models.map((m) => m.id) ?? []), ...remoteModels])];
  return (
    <section className="model-card">
      <h3>{title}</h3>
      <label htmlFor={`${id}-provider`}>服务商 / 协议</label>
      <select id={`${id}-provider`} value={value?.provider ?? "default"} onChange={(event) => {
        onChange(event.target.value === "default" ? null : settings.preset(event.target.value as ProviderKind));
      }}>
        <option value="default">使用部署默认（{settings.catalog?.default.provider ?? "加载中"}）</option>
        {settings.catalog?.providers.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
      </select>

      <label htmlFor={`${id}-model`}>模型名称</label>
      <input id={`${id}-model`} list={`${id}-models`} value={selected.model} placeholder="可从列表选，也可填写账户中可用的模型 ID"
        onChange={(event) => onChange({ ...selected, model: event.target.value, capabilities: null })} />
      <datalist id={`${id}-models`}>{options.map((name) => <option key={name} value={name} />)}</datalist>

      {selected.provider !== "mock" && <>
        <label htmlFor={`${id}-key`}>API Key</label>
        <input id={`${id}-key`} type="password" autoComplete="off" spellCheck={false} value={selected.api_key ?? ""}
          placeholder={selected.provider === "ollama" ? "本地 Ollama 通常留空" : "填写所选服务商的 Key"}
          onChange={(event) => onChange({ ...selected, api_key: event.target.value })} />
      </>}
      <p className="model-help">每个连接只填一把模型 Key。保存在当前标签页会话中；切换服务商会清空该连接的 Key。</p>
      <div className="model-badges">
        <span>文字讲解</span><span>{caps.image_input ? "支持图片输入" : "文字输入"}</span>
        <span>{caps.structured_output === "prompt" ? "提示词约束 JSON" : caps.structured_output === "json_schema" ? "JSON Schema" : "JSON 模式"}</span>
        <span>{caps.thinking ? "可调推理" : "默认推理方式"}</span>
      </div>

      <details className="model-advanced">
        <summary>高级设置：接口地址与模型能力</summary>
        <label htmlFor={`${id}-url`}>Base URL（不含 /chat/completions 或 /messages）</label>
        <input id={`${id}-url`} value={selected.base_url ?? preset?.base_url ?? ""} placeholder="https://your-service.example/v1"
          onChange={(event) => onChange({ ...selected, base_url: event.target.value })} />
        <p className="model-help">千问新版 Key（sk- 长格式）需用业务空间专属域名：到百炼控制台复制「API Host」，形如 https://llm-xxx.cn-beijing.maas.aliyuncs.com/compatible-mode/v1。老版短 Key 才用 https://dashscope.aliyuncs.com/compatible-mode/v1。Ollama 地址是后端能访问的地址。</p>
        <label className="model-checkbox">
          <input type="checkbox" checked={caps.image_input} onChange={(event) => onChange({
            ...selected, capabilities: { ...caps, image_input: event.target.checked },
          })} />此模型支持图片输入
        </label>
        <label className="model-checkbox">
          <input type="checkbox" checked={caps.thinking} onChange={(event) => onChange({
            ...selected, capabilities: { ...caps, thinking: event.target.checked },
          })} />此模型支持当前服务商适配的推理参数
        </label>
        <label htmlFor={`${id}-json`}>结构化输出能力</label>
        <select id={`${id}-json`} value={caps.structured_output} onChange={(event) => onChange({
          ...selected, capabilities: { ...caps, structured_output: event.target.value as typeof caps.structured_output },
        })}>
          <option value="prompt">仅提示词约束（兼容性优先）</option>
          <option value="json_object">原生 JSON 对象</option>
          <option value="json_schema">原生 JSON Schema</option>
        </select>
        <p className="model-help">能力按具体模型配置，不能只看厂商。未知模型默认按文字、提示词约束处理；请按其官方文档调整。设置更强能力不会让模型自动获得该能力。</p>
        <button type="button" onClick={() => onChange({ ...selected, capabilities: null })}>恢复该模型的预设能力</button>
      </details>

      <div className="model-action-row">
        <button type="button" disabled={!!busy} onClick={() => runOperation("test")}>{busy === "test" ? "测试中…" : "测试文字连接"}</button>
        <button type="button" disabled={!!busy} onClick={() => runOperation("list")}>{busy === "list" ? "获取中…" : "获取账户模型列表"}</button>
      </div>
      <p className="model-help">连接测试会产生少量模型用量；它验证文字可用性，不验证看图与结构化输出。部分服务商不提供模型列表，可直接填写模型 ID。</p>
      {notice && <p className="model-notice" role="status">{notice}</p>}
      {error && <p className="model-error" role="alert">{error}</p>}
    </section>
  );
}

export function ModelQuickSettings({ onOpen, disabled }: { onOpen: () => void; disabled: boolean }) {
  const settings = useModelSettings();
  return (
    <section className="model-quick" aria-label="当前主讲模型">
      <div className="model-quick-heading"><strong>主讲模型</strong><button type="button" onClick={onOpen} disabled={disabled}>模型设置</button></div>
      <p className="model-help">
        {settings.mainLabel} · {settings.mainCapabilities.image_input ? "可看图" : "文字模型"}
      </p>
      <p className="model-help">在「模型设置」页选择服务商、填写模型与 API Key。</p>
      {settings.readerEnabled && <p className="model-help">已启用独立资料识别模型，读图将使用该连接并单独产生用量。</p>}
      {settings.error && <p className="model-error">{settings.error}</p>}
    </section>
  );
}

export default function ModelSettings() {
  const settings = useModelSettings();
  return (
    <main className="model-settings-page">
      <header>
        <div className="eyebrow">MODEL CONNECTIONS</div>
        <h2>选你习惯的模型来讲，按材料需要决定谁来读图</h2>
        <p>先配主讲模型即可开始。主讲模型只有文字能力、又需要读扫描件或截图时，再启用资料识别模型。PDF 文字提取由平台完成。</p>
        {settings.error && <p className="model-error" role="alert">{settings.error}</p>}
      </header>
      <div className="model-settings-grid">
        <ConnectionForm title="主讲模型" value={settings.main} onChange={settings.setMain} />
        <div>
          <section className="model-card">
            <h3>可选：资料识别模型</h3>
            <p className="model-help">主讲模型本身能看图时直接使用它；否则先用这里的视觉模型转写，再交给主讲模型。每页识别都会计入总 Token，用量在结果中列出。</p>
            <label className="model-checkbox">
              <input type="checkbox" checked={settings.readerEnabled} onChange={(event) => settings.setReaderEnabled(event.target.checked)} />
              主讲模型不能看图时，使用独立资料识别模型
            </label>
            {settings.readerEnabled && !settings.readerCapabilities.image_input && <p className="model-error">当前识别连接尚未声明支持图片，请在下面选择视觉模型或配置正确能力。</p>}
          </section>
          {settings.readerEnabled && <ConnectionForm title="资料识别连接" value={settings.reader} onChange={settings.setReader} />}
          <section className="model-card model-boundary">
            <h3>这版能做什么</h3>
            <p>接入文字与视觉模型，提取 PDF 文字，读取选定页面图片。模型能力标记来自预设或你的配置。</p>
            <p>当前学习结果仍在生成完成后整体返回；接口的流式、工具调用能力标记，不代表本页面已启用这些工作流。</p>
            <button type="button" onClick={settings.clearKeys}>清除本会话填写的模型 Key</button>
          </section>
        </div>
      </div>
    </main>
  );
}
