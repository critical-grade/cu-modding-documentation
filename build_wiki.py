import json
import re
from pathlib import Path

SRC_DIR = Path(r"D:\casualties_wiki\src")
OUT_HTML = Path(r"D:\casualties_wiki\wiki.html")
OUT_CSS = Path(r"D:\casualties_wiki\wiki.css")

TYPE_RE = re.compile(
    r"(?m)^[ \t]*(?:/\*.*?\*/[ \t]*)?(?:\[[^\]]*\][ \t]*\r?\n)*[ \t]*"
    r"(?:public|internal|protected|private)?[ \t]*"
    r"(?:sealed[ \t]+|abstract[ \t]+|static[ \t]+|partial[ \t]+|unsafe[ \t]+)*"
    r"\b(class|struct|enum|interface)\s+([A-Za-z0-9_<>`]+)(?:\s*:\s*([^{\r\n]+))?"
)

SKIP_NAME_PARTS = ("<PrivateImplementationDetails>", "<>", "d__", "c__DisplayClass", "StateMachine")


def is_noise_path(path: Path) -> bool:
    s = str(path)
    return any(part in s for part in SKIP_NAME_PARTS)


def find_matching_brace(text: str, open_idx: int) -> int:
    depth = 0
    in_str = False
    in_char = False
    in_line_comment = False
    in_block_comment = False
    escape = False
    verbatim = False

    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if in_str:
            if verbatim:
                if ch == '"' and nxt == '"':
                    i += 2
                    continue
                if ch == '"':
                    in_str = False
                    verbatim = False
            else:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
            i += 1
            continue

        if in_char:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == "'":
                in_char = False
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "'":
            in_char = True
            i += 1
            continue
        if ch == '"':
            in_str = True
            verbatim = (i > 0 and text[i - 1] == "@")
            i += 1
            continue

        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1

    return -1


def split_top_level_members(body: str):
    """Extract fields, properties, and method signatures at brace depth 0 of a type."""
    fields, props, methods = [], [], []
    depth = 0
    buf = []
    in_str = False
    in_line_comment = False
    in_block_comment = False
    escape = False

    def flush_statement(stmt: str):
        cleaned = re.sub(r"(?m)^\s*\[[^\]]*\]\s*$", "", stmt)
        cleaned = " ".join(cleaned.split()).strip()
        if not cleaned or cleaned.startswith("//"):
            return
        if "{" in cleaned:
            cleaned = cleaned.split("{", 1)[0].strip()
        if "=>" in cleaned and "(" not in cleaned:
            cleaned = cleaned.split("=>", 1)[0].strip()
        if not cleaned:
            return
        if re.search(r"\b(class|struct|enum|interface|delegate)\b", cleaned):
            return

        if "(" in cleaned and ")" in cleaned:
            if len(methods) < 350:
                methods.append(cleaned[:240])
        elif any(k in cleaned for k in (" get;", " set;", " init;", "get;", "set;")):
            if len(props) < 250:
                props.append(cleaned[:200])
        else:
            if "=" in cleaned and "(" not in cleaned.split("=", 1)[0]:
                cleaned = cleaned.split("=", 1)[0].strip()
            if len(fields) < 350:
                fields.append(cleaned[:200])

    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        nxt = body[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == '"':
            in_str = True
            buf.append(ch)
            i += 1
            continue

        if ch == "{":
            if depth == 0:
                header = "".join(buf).strip()
                close_idx = find_matching_brace(body, i)
                if close_idx == -1:
                    break
                if "(" not in header:
                    if len(props) < 250:
                        props.append(" ".join(header.split())[:200])
                else:
                    if len(methods) < 350:
                        methods.append(" ".join(header.split())[:240])
                buf = []
                i = close_idx + 1
                continue
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            flush_statement("".join(buf))
            buf = []
            i += 1
            continue

        if depth == 0:
            buf.append(ch)
        i += 1

    return fields, props, methods


CSS_CONTENT = """
:root {
  --bg: #0f131a;
  --panel: #161c26;
  --panel-2: #1d2533;
  --border: #2c374b;
  --text: #e6edf7;
  --muted: #93a3b8;
  --accent: #58a6ff;
  --accent-soft: rgba(88, 166, 255, 0.14);
  --chip-class: #3fb950;
  --chip-struct: #d29922;
  --chip-enum: #bc8cff;
  --chip-iface: #79c0ff;
  --mark: #f2cc60;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  font-family: "Finger Paint", ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.45;
}

.layout {
  max-width: 1280px;
  margin: 0 auto;
  padding: 1.5rem;
}

header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.75rem;
  margin-bottom: 1.25rem;
}

h1 {
  margin: 0;
  font-size: 1.5rem;
  letter-spacing: -0.01em;
}

.stats {
  color: var(--muted);
  font-size: 0.9rem;
}

.toolbar {
  display: grid;
  grid-template-columns: 2fr repeat(3, minmax(140px, 1fr)) auto;
  gap: 0.65rem;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 0.85rem;
  position: sticky;
  top: 0.75rem;
  z-index: 20;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
}

@media (max-width: 900px) {
  .toolbar { grid-template-columns: 1fr 1fr; }
}

input, select, button {
  font-family: inherit;
  background: var(--panel-2);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 7px;
  padding: 0.55rem 0.7rem;
  font-size: 0.92rem;
}

input:focus, select:focus, button:focus {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}

button {
  cursor: pointer;
  white-space: nowrap;
}

button:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.subbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  margin: 0.85rem 0 1rem;
  color: var(--muted);
  font-size: 0.88rem;
}

.actions {
  display: flex;
  gap: 0.45rem;
}

.card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 0.95rem 1.05rem;
  margin-bottom: 0.85rem;
}

.card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.title-wrap {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.badge {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  padding: 0.15rem 0.45rem;
  border-radius: 5px;
  border: 1px solid currentColor;
}

.badge-class { color: var(--chip-class); }
.badge-struct { color: var(--chip-struct); }
.badge-enum { color: var(--chip-enum); }
.badge-interface { color: var(--chip-iface); }

.type-name {
  font-size: 1.08rem;
  font-weight: 700;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
}

.bases {
  color: var(--muted);
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 0.9rem;
}

.meta {
  color: var(--muted);
  font-size: 0.82rem;
  margin: 0.35rem 0 0.6rem;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
}

.btn-sm {
  padding: 0.28rem 0.55rem;
  font-size: 0.78rem;
}

details {
  margin-top: 0.45rem;
  border-top: 1px solid rgba(147, 163, 184, 0.15);
  padding-top: 0.4rem;
}

summary {
  cursor: pointer;
  color: var(--accent);
  font-size: 0.88rem;
  font-weight: 600;
  user-select: none;
}

pre {
  margin: 0.45rem 0 0;
  padding: 0.65rem 0.75rem;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 7px;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 0.82rem;
  overflow-x: auto;
  max-height: 340px;
  white-space: pre-wrap;
  word-break: break-word;
}

mark {
  background: rgba(242, 204, 96, 0.28);
  color: var(--mark);
  border-radius: 2px;
  padding: 0 1px;
}

.empty {
  text-align: center;
  padding: 3rem 1rem;
  color: var(--muted);
  border: 1px dashed var(--border);
  border-radius: 10px;
}
"""


def main():
    entries = []
    namespaces = set()

    for cs_file in SRC_DIR.rglob("*.cs"):
        if is_noise_path(cs_file):
            continue
        text = cs_file.read_text(encoding="utf-8", errors="ignore")
        ns_match = re.search(r"\bnamespace\s+([A-Za-z0-9_.]+)", text)
        namespace = ns_match.group(1) if ns_match else "(global)"
        namespaces.add(namespace)

        for m in TYPE_RE.finditer(text):
            kind = m.group(1)
            name = m.group(2)
            bases = (m.group(3) or "").strip()
            if any(p in name for p in SKIP_NAME_PARTS):
                continue

            open_brace = text.find("{", m.end() - 1)
            if open_brace == -1:
                continue
            close_brace = find_matching_brace(text, open_brace)
            if close_brace == -1:
                continue

            type_body = text[open_brace + 1:close_brace]
            fields, props, methods = split_top_level_members(type_body)

            entries.append({
                "name": name,
                "kind": kind,
                "namespace": namespace,
                "bases": bases,
                "file": str(cs_file.relative_to(SRC_DIR)),
                "fields": fields,
                "props": props,
                "methods": methods,
            })

    ns_options = ['<option value="">All namespaces</option>'] + [
        f'<option value="{ns}">{ns}</option>' for ns in sorted(namespaces)
    ]

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Casualties: Unknown Modding Wiki</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Finger+Paint&display=swap">
  <link rel="stylesheet" href="wiki.css">
</head>
<body>
  <div class="layout">
    <header>
      <h1>Casualties: Unknown Modding Wiki</h1>
      <div class="stats" id="totals">{len(entries)} indexed types</div>
    </header>

    <div class="toolbar">
      <input id="q" placeholder="Search classes, fields, properties, methods... (press /)" autocomplete="off">
      <select id="scope">
        <option value="all">Search: All</option>
        <option value="name">Search: Type / Bases</option>
        <option value="fields">Search: Fields</option>
        <option value="props">Search: Properties</option>
        <option value="methods">Search: Methods</option>
      </select>
      <select id="kind">
        <option value="all">Kind: All</option>
        <option value="class">class</option>
        <option value="struct">struct</option>
        <option value="enum">enum</option>
        <option value="interface">interface</option>
      </select>
      <select id="ns">
        {"".join(ns_options)}
      </select>
      <button id="clearBtn" type="button">Reset</button>
    </div>

    <div class="subbar">
      <div id="count"></div>
      <div class="actions">
        <button class="btn-sm" id="expandBtn" type="button">Expand all</button>
        <button class="btn-sm" id="collapseBtn" type="button">Collapse all</button>
      </div>
    </div>

    <div id="out"></div>
  </div>

  <script>
    const DATA = {json.dumps(entries)};
    const qEl = document.getElementById('q');
    const scopeEl = document.getElementById('scope');
    const kindEl = document.getElementById('kind');
    const nsEl = document.getElementById('ns');
    const outEl = document.getElementById('out');
    const countEl = document.getElementById('count');

    function esc(s) {{
      return String(s).replace(/[&<>"']/g, c => ({{
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }}[c]));
    }}

    function highlight(text, terms) {{
      let safe = esc(text);
      for (const t of terms) {{
        if (!t) continue;
        const re = new RegExp('(' + t.replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&') + ')', 'gi');
        safe = safe.replace(re, '<mark>$1</mark>');
      }}
      return safe;
    }}

    function matches(entry, terms, scope) {{
      if (kindEl.value !== 'all' && entry.kind !== kindEl.value) return false;
      if (nsEl.value && entry.namespace !== nsEl.value) return false;
      if (!terms.length) return true;

      const nameBlob = (entry.name + ' ' + entry.bases + ' ' + entry.file).toLowerCase();
      const fieldBlob = entry.fields.join('\\n').toLowerCase();
      const propBlob = entry.props.join('\\n').toLowerCase();
      const methodBlob = entry.methods.join('\\n').toLowerCase();

      const target =
        scope === 'name' ? nameBlob :
        scope === 'fields' ? fieldBlob :
        scope === 'props' ? propBlob :
        scope === 'methods' ? methodBlob :
        nameBlob + '\\n' + fieldBlob + '\\n' + propBlob + '\\n' + methodBlob;

      return terms.every(t => target.includes(t));
    }}

    function render() {{
      const terms = qEl.value.toLowerCase().trim().split(/\\s+/).filter(Boolean);
      const scope = scopeEl.value;
      const hits = DATA.filter(e => matches(e, terms, scope));
      const shown = hits.slice(0, 100);

      countEl.textContent = `Showing ${{shown.length}} of ${{hits.length}} matching types`;

      if (!shown.length) {{
        outEl.innerHTML = '<div class="empty">No matching types. Try clearing filters or searching another term.</div>';
        return;
      }}

      outEl.innerHTML = shown.map((e, idx) => `
        <article class="card" data-idx="${{idx}}">
          <div class="card-head">
            <div class="title-wrap">
              <span class="badge badge-${{esc(e.kind)}}">${{esc(e.kind)}}</span>
              <span class="type-name">${{highlight(e.name, terms)}}</span>
              ${{e.bases ? `<span class="bases">: ${{highlight(e.bases, terms)}}</span>` : ''}}
            </div>
            <button class="btn-sm copy-patch" data-name="${{esc(e.name)}}" type="button">Copy Harmony stub</button>
          </div>
          <div class="meta">${{esc(e.namespace)}} — ${{esc(e.file)}}</div>
          <details ${{terms.length ? 'open' : ''}}>
            <summary>Fields (${{e.fields.length}})</summary>
            <pre>${{e.fields.length ? highlight(e.fields.join('\\n'), terms) : '(none)'}}</pre>
          </details>
          <details>
            <summary>Properties (${{e.props.length}})</summary>
            <pre>${{e.props.length ? highlight(e.props.join('\\n'), terms) : '(none)'}}</pre>
          </details>
          <details ${{terms.some(t => e.methods.join('\\n').toLowerCase().includes(t)) ? 'open' : ''}}>
            <summary>Methods (${{e.methods.length}})</summary>
            <pre>${{e.methods.length ? highlight(e.methods.join('\\n'), terms) : '(none)'}}</pre>
          </details>
        </article>
      `).join('');
    }}

    outEl.addEventListener('click', async (ev) => {{
      const btn = ev.target.closest('.copy-patch');
      if (!btn) return;
      const t = btn.dataset.name;
      const stub = `[HarmonyPatch(typeof(${{t}}), "YourMethod")]\\nstatic void Prefix(${{t}} __instance) {{ }}`;
      try {{
        await navigator.clipboard.writeText(stub);
        const prev = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(() => btn.textContent = prev, 1000);
      }} catch {{}}
    }});

    document.getElementById('expandBtn').onclick = () =>
      document.querySelectorAll('details').forEach(d => d.open = true);
    document.getElementById('collapseBtn').onclick = () =>
      document.querySelectorAll('details').forEach(d => d.open = false);
    document.getElementById('clearBtn').onclick = () => {{
      qEl.value = '';
      scopeEl.value = 'all';
      kindEl.value = 'all';
      nsEl.value = '';
      render();
    }};

    window.addEventListener('keydown', (e) => {{
      if (e.key === '/' && document.activeElement !== qEl) {{
        e.preventDefault();
        qEl.focus();
      }} else if (e.key === 'Escape' && document.activeElement === qEl) {{
        qEl.value = '';
        render();
      }}
    }});

    [qEl, scopeEl, kindEl, nsEl].forEach(el => el.addEventListener('input', render));
    render();
  </script>
</body>
</html>
"""

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_CSS.write_text(CSS_CONTENT.strip() + "\n", encoding="utf-8")
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Indexed {len(entries)} types -> {OUT_HTML} + {OUT_CSS}")


if __name__ == "__main__":
    main()