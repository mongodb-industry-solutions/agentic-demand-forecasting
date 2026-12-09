"use client";

import { palette } from "@leafygreen-ui/palette";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { GRID_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";

const MARKDOWN_COMPONENTS = {
  p: ({ children }) => <p className="mb-1.5 last:mb-0">{children}</p>,
  h1: ({ children }) => <h4 className="mb-1 mt-2 text-xs font-bold first:mt-0">{children}</h4>,
  h2: ({ children }) => <h4 className="mb-1 mt-2 text-xs font-bold first:mt-0">{children}</h4>,
  h3: ({ children }) => <h5 className="mb-1 mt-1.5 text-xs font-semibold first:mt-0">{children}</h5>,
  ul: ({ children }) => <ul className="mb-1.5 list-disc space-y-0.5 pl-4 last:mb-0">{children}</ul>,
  ol: ({ children }) => <ol className="mb-1.5 list-decimal space-y-0.5 pl-4 last:mb-0">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
  blockquote: ({ children }) => (
    <blockquote
      className="my-1.5 border-l-2 pl-2.5 italic"
      style={{ borderColor: palette.green.dark1, color: TEXT_SECONDARY }}
    >
      {children}
    </blockquote>
  ),
  code: ({ className, children, ...props }) => {
    const isBlock = Boolean(className);
    if (isBlock) {
      return (
        <code className="font-mono text-[11px]" {...props}>
          {children}
        </code>
      );
    }
    return (
      <code
        className="rounded px-1 py-0.5 font-mono text-[11px]"
        style={{ background: palette.gray.light2, color: TEXT_PRIMARY }}
        {...props}
      >
        {children}
      </code>
    );
  },
  pre: ({ children }) => (
    <pre
      className="my-1.5 overflow-x-auto rounded p-2 font-mono text-[11px]"
      style={{ background: palette.white, border: `1px solid ${GRID_COLOR}`, color: TEXT_PRIMARY }}
    >
      {children}
    </pre>
  ),
  table: ({ children }) => (
    <div className="my-1.5 overflow-x-auto">
      <table className="w-full border-collapse text-left text-[11px]">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead style={{ background: palette.gray.light2 }}>{children}</thead>,
  th: ({ children }) => (
    <th className="px-2 py-1 font-semibold" style={{ border: `1px solid ${GRID_COLOR}` }}>
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="px-2 py-1" style={{ border: `1px solid ${GRID_COLOR}` }}>
      {children}
    </td>
  ),
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="underline"
      style={{ color: palette.blue.dark1 }}
    >
      {children}
    </a>
  ),
  hr: () => <hr className="my-2" style={{ borderColor: GRID_COLOR }} />,
};

/**
 * Renders assistant chat responses as GitHub-flavored Markdown (lists, headings, bold, code, tables)
 * safely without raw HTML injection.
 */
export default function MarkdownMessage({ content }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={MARKDOWN_COMPONENTS}>
      {content}
    </ReactMarkdown>
  );
}
