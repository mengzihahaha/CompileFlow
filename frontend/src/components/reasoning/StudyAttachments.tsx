import { useRef, useState } from "react";
import type { StudyAttachment } from "../../types";
import "./StudyAttachments.css";

interface Props {
  items: StudyAttachment[];
  disabled: boolean;
  busy: boolean;
  onBusy: (busy: boolean) => void;
  onAdd: (items: StudyAttachment[]) => void;
  onRemove: (id: string) => void;
}

export default function StudyAttachments({ items, disabled, busy, onBusy, onAdd, onRemove }: Props) {
  const [includeImages, setIncludeImages] = useState(false);
  const [pages, setPages] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState("");
  const input = useRef<HTMLInputElement>(null);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setError(null);
    const selected = Array.from(files);
    if (items.length + selected.length > 5) { setError("每次学习最多 5 个附件，请先移除部分文件。"); return; }
    if (selected.some((file) => file.size > 12 * 1024 * 1024)) {
      setError("单个文件最多 12 MB，请按章节拆分后上传。"); return;
    }
    onBusy(true);
    const prepared: StudyAttachment[] = [];
    const errors: string[] = [];
    let imageCount = items.reduce((sum, item) => sum + item.pages.filter((page) => page.image_data_url).length, 0);
    let textCount = items.reduce((sum, item) => sum + item.pages.reduce((n, page) => n + page.text.length, 0), 0);
    try {
      for (const file of selected) {
        setProgress(`正在读取 ${file.name}…`);
        const form = new FormData();
        form.append("file", file);
        form.append("include_images", String(includeImages));
        form.append("pages", pages);
        try {
          const response = await fetch("/api/v1/materials/prepare", { method: "POST", body: form });
          const body = await response.json() as StudyAttachment & { detail?: string };
          if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : `读取失败（${response.status}）`);
          const addedImages = body.pages.filter((page) => page.image_data_url).length;
          const addedText = body.pages.reduce((n, page) => n + page.text.length, 0);
          if (imageCount + addedImages > 6) throw new Error("本次学习的图片页数会超过 6 页，请减少页面图片或按章节上传。");
          if (textCount + addedText > 120000) throw new Error("本次附件文字会超过 120,000 字符，请减少材料。");
          imageCount += addedImages; textCount += addedText;
          prepared.push(body);
        } catch (reason) {
          errors.push(`${file.name}：${reason instanceof Error ? reason.message : "读取失败"}`);
        }
      }
      if (prepared.length) onAdd(prepared);
      if (errors.length) setError(errors.join("\n"));
    } finally {
      onBusy(false); setProgress("");
      if (input.current) input.current.value = "";
    }
  }

  return (
    <section className="study-attachments" aria-label="本次学习附件">
      <div className="attachment-heading"><strong>本次学习附件</strong><span>{items.length}/5</span></div>
      <p className="model-help">支持 PDF、Markdown、TXT、图片。添加后转为自定义问题；选回题库题会移除附件。附件暂存在当前页面，不自动加入语料库。</p>
      <label className="attachment-checkbox">
        <input type="checkbox" checked={includeImages} disabled={disabled || busy}
          onChange={(event) => setIncludeImages(event.target.checked)} />
        PDF 同时读取页面图片（适合公式、图表）
      </label>
      {includeImages && <input className="attachment-pages" aria-label="PDF 图片页码" value={pages}
        placeholder="页码如 1,3-5；留空取前 3 页"
        disabled={disabled || busy} onChange={(event) => setPages(event.target.value)} />}
      <label className={`attachment-picker ${disabled || busy ? "disabled" : ""}`}>
        {busy ? "读取中…" : "添加课件 / 笔记 / 图片"}
        <input ref={input} type="file" accept=".pdf,.md,.markdown,.txt,.png,.jpg,.jpeg,.webp" multiple
          disabled={disabled || busy} onChange={(event) => upload(event.target.files)} />
      </label>
      {progress && <p className="model-help" role="status">{progress}</p>}
      {error && <p className="model-error" role="alert">{error}</p>}
      {items.map((item) => (
        <article key={item.id} className="attachment-item">
          <div><strong>{item.name}</strong><button type="button" disabled={disabled || busy} onClick={() => onRemove(item.id)}>移除</button></div>
          <p className="model-help">{item.page_count} {item.media_type === "application/pdf" ? "页" : "段"} · {item.pages.filter((p) => p.image_data_url).length} 张页面图片</p>
          <details><summary>查看提取内容与处理说明</summary>
            <ul>{item.notes.map((note, index) => <li key={index}>{note}</li>)}</ul>
            {item.pages.filter((page) => page.image_data_url).map((page) => (
              <figure key={page.number}>
                <img src={page.image_data_url!} alt={`${item.name} 第 ${page.number} 页`} />
                <figcaption>第 {page.number} 页图片</figcaption>
              </figure>
            ))}
            <pre>{item.pages.filter((page) => page.text).slice(0, 2).map((page) => `[${page.number}] ${page.text.slice(0, 1000)}`).join("\n\n") || "无可提取文字，将按图片处理。"}</pre>
          </details>
        </article>
      ))}
    </section>
  );
}
