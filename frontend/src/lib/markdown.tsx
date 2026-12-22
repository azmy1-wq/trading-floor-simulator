import { Fragment, type ReactNode } from "react";
import { Link } from "react-router";

const INLINE = /\*\*(.+?)\*\*|\[([^\]]+)\]\((\/[^)\s]*)\)/g;

/** Bold words and links to the pages of the application. Everything else stays text. */
function inline(line: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let end = 0;
  for (const match of line.matchAll(INLINE)) {
    parts.push(line.slice(end, match.index));
    const [whole, bold, label, path] = match;
    // Two slashes would leave the application.
    if (bold !== undefined) parts.push(<strong key={match.index}>{bold}</strong>);
    else if (path && !path.startsWith("//")) parts.push(<Link key={match.index} to={path}>{label}</Link>);
    else parts.push(label);
    end = match.index + whole.length;
  }
  return [...parts, line.slice(end)];
}

/** Simple Markdown: paragraphs, lists, ### titles, bold and internal links. Never HTML. */
export function Markdown({ text }: { text: string }) {
  return text.trim().split(/\n\s*\n/).map((block, index) => {
    const lines = block.split("\n").map((line) => line.trim());
    if (lines.every((line) => line.startsWith("- "))) {
      return <ul key={index}>{lines.map((line, item) => <li key={item}>{inline(line.slice(2))}</li>)}</ul>;
    }
    if (block.startsWith("### ")) return <h3 key={index}>{inline(block.slice(4))}</h3>;
    return (
      <p key={index}>
        {lines.map((line, item) => <Fragment key={item}>{item > 0 && " "}{inline(line)}</Fragment>)}
      </p>
    );
  });
}
