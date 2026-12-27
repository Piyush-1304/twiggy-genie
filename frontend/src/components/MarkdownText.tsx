import React from 'react';

interface MarkdownTextProps {
  text: string;
}

/** Safe, lightweight inline markdown renderer (bold, code, rupee numerals, bullet lists). */
function renderInline(line: string): React.ReactNode[] {
  const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={i} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={i}
          className="rounded bg-canvas/80 px-1.5 py-0.5 font-mono text-[11px] text-accent-soft ring-1 ring-line"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

export const MarkdownText: React.FC<MarkdownTextProps> = ({ text }) => {
  const lines = text.split('\n');
  const blocks: React.ReactNode[] = [];
  let listItems: string[] = [];

  const flushList = (keyBase: number) => {
    if (listItems.length === 0) return;
    blocks.push(
      <ul key={`ul-${keyBase}`} className="my-1.5 space-y-1 pl-4">
        {listItems.map((item, idx) => (
          <li
            key={idx}
            className="list-disc marker:text-accent/80 leading-relaxed text-[#E4E1DC]"
          >
            {renderInline(item)}
          </li>
        ))}
      </ul>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (/^[-*•]\s+/.test(trimmed)) {
      listItems.push(trimmed.replace(/^[-*•]\s+/, ''));
      return;
    }
    if (/^\d+\.\s+/.test(trimmed)) {
      flushList(idx);
      const numMatch = trimmed.match(/^(\d+\.)\s+(.*)$/);
      if (numMatch) {
        blocks.push(
          <div key={`ol-${idx}`} className="my-1 flex gap-2 leading-relaxed">
            <span className="shrink-0 font-mono text-xs font-semibold text-accent-soft">
              {numMatch[1]}
            </span>
            <span className="text-[#E4E1DC]">{renderInline(numMatch[2])}</span>
          </div>
        );
      }
      return;
    }
    flushList(idx);
    if (!trimmed) {
      blocks.push(<div key={`sp-${idx}`} className="h-2" />);
      return;
    }
    if (trimmed.startsWith('### ')) {
      blocks.push(
        <h4 key={`h-${idx}`} className="mt-2 mb-1 text-xs font-bold uppercase tracking-wider text-accent-soft">
          {renderInline(trimmed.slice(4))}
        </h4>
      );
      return;
    }
    blocks.push(
      <p key={`p-${idx}`} className="leading-relaxed text-[#E4E1DC]">
        {renderInline(trimmed)}
      </p>
    );
  });
  flushList(lines.length);

  return <div className="space-y-0.5 text-[13.5px]">{blocks}</div>;
};
