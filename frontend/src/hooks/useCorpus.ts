import { useCallback, useEffect, useState } from "react";
import type {
  CorpusChunk, CorpusDocument, CorpusFile, CorpusImportResult, CorpusSnapshot,
  ImportedFile, ImportGroupInput, ImportPreview,
} from "../types";

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "请求失败，请稍后重试";
}

function authHeaders(withBody: boolean) {
  const headers: Record<string, string> = {};
  if (withBody) headers["Content-Type"] = "application/json";
  return headers;
}

export function useCorpus() {
  const [documents, setDocuments] = useState<CorpusDocument[]>([]);
  const [chunks, setChunks] = useState<CorpusChunk[]>([]);
  const [files, setFiles] = useState<CorpusFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  function clearNotice() {
    setNotice(null);
  }

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/api/v1/corpus");
      if (!response.ok) throw new Error(`加载语料失败：${response.status}`);
      const data = (await response.json()) as CorpusSnapshot;
      setDocuments(data.documents);
      setChunks(data.chunks);
      setFiles(data.files ?? []);
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function mutate(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await refresh();
    } catch (actionError) {
      setError(getErrorMessage(actionError));
      throw actionError;
    } finally {
      setBusy(false);
    }
  }

  async function addDocument(input: { id: string; title: string; description: string }) {
    await mutate(async () => {
      const response = await fetch("/api/v1/corpus/documents", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify(input),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `新增主题失败：${response.status}`);
    });
    setNotice(`已新增主题「${input.title || input.id}」`);
  }

  async function addChunk(input: { source_id: string; locator: string; text: string; id?: string }) {
    await mutate(async () => {
      const response = await fetch("/api/v1/corpus/chunks", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify(input),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `新增片段失败：${response.status}`);
    });
    setNotice(`已新增片段「${input.locator}」`);
  }

  async function removeChunk(id: string) {
    await mutate(async () => {
      const response = await fetch(`/api/v1/corpus/chunks/${encodeURIComponent(id)}`, {
        method: "DELETE",
        headers: authHeaders(false),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `删除片段失败：${response.status}`);
    });
    setNotice("已删除片段");
  }

  async function removeDocument(id: string) {
    await mutate(async () => {
      const response = await fetch(`/api/v1/corpus/documents/${encodeURIComponent(id)}`, {
        method: "DELETE",
        headers: authHeaders(false),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `删除主题失败：${response.status}`);
    });
    setNotice("已删除主题及其片段");
  }

  async function removeFile(id: string) {
    await mutate(async () => {
      const response = await fetch(`/api/v1/corpus/files/${encodeURIComponent(id)}`, {
        method: "DELETE",
        headers: authHeaders(false),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `删除文件失败：${response.status}`);
    });
    setNotice("已删除该文件及其片段");
  }

  const previewImport = useCallback(async (groups: ImportGroupInput[]): Promise<ImportPreview> => {
    const response = await fetch("/api/v1/corpus/import/preview", {
      method: "POST",
      headers: authHeaders(true),
      body: JSON.stringify({ groups }),
    });
    const body = await response.json().catch(() => null);
    if (!response.ok) throw new Error(body?.detail || `预览失败：${response.status}`);
    return body as ImportPreview;
  }, []);

  async function commitImport(groups: ImportGroupInput[], previewToken: string, onConflict: "skip" | "replace" = "skip"): Promise<ImportPreview> {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/v1/corpus/import/commit", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ groups, on_conflict: onConflict, preview_token: previewToken }),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `导入失败：${response.status}`);
      const result = body as ImportPreview;
      await refresh();
      const counts = result.counts;
      const parts: string[] = [];
      if (counts?.added) parts.push(`新增 ${counts.added} 个文件`);
      if (counts?.updated) parts.push(`更新 ${counts.updated} 个`);
      if (counts?.unchanged) parts.push(`未变化 ${counts.unchanged} 个`);
      if (counts?.conflict) parts.push(`跳过 ${counts.conflict} 个冲突`);
      if (counts?.needs_recognition) parts.push(`待识别 ${counts.needs_recognition} 个`);
      setNotice(parts.length ? `导入完成：${parts.join("，")}` : "没有可导入的内容");
      return result;
    } catch (commitError) {
      setError(getErrorMessage(commitError));
      throw commitError;
    } finally {
      setBusy(false);
    }
  }

  async function importFiles(input: { source_id?: string; title?: string; files: ImportedFile[] }): Promise<CorpusImportResult> {
    let result: CorpusImportResult = { source_id: "", imported: 0, skipped: [], chunk_ids: [] };
    await mutate(async () => {
      const response = await fetch("/api/v1/corpus/import", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify(input),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `导入失败：${response.status}`);
      result = body as CorpusImportResult;
    });
    setNotice(
      `已导入 ${result.imported} 个片段` +
      (result.skipped.length ? `，跳过 ${result.skipped.length} 个空文件` : "")
    );
    return result;
  }

  return {
    documents,
    chunks,
    files,
    loading,
    error,
    busy,
    notice,
    clearNotice,
    refresh,
    addDocument,
    addChunk,
    removeChunk,
    removeDocument,
    removeFile,
    importFiles,
    previewImport,
    commitImport,
  };
}
