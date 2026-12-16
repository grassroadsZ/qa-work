// 极简 Markdown 渲染（需求原文查看用）：先转义 HTML 再套标签，原文里的
// <script> 之类只会以文本显示。支持标题/表格/列表/引用/代码块/粗体/行内代码。
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

function inline(s) {
  const unescaped = (s || '').replace(/\\([\\`*_{}\[\]()#+\-.!|~])/g, '$1')
  return esc(unescaped)
    .replace(/&lt;br\s*\/?&gt;/gi, '<br>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g,
             '<a href="$2" target="_blank" rel="noopener">$1</a>')
}

const isTableRow = (ln) => /^\s*\|.*\|\s*$/.test(ln)
const isTableSep = (ln) => /^\s*\|?[\s:|-]+\|?\s*$/.test(ln) && ln.includes('-')
const cells = (ln) => ln.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim())

export function renderMarkdown(text) {
  const lines = (text || '').split('\n')
  const out = []
  let i = 0
  while (i < lines.length) {
    const ln = lines[i]
    if (/^```/.test(ln)) {  // 代码块
      const buf = []
      i++
      while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++])
      i++
      out.push(`<pre><code>${esc(buf.join('\n'))}</code></pre>`)
    } else if (isTableRow(ln) && i + 1 < lines.length && isTableSep(lines[i + 1])) {
      const head = cells(ln)
      i += 2
      const rows = []
      while (i < lines.length && isTableRow(lines[i])) rows.push(cells(lines[i++]))
      out.push('<div class="md-table-wrap"><table><thead><tr>' +
        head.map(c => `<th>${inline(c)}</th>`).join('') + '</tr></thead><tbody>' +
        rows.map(r => '<tr>' + head.map((_, j) => `<td>${inline(r[j] || '')}</td>`).join('') + '</tr>').join('') +
        '</tbody></table></div>')
    } else if (/^#{1,6}\s/.test(ln)) {
      const level = Math.min(ln.match(/^#+/)[0].length + 1, 6)  // 原文 h1 降为 h2，弹窗标题已是 h 级
      out.push(`<h${level}>${inline(ln.replace(/^#+\s*/, ''))}</h${level}>`)
      i++
    } else if (/^\s*[-*]\s+/.test(ln) || /^\s*\d+[.、]\s+/.test(ln)) {
      const ordered = /^\s*\d+[.、]\s+/.test(ln)
      const items = []
      while (i < lines.length && (/^\s*[-*]\s+/.test(lines[i]) || /^\s*\d+[.、]\s+/.test(lines[i]))) {
        const indent = lines[i].match(/^\s*/)[0].length
        items.push({ indent, text: lines[i].replace(/^\s*(?:[-*]|\d+[.、])\s+/, '') })
        i++
      }
      const tag = ordered ? 'ol' : 'ul'
      out.push(`<${tag}>` + items.map(it =>
        `<li${it.indent >= 2 ? ' class="md-sub"' : ''}>${inline(it.text)}</li>`).join('') + `</${tag}>`)
    } else if (/^>\s?/.test(ln)) {
      const buf = []
      while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, ''))
      out.push(`<blockquote>${inline(buf.join(' '))}</blockquote>`)
    } else if (/^\s*(-{3,}|\*{3,})\s*$/.test(ln)) {
      out.push('<hr>'); i++
    } else if (!ln.trim()) {
      i++
    } else {
      const buf = [ln.trim()]
      i++
      while (i < lines.length && lines[i].trim() &&
             !/^(#{1,6}\s|```|>)/.test(lines[i]) && !isTableRow(lines[i]) &&
             !/^\s*([-*]|\d+[.、])\s+/.test(lines[i])) buf.push(lines[i++].trim())
      out.push(`<p>${inline(buf.join(' '))}</p>`)
    }
  }
  return out.join('\n')
}
