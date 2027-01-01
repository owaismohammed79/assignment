import { Fragment, type ReactNode } from 'react'

function parseBoldInline(text: string): ReactNode[] {
  if (!text.includes('**')) return [text]
  const parts: ReactNode[] = []
  const re = /\*\*([^*]+)\*\*/g
  let last = 0
  let match: RegExpExecArray | null
  while ((match = re.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index))
    parts.push(<strong key={match.index}>{match[1]}</strong>)
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts.length ? parts : [text]
}

const SECTION_TITLES = new Set([
  'achievements',
  'month-over-month changes',
  'month‑over‑month changes',
  'risks',
  'priority districts and blocks',
  'discussion points',
  'milestones',
  'evidence assets',
  'synthetic media records',
])

function looksLikeSectionTitle(line: string): boolean {
  const trimmed = line.trim()
  if (!trimmed || trimmed.startsWith('- ')) return false
  if (/^\*\*.+\*\*$/.test(trimmed)) return true
  const label = trimmed.endsWith(':') ? trimmed.slice(0, -1) : trimmed
  return SECTION_TITLES.has(label.toLowerCase())
}

export function FormattedProse({ text }: { text: string }) {
  const lines = text.split('\n')
  const blocks: ReactNode[] = []
  let index = 0
  let key = 0

  while (index < lines.length) {
    const line = lines[index]
    if (line.trim() === '') {
      index++
      continue
    }

    if (line.trim().startsWith('- ')) {
      const items: string[] = []
      while (index < lines.length && lines[index].trim().startsWith('- ')) {
        items.push(lines[index].trim().slice(2))
        index++
      }
      blocks.push(
        <ul key={key++}>
          {items.map((item, itemIndex) => (
            <li key={itemIndex}>{parseBoldInline(item)}</li>
          ))}
        </ul>,
      )
      continue
    }

    const trimmed = line.trim()
    const fullBold = /^\*\*(.+)\*\*$/.exec(trimmed)
    if (fullBold) {
      blocks.push(
        <p key={key++} className="prose-heading">
          <strong>{fullBold[1]}</strong>
        </p>,
      )
      index++
      continue
    }

    if (looksLikeSectionTitle(trimmed)) {
      const label = trimmed.endsWith(':') ? trimmed.slice(0, -1) : trimmed
      blocks.push(
        <p key={key++} className="prose-heading">
          <strong>{parseBoldInline(label)}</strong>
        </p>,
      )
      index++
      continue
    }

    blocks.push(<p key={key++}>{parseBoldInline(line)}</p>)
    index++
  }

  return (
    <div className="formatted-prose">
      {blocks.map((block, blockIndex) => (
        <Fragment key={blockIndex}>{block}</Fragment>
      ))}
    </div>
  )
}
