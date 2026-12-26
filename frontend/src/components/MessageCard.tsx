import { useState } from 'react'
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  ExternalLink,
  FileText,
  Globe2,
  LoaderCircle,
  Sparkles,
  UserRound,
} from 'lucide-react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Message, Reference } from '../types'

function Sources({ references }: { references: Reference[] }) {
  const [expanded, setExpanded] = useState(false)
  if (!references.length) return null
  return (
    <div className="sources">
      <button
        className="sources-toggle"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
      >
        <BookOpen size={15} /> 参考资料{' '}
        <span className="source-count">{references.length}</span>
        {expanded ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
      </button>
      {expanded && (
        <div className="source-list">
          {references.map((reference) => {
            const title =
              reference.title ||
              reference.file_title ||
              reference.item_name ||
              '知识库资料'
            const url =
              reference.url && /^https?:\/\//i.test(reference.url)
                ? reference.url
                : null
            return (
              <div key={reference.id} className="source-row">
                <span className="source-index">{reference.id}</span>
                {url ? <Globe2 size={16} /> : <FileText size={16} />}
                <div>
                  <strong>{title}</strong>
                  <small>
                    {reference.file_title ||
                      reference.item_name ||
                      (url ? '网络资料' : '本地知识库')}
                    {reference.chunk_id != null &&
                      ` · 片段 ${reference.chunk_id}`}
                  </small>
                </div>
                {url && (
                  <a
                    href={url}
                    target="_blank"
                    rel="noreferrer"
                    aria-label={`打开${title}`}
                  >
                    <ExternalLink size={15} />
                  </a>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

function Selection({
  message,
  resolved,
  busy,
  onConfirm,
}: {
  message: Message
  resolved: Record<string, string>
  busy: boolean
  onConfirm: (message: Message, selections: Record<string, string>) => void
}) {
  const groups = message.candidateGroups ?? {}
  const [choices, setChoices] = useState<Record<string, string>>({})
  const complete = Object.entries(groups).every(([name, candidates]) =>
    candidates.includes(choices[name]),
  )
  const confirmed = Object.keys(resolved).length > 0
  if (!Object.keys(groups).length) return null
  return (
    <div className="selection">
      <div className="selection-heading">
        {confirmed ? <Check size={16} /> : <Sparkles size={16} />}{' '}
        {confirmed ? '已确认商品型号' : '请选择准确的商品型号'}
      </div>
      {Object.entries(groups).map(([name, candidates]) => (
        <fieldset key={name} disabled={busy || confirmed}>
          <legend>{name}</legend>
          <div className="choice-list">
            {candidates.map((candidate) => {
              const selected =
                (confirmed ? resolved[name] : choices[name]) === candidate
              return (
                <button
                  key={candidate}
                  className={`choice ${selected ? 'selected' : ''}`}
                  aria-pressed={selected}
                  onClick={() =>
                    setChoices((previous) => ({
                      ...previous,
                      [name]: candidate,
                    }))
                  }
                >
                  <span className="choice-radio">{selected && <span />}</span>
                  {candidate}
                  {selected && <Check size={14} className="choice-check" />}
                </button>
              )
            })}
          </div>
        </fieldset>
      ))}
      {!confirmed && (
        <button
          className="primary compact"
          disabled={!complete || busy}
          onClick={() => onConfirm(message, choices)}
        >
          确认并继续 <ChevronRight size={16} />
        </button>
      )}
    </div>
  )
}

export default function MessageCard({
  message,
  resolved,
  busy,
  onConfirm,
}: {
  message: Message
  resolved: Record<string, string>
  busy: boolean
  onConfirm: (message: Message, selections: Record<string, string>) => void
}) {
  const [copied, setCopied] = useState(false)
  async function copy() {
    try {
      await navigator.clipboard.writeText(message.text)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      setCopied(false)
    }
  }
  const user = message.role === 'user'
  return (
    <article
      className={`message ${user ? 'user-message' : 'assistant-message'}`}
    >
      <div
        className={`message-avatar ${user ? 'user-avatar' : 'assistant-avatar'}`}
      >
        {user ? <UserRound size={18} /> : <Sparkles size={19} />}
      </div>
      <div className="message-body">
        <div className="message-byline">
          <strong>{user ? '你' : '掌柜智库'}</strong>
          <time>
            {new Date(message.time).toLocaleTimeString('zh-CN', {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </time>
        </div>
        {user ? (
          <div className="user-text">{message.text}</div>
        ) : (
          <>
            {message.text && (
              <div
                className={`markdown ${message.phase === 'streaming' ? 'streaming-text' : ''}`}
              >
                <Markdown remarkPlugins={[remarkGfm]}>{message.text}</Markdown>
              </div>
            )}
            {message.phase === 'streaming' && !message.text && (
              <div className="progress">
                <LoaderCircle className="spin" size={17} />
                {message.progress ?? '正在生成答案'}
              </div>
            )}
            {message.error && (
              <div
                className={`message-error ${message.phase === 'stopped' ? 'stopped' : ''}`}
              >
                {message.error}
              </div>
            )}
            {message.answerType === 'clarification' && (
              <Selection
                message={message}
                resolved={resolved}
                busy={busy}
                onConfirm={onConfirm}
              />
            )}
            {!!message.unmatchedItems?.length && (
              <div className="unmatched">
                未匹配商品：{message.unmatchedItems.join('、')}
              </div>
            )}
            <Sources references={message.references ?? []} />
            {message.text && message.phase !== 'streaming' && (
              <div className="message-actions">
                <button
                  className="icon-button"
                  title={copied ? '已复制' : '复制回答'}
                  aria-label={copied ? '已复制' : '复制回答'}
                  onClick={copy}
                >
                  {copied ? <Check size={15} /> : <Copy size={15} />}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </article>
  )
}
