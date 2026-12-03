import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import "./FormattedContent.css";

export default function RichMarkdown({ text }: { text: string }) {
  return (
    <div className="formatted-content">
      <ReactMarkdown skipHtml remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[[rehypeKatex, { throwOnError: false, strict: false }]]}
        components={{
          a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a>,
          img: ({ alt }) => <span>[{alt || "图片说明"}]</span>,
        }}>
        {text}
      </ReactMarkdown>
    </div>
  );
}
