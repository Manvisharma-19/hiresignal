// Renders Copilot answers: "- " bullets, **bold**, _italic_ lines, and [R1]-style citation chips.
// We render text ourselves (no innerHTML), so anything the AI writes can't inject HTML.
const TYPE_STYLE = {
  resume: "bg-good-soft text-good",
  profile: "bg-good-soft text-good",
  job: "bg-brand-soft text-brand",
  learning: "bg-warn-soft text-warn",
  guide: "bg-warn-soft text-warn",
};

function Chip({ id, source }) {
  const style = TYPE_STYLE[source?.type] || "bg-paper text-muted";
  const tip = source ? `${source.title} · ${source.section}\n\n${source.snippet}` : id;
  return (
    <span title={tip} className={`mx-0.5 inline-flex cursor-help items-center rounded-md px-1.5 py-0 align-baseline text-[11px] font-bold ${style}`}>
      {id}
    </span>
  );
}

function inline(text, byId, keyPrefix) {
  // split into **bold**, [R1] / [R1, J2] citations and plain text
  const parts = text.split(/(\*\*[^*]+\*\*|\[[A-Z]\d{1,2}(?:\s*,\s*[A-Z]\d{1,2})*\])/g);
  return parts.map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={key}>{part.slice(2, -2)}</strong>;
    if (/^\[[A-Z]\d/.test(part))
      return part.slice(1, -1).split(",").map((id) => id.trim()).map((id) => <Chip key={`${key}-${id}`} id={id} source={byId[id]} />);
    return <span key={key}>{part}</span>;
  });
}

export default function RichText({ text, sources = [] }) {
  const byId = Object.fromEntries(sources.map((s) => [s.id, s]));
  const blocks = [];
  let list = null;
  text.split("\n").forEach((raw, i) => {
    const line = raw.trim();
    if (!line) { list = null; return; }
    const bullet = line.match(/^[-*•]\s+(.*)/) || line.match(/^\d+[.)]\s+(.*)/);
    if (bullet) {
      if (!list) { list = []; blocks.push({ type: "ul", items: list }); }
      list.push(bullet[1]);
      return;
    }
    list = null;
    if (/^_.*_$/.test(line)) blocks.push({ type: "note", text: line.slice(1, -1) });
    else blocks.push({ type: "p", text: line.replace(/^#+\s*/, "") });
  });
  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {blocks.map((b, i) =>
        b.type === "ul" ? (
          <ul key={i} className="list-disc space-y-1 pl-5">{b.items.map((it, j) => <li key={j}>{inline(it, byId, `${i}-${j}`)}</li>)}</ul>
        ) : b.type === "note" ? (
          <p key={i} className="rounded-lg bg-paper px-3 py-2 text-xs text-muted">{b.text}</p>
        ) : (
          <p key={i}>{inline(b.text, byId, `${i}`)}</p>
        )
      )}
    </div>
  );
}

export function SourceList({ sources }) {
  if (!sources?.length) return null;
  return (
    <details className="mt-3 rounded-xl border border-line bg-paper/60 px-3 py-2 text-xs">
      <summary className="cursor-pointer font-semibold text-muted">Sources ({sources.length})</summary>
      <ul className="mt-2 space-y-2">
        {sources.map((s) => (
          <li key={s.id} className="flex gap-2">
            <Chip id={s.id} source={s} />
            <div className="min-w-0">
              <p className="font-semibold">{s.title} · {s.section}</p>
              <p className="text-muted">{s.snippet}</p>
              {s.url && <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-brand underline">{s.url}</a>}
            </div>
          </li>
        ))}
      </ul>
    </details>
  );
}
