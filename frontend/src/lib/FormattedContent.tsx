import { lazy, Suspense } from "react";

const RichMarkdown = lazy(() => import("./RichMarkdown"));

export default function FormattedContent({ text }: { text: string }) {
  return <Suspense fallback={<p>{text}</p>}><RichMarkdown text={text} /></Suspense>;
}
