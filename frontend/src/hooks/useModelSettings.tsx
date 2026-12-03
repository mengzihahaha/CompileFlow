import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { ModelCapabilities, ModelCatalog, ModelConnection, ProviderKind } from "../types";

const STORAGE_KEY = "learnflow-model-settings-v1";
export const CONSERVATIVE_CAPABILITIES: ModelCapabilities = {
  image_input: false, structured_output: "prompt", thinking: false,
  streaming: false, tool_calling: false, context_window: null,
};

interface StoredSettings {
  main: ModelConnection | null;
  reader: ModelConnection | null;
  readerEnabled: boolean;
}

function initialSettings(): StoredSettings {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as StoredSettings;
      if (typeof parsed === "object" && parsed !== null && "main" in parsed) return parsed;
    }
    const legacy = sessionStorage.getItem("learnflow-deepseek-key");
    if (legacy) return { main: { provider: "deepseek", model: "", api_key: legacy }, reader: null, readerEnabled: false };
  } catch { /* A cleared/full browser store must not prevent studying. */ }
  return { main: null, reader: null, readerEnabled: false };
}

interface ModelSettingsState {
  main: ModelConnection | null;
  reader: ModelConnection | null;
  readerEnabled: boolean;
  catalog: ModelCatalog | null;
  error: string | null;
  mainCapabilities: ModelCapabilities;
  readerCapabilities: ModelCapabilities;
  mainLabel: string;
  setMain: (value: ModelConnection | null) => void;
  setReader: (value: ModelConnection | null) => void;
  setReaderEnabled: (enabled: boolean) => void;
  preset: (provider: ProviderKind) => ModelConnection;
  effective: (value: ModelConnection | null) => ModelConnection;
  capabilities: (value: ModelConnection | null) => ModelCapabilities;
  clearKeys: () => void;
}

const SettingsContext = createContext<ModelSettingsState | null>(null);

export function ModelSettingsProvider({ children }: { children: ReactNode }) {
  const [stored, setStored] = useState<StoredSettings>(initialSettings);
  const [catalog, setCatalog] = useState<ModelCatalog | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/models/catalog", { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("模型目录加载失败，请检查后端是否已更新。模型设置可在刷新后重试。");
        return response.json() as Promise<ModelCatalog>;
      }).then(setCatalog)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "模型目录加载失败");
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
      sessionStorage.removeItem("learnflow-deepseek-key");
    } catch {
      setError("浏览器未允许会话存储，模型设置仍可用于本次页面，刷新后需重新填写。");
    }
  }, [stored]);

  function preset(provider: ProviderKind): ModelConnection {
    const item = catalog?.providers.find((p) => p.id === provider);
    return { provider, model: item?.default_model ?? "", base_url: item?.base_url ?? "", api_key: "" };
  }

  function effective(value: ModelConnection | null): ModelConnection {
    return value ?? {
      provider: catalog?.default.provider ?? "deepseek",
      model: catalog?.default.model ?? "",
      base_url: catalog?.default.base_url,
    };
  }

  function capabilities(value: ModelConnection | null): ModelCapabilities {
    if (value?.capabilities) return value.capabilities;
    if (value === null && catalog?.default.capabilities) return catalog.default.capabilities;
    const selected = effective(value);
    const provider = catalog?.providers.find((p) => p.id === selected.provider);
    const model = selected.model || provider?.default_model;
    return provider?.models.find((m) => m.id === model)?.capabilities ?? CONSERVATIVE_CAPABILITIES;
  }

  const mainCapabilities = capabilities(stored.main);
  const readerCapabilities = capabilities(stored.reader);
  const selectedMain = effective(stored.main);
  const mainLabel = `${catalog?.providers.find((p) => p.id === selectedMain.provider)?.label ?? selectedMain.provider} · ${selectedMain.model || "默认模型"}`;
  const value = useMemo(() => ({
    ...stored, catalog, error, mainCapabilities, readerCapabilities, mainLabel,
    setMain: (main: ModelConnection | null) => setStored((prev) => ({ ...prev, main })),
    setReader: (reader: ModelConnection | null) => setStored((prev) => ({ ...prev, reader })),
    setReaderEnabled: (readerEnabled: boolean) => setStored((prev) => ({ ...prev, readerEnabled })),
    preset, effective, capabilities,
    clearKeys: () => setStored((prev) => ({
      ...prev, main: prev.main ? { ...prev.main, api_key: "" } : null,
      reader: prev.reader ? { ...prev.reader, api_key: "" } : null,
    })),
  }), [stored, catalog, error, mainLabel]); // Functions intentionally follow the latest catalog/settings.

  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useModelSettings() {
  const context = useContext(SettingsContext);
  if (!context) throw new Error("ModelSettingsProvider is required");
  return context;
}
