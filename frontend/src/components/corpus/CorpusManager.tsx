import { useEffect, useState } from "react";
import { useCorpus } from "../../hooks/useCorpus";
import type { ImportedFile, ImportMode, ImportPreview } from "../../types";
import "./CorpusManager.css";

interface ImportState {
  mode: ImportMode;
  sourceId: string;
  title: string;
  description: string;
  files: ImportedFile[];
  preview: ImportPreview | null;
  onConflict: "skip" | "replace";
}

interface ConfirmDelete {
  kind: "document" | "chunk" | "file";
  id: string;
  label: string;
  count?: number;
}

const STATUS_LABEL: Record<string, string> = {
  added: "新增",
  updated: "更新",
  unchanged: "未变化",
  conflict: "冲突",
  empty: "空文件",
  needs_recognition: "待识别",
};

function relativePath(file: File): string {
  const raw = (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name;
  const parts = raw.replace(/\\/g, "/").split("/");
  return parts.length > 1 ? parts.slice(1).join("/") : file.name;
}

function mergeFiles(existing: ImportedFile[], incoming: ImportedFile[]): ImportedFile[] {
  const byPath = new Map<string, ImportedFile>();
  for (const file of [...existing, ...incoming]) {
    byPath.set(file.relative_path || file.name, file);
  }
  return Array.from(byPath.values());
}

export default function CorpusManager() {
  const corpus = useCorpus();
  const [docForm, setDocForm] = useState({ id: "", title: "", description: "" });
  const [chunkForm, setChunkForm] = useState({ source_id: "", id: "", locator: "", text: "" });
  const [importState, setImportState] = useState<ImportState>({
    mode: "new",
    sourceId: "",
    title: "",
    description: "",
    files: [],
    preview: null,
    onConflict: "skip",
  });
  const [importError, setImportError] = useState<string | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [previewTick, setPreviewTick] = useState(0);
  const [confirmDelete, setConfirmDelete] = useState<ConfirmDelete | null>(null);

  function patchImport(patch: Partial<ImportState>) {
    setImportState((prev) => ({ ...prev, ...patch, preview: null }));
    setImportError(null);
  }

  async function handleFolderSelect(event: React.ChangeEvent<HTMLInputElement>) {
    const fileList = event.target.files;
    if (!fileList || fileList.length === 0) return;
    const textFiles = Array.from(fileList).filter((file) => /\.(md|txt|markdown)$/i.test(file.name));
    const files = await Promise.all(
      textFiles.map(
        (file) =>
          new Promise<ImportedFile>((resolve) => {
            const reader = new FileReader();
            reader.onload = () => resolve({ name: file.name, text: String(reader.result ?? ""), relative_path: relativePath(file) });
            reader.onerror = () => resolve({ name: file.name, text: "", relative_path: relativePath(file) });
            reader.readAsText(file);
          })
      )
    );
    patchImport({ files: mergeFiles(importState.files, files) });
    event.target.value = "";
  }

  async function handlePdfSelect(event: React.ChangeEvent<HTMLInputElement>) {
    const fileList = event.target.files;
    if (!fileList || fileList.length === 0) return;
    setPreviewing(true);
    setImportError(null);
    try {
      const prepared: ImportedFile[] = [];
      for (const file of Array.from(fileList)) {
        const form = new FormData();
        form.append("file", file);
        const response = await fetch("/api/v1/materials/prepare", { method: "POST", body: form });
        const body = await response.json().catch(() => null);
        if (!response.ok) throw new Error(body?.detail || `PDF「${file.name}」解析失败：${response.status}`);
        const pages = (body.pages ?? []).map((page: { number: number; text: string }) => ({ number: page.number, text: page.text ?? "" }));
        prepared.push({
          name: file.name,
          text: "",
          relative_path: file.name,
          media_type: "application/pdf",
          page_count: body.page_count ?? pages.length,
          pages,
          pending_pages: pages.filter((page: { text: string }) => page.text.trim().length < 25).map((page: { number: number }) => page.number),
          notes: body.notes ?? [],
        });
      }
      patchImport({ files: mergeFiles(importState.files, prepared) });
    } catch (error) {
      setImportError(error instanceof Error ? error.message : "PDF 解析失败，请稍后重试");
    } finally {
      setPreviewing(false);
      event.target.value = "";
    }
  }

  function buildGroups() {
    const { mode, sourceId, title, description, files } = importState;
    const targetId = mode === "existing" ? sourceId : undefined;
    const targetTitle = mode === "new" ? title.trim() : undefined;
    return [
      {
        key: "root",
        mode,
        source_id: targetId || null,
        title: targetTitle || null,
        description: mode === "new" ? description : undefined,
        files,
      },
    ];
  }

  const previewImport = corpus.previewImport;

  useEffect(() => {
    if (importState.files.length === 0) return;
    if (importState.mode === "new" && !importState.title.trim()) return;
    if (importState.mode === "existing" && !importState.sourceId) return;
    let cancelled = false;
    setPreviewing(true);
    setImportError(null);
    async function autoPreview() {
      try {
        const groups = [
          {
            key: "root",
            mode: importState.mode,
            source_id: importState.mode === "existing" ? importState.sourceId || null : null,
            title: importState.mode === "new" ? importState.title.trim() || null : null,
            description: importState.mode === "new" ? importState.description : undefined,
            files: importState.files,
          },
        ];
        const preview = await previewImport(groups);
        if (!cancelled) setImportState((prev) => ({ ...prev, preview }));
      } catch (error) {
        if (!cancelled) setImportError(error instanceof Error ? error.message : "预览失败");
      } finally {
        if (!cancelled) setPreviewing(false);
      }
    }
    void autoPreview();
    return () => {
      cancelled = true;
    };
  }, [importState.files, importState.mode, importState.sourceId, importState.title, importState.description, previewTick, previewImport]);

  async function runCommit() {
    if (!importState.preview || importState.files.length === 0) return;
    setImportError(null);
    try {
      await corpus.commitImport(buildGroups(), importState.preview.preview_token, importState.onConflict);
      patchImport({ files: [], preview: null });
    } catch (error) {
      setImportError(error instanceof Error ? error.message : "导入失败");
    }
  }

  async function submitDocument(event: React.FormEvent) {
    event.preventDefault();
    try {
      await corpus.addDocument(docForm);
      setChunkForm((prev) => ({ ...prev, source_id: docForm.id }));
      setDocForm({ id: "", title: "", description: "" });
    } catch {
      /* 错误已在 hook 中记录 */
    }
  }

  async function submitChunk(event: React.FormEvent) {
    event.preventDefault();
    try {
      await corpus.addChunk({
        source_id: chunkForm.source_id,
        locator: chunkForm.locator,
        text: chunkForm.text,
        id: chunkForm.id.trim() || undefined,
      });
      setChunkForm((prev) => ({ ...prev, id: "", locator: "", text: "" }));
    } catch {
      /* 错误已在 hook 中记录 */
    }
  }

  async function doRemoveDocument(id: string) {
    await corpus.removeDocument(id);
    setConfirmDelete(null);
  }

  async function doRemoveChunk(id: string) {
    await corpus.removeChunk(id);
    setConfirmDelete(null);
  }

  async function doRemoveFile(id: string) {
    await corpus.removeFile(id);
    setConfirmDelete(null);
  }

  const chunksByDocument = (documentId: string) =>
    corpus.chunks.filter((chunk) => chunk.source_id === documentId);

  const filesByDocument = (documentId: string) =>
    corpus.files.filter((file) => file.source_id === documentId);

  const previewFiles = importState.preview?.groups.flatMap((group) => group.files) ?? [];
  const canCommit = importState.preview !== null && previewFiles.length > 0;

  return (
    <main className="corpus-manager">
      <header className="corpus-header">
        <div className="eyebrow">CORPUS MANAGEMENT</div>
        <h2>课程语料库</h2>
        <p>
          上传的知识片段会在 RAG 策略中参与检索，讲解步骤可以引用到它们。写操作需要访问令牌。
        </p>
      </header>

      {corpus.error && <div className="corpus-error">{corpus.error}</div>}
      {corpus.notice && (
        <div className="corpus-notice">
          <span>{corpus.notice}</span>
          <button onClick={corpus.clearNotice} aria-label="关闭">×</button>
        </div>
      )}

      <section className="corpus-import">
        <h3>文件夹批量导入</h3>
        <p className="corpus-import-hint">
          选择「导入到已有主题」或「新建主题」，再选择一个文件夹（.md / .txt）或 PDF 文件。系统会按标题分块，并保留文件来源与目录路径；同名文件可预览后决定是否更新。
        </p>

        <div className="corpus-import-mode">
          <label>
            <input type="radio" name="import-mode" checked={importState.mode === "existing"} onChange={() => patchImport({ mode: "existing" })} />
            导入到已有主题
          </label>
          <label>
            <input type="radio" name="import-mode" checked={importState.mode === "new"} onChange={() => patchImport({ mode: "new" })} />
            新建主题
          </label>
        </div>

        <div className="corpus-import-fields">
          {importState.mode === "existing" ? (
            <label>
              目标主题
              <select value={importState.sourceId} onChange={(e) => patchImport({ sourceId: e.target.value })} required>
                <option value="">请选择主题</option>
                {corpus.documents.map((doc) => <option key={doc.id} value={doc.id}>{doc.title}</option>)}
              </select>
            </label>
          ) : (
            <>
              <label>
                主题标题
                <input value={importState.title} onChange={(e) => patchImport({ title: e.target.value })} placeholder="如 统计学基础" required />
              </label>
              <label>
                主题说明
                <input value={importState.description} onChange={(e) => patchImport({ description: e.target.value })} placeholder="一句话描述这个主题" />
              </label>
            </>
          )}
          <label className="corpus-folder-picker">
            选择文件夹（.md / .txt）
            <input type="file" onChange={handleFolderSelect} {...({ webkitdirectory: "", directory: "" } as object)} />
          </label>
          <label className="corpus-folder-picker">
            选择 PDF 文件
            <input type="file" accept="application/pdf" multiple onChange={handlePdfSelect} />
          </label>
        </div>

        {importError && <div className="corpus-error">{importError}</div>}

        {importState.files.length > 0 && (
          <div className="corpus-import-preview">
            <span>
              目标主题「{importState.mode === "existing" ? corpus.documents.find((d) => d.id === importState.sourceId)?.title ?? "（未选择）" : importState.title || "（未填写）"}」，共 {importState.files.length} 个文件
            </span>
            <div className="corpus-import-actions">
              <button type="button" onClick={() => setPreviewTick((t) => t + 1)} disabled={previewing || corpus.busy}>
                {previewing ? "预览中……" : importState.preview ? "重新预览" : "预览"}
              </button>
            </div>
          </div>
        )}

        {canCommit && (
          <div className="corpus-import-result">
            <div className="corpus-import-result-head">
              <span>
                预览结果：新增 {importState.preview!.counts.added}，更新 {importState.preview!.counts.updated}，未变化 {importState.preview!.counts.unchanged}，冲突 {importState.preview!.counts.conflict}，待识别 {importState.preview!.counts.needs_recognition}
              </span>
              <label className="corpus-conflict-mode">
                同名文件
                <select value={importState.onConflict} onChange={(e) => setImportState((prev) => ({ ...prev, onConflict: e.target.value as "skip" | "replace" }))}>
                  <option value="skip">跳过（保留原资料）</option>
                  <option value="replace">更新为本次版本</option>
                </select>
              </label>
              <button type="button" onClick={runCommit} disabled={corpus.busy}>
                {corpus.busy ? "导入中……" : "确认导入"}
              </button>
            </div>
            <table className="corpus-import-table">
              <thead>
                <tr><th>文件</th><th>状态</th><th>片段</th><th>说明</th></tr>
              </thead>
              <tbody>
                {previewFiles.map((file) => (
                  <tr key={file.path}>
                    <td>{file.path}</td>
                    <td className={`corpus-status corpus-status-${file.status}`}>{STATUS_LABEL[file.status] ?? file.status}</td>
                    <td>{file.chunks}</td>
                    <td>{file.reason}{file.pending_pages.length > 0 ? `（待识别页码：${file.pending_pages.join(", ")}）` : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="corpus-forms">
        <form className="corpus-form" onSubmit={submitDocument}>
          <h3>新增主题</h3>
          <label>主题编号<input value={docForm.id} onChange={(e) => setDocForm({ ...docForm, id: e.target.value })} placeholder="如 statistics（可留空自动生成）" /></label>
          <label>标题<input value={docForm.title} onChange={(e) => setDocForm({ ...docForm, title: e.target.value })} placeholder="如 统计学基础" required /></label>
          <label>说明<input value={docForm.description} onChange={(e) => setDocForm({ ...docForm, description: e.target.value })} placeholder="一句话描述这个主题" /></label>
          <button type="submit" disabled={corpus.busy}>新增主题</button>
        </form>

        <form className="corpus-form" onSubmit={submitChunk}>
          <h3>新增知识片段</h3>
          <label>
            所属主题
            <select value={chunkForm.source_id} onChange={(e) => setChunkForm({ ...chunkForm, source_id: e.target.value })} required>
              <option value="">请选择主题</option>
              {corpus.documents.map((doc) => <option key={doc.id} value={doc.id}>{doc.title}</option>)}
            </select>
          </label>
          <label>片段编号（可留空自动生成）<input value={chunkForm.id} onChange={(e) => setChunkForm({ ...chunkForm, id: e.target.value })} placeholder="如 stat-01" /></label>
          <label>定位标题<input value={chunkForm.locator} onChange={(e) => setChunkForm({ ...chunkForm, locator: e.target.value })} placeholder="如 统计 / 样本方差" required /></label>
          <label>正文<textarea value={chunkForm.text} onChange={(e) => setChunkForm({ ...chunkForm, text: e.target.value })} placeholder="写一段可以单独讨论一个概念或一条规则的话" rows={4} required /></label>
          <button type="submit" disabled={corpus.busy}>新增片段</button>
        </form>
      </section>

      <section className="corpus-list">
        {corpus.loading ? (
          <p className="corpus-loading">加载中……</p>
        ) : (
          corpus.documents.map((doc) => (
            <article className="corpus-document" key={doc.id}>
              <div className="corpus-document-head">
                <div>
                  <strong>{doc.title}</strong>
                  <span className="corpus-doc-id">{doc.id}</span>
                  {doc.description && <small>{doc.description}</small>}
                </div>
                {confirmDelete?.kind === "document" && confirmDelete.id === doc.id ? (
                  <span className="corpus-confirm">
                    <span>删除「{doc.title}」{chunksByDocument(doc.id).length > 0 ? `及其中 ${chunksByDocument(doc.id).length} 个片段` : ""}？</span>
                    <button onClick={() => doRemoveDocument(doc.id)} disabled={corpus.busy}>确定</button>
                    <button onClick={() => setConfirmDelete(null)}>取消</button>
                  </span>
                ) : (
                  <button className="corpus-delete" onClick={() => setConfirmDelete({ kind: "document", id: doc.id, label: doc.title, count: chunksByDocument(doc.id).length })} disabled={corpus.busy}>删除主题</button>
                )}
              </div>

              {filesByDocument(doc.id).length > 0 && (
                <ul className="corpus-files">
                  {filesByDocument(doc.id).map((file) => (
                    <li key={file.id}>
                      <span className="corpus-file-name">{file.relative_path}</span>
                      <span className="corpus-file-meta">{file.chunk_count} 个片段{file.page_count ? ` · ${file.page_count} 页` : ""}</span>
                      {confirmDelete?.kind === "file" && confirmDelete.id === file.id ? (
                        <span className="corpus-confirm">
                          <span>删除「{file.relative_path}」？</span>
                          <button onClick={() => doRemoveFile(file.id)} disabled={corpus.busy}>确定</button>
                          <button onClick={() => setConfirmDelete(null)}>取消</button>
                        </span>
                      ) : (
                        <button className="corpus-delete" onClick={() => setConfirmDelete({ kind: "file", id: file.id, label: file.relative_path })} disabled={corpus.busy}>删除文件</button>
                      )}
                    </li>
                  ))}
                </ul>
              )}

              {chunksByDocument(doc.id).length === 0 ? (
                <p className="corpus-empty">暂无片段</p>
              ) : (
                <ul className="corpus-chunks">
                  {chunksByDocument(doc.id).map((chunk) => (
                    <li key={chunk.id}>
                      <div className="corpus-chunk-text">
                        <span className="corpus-chunk-locator">{chunk.locator}</span>
                        <p>{chunk.text}</p>
                      </div>
                      {confirmDelete?.kind === "chunk" && confirmDelete.id === chunk.id ? (
                        <span className="corpus-confirm">
                          <span>删除「{chunk.locator}」？</span>
                          <button onClick={() => doRemoveChunk(chunk.id)} disabled={corpus.busy}>确定</button>
                          <button onClick={() => setConfirmDelete(null)}>取消</button>
                        </span>
                      ) : (
                        <button className="corpus-delete" onClick={() => setConfirmDelete({ kind: "chunk", id: chunk.id, label: chunk.locator })} disabled={corpus.busy}>删除</button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ))
        )}
      </section>
    </main>
  );
}
