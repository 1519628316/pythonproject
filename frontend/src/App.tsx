import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  ArrowUp,
  BookOpen,
  Database,
  FileText,
  History,
  Menu,
  MessageCircle,
  PanelLeftClose,
  Plus,
  RefreshCw,
  ShoppingBag,
  Sparkles,
  Square,
  UploadCloud,
} from 'lucide-react'
import MessageCard from './components/MessageCard'
import ImportDialog from './components/ImportDialog'
import { useWorkspace } from './useWorkspace'
import type { Message } from './types'

const suggestions = [
  {
    icon: ShoppingBag,
    title: '查询商品参数',
    description: '了解规格、功能与产品详细信息',
    query: '华为 P60 的主要参数有哪些？',
  },
  {
    icon: BookOpen,
    title: '对比不同型号',
    description: '快速找出不同商品之间的区别',
    query: '华为 P60 和 P60 Pro 有什么区别？',
  },
  {
    icon: FileText,
    title: '查找产品说明',
    description: '从产品手册中寻找使用方法',
    query: '如何使用华为 P60 的拍照功能？',
  },
]

function resolvedSelection(
  message: Message,
  messages: Message[],
): Record<string, string> {
  if (!message.threadId) return message.selectedItems ?? {}
  return (
    messages.find(
      (candidate) =>
        candidate.threadId === message.threadId &&
        Object.keys(candidate.selectedItems ?? {}).length,
    )?.selectedItems ?? {}
  )
}

export default function App() {
  const workspace = useWorkspace()
  const { conversation, busy, connection } = workspace
  const [draft, setDraft] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)
  const textarea = useRef<HTMLTextAreaElement>(null)
  const scrollArea = useRef<HTMLDivElement>(null)
  const previousSession = useRef(workspace.activeId)
  const followBottom = useRef(true)
  const previousHeight = useRef<number | null>(null)
  const messages = conversation.messages
  const empty = messages.length === 0

  useEffect(() => {
    if (previousSession.current !== workspace.activeId) {
      previousSession.current = workspace.activeId
      followBottom.current = true
      previousHeight.current = null
      setDraft('')
    }
    const element = scrollArea.current
    if (!element) return
    if (previousHeight.current !== null && !conversation.loading) {
      element.scrollTop += element.scrollHeight - previousHeight.current
      previousHeight.current = null
    } else if (followBottom.current) element.scrollTop = element.scrollHeight
  }, [messages, workspace.activeId, conversation.loading])

  useEffect(() => {
    if (textarea.current) {
      textarea.current.style.height = 'auto'
      textarea.current.style.height = `${Math.min(textarea.current.scrollHeight, 160)}px`
    }
  }, [draft])

  function send(text: string) {
    if (workspace.send(text)) {
      followBottom.current = true
      setDraft('')
      textarea.current?.focus()
    }
  }

  function openSession(id?: string) {
    if (id) workspace.selectSession(id)
    else workspace.newChat()
    setMobileOpen(false)
  }

  function loadOlder() {
    if (scrollArea.current)
      previousHeight.current = scrollArea.current.scrollHeight
    followBottom.current = false
    void workspace.loadMore()
  }

  return (
    <div
      className={`app-shell ${sidebarOpen ? '' : 'sidebar-collapsed'} ${mobileOpen ? 'mobile-open' : ''}`}
    >
      {mobileOpen && (
        <button
          className="mobile-overlay"
          aria-label="关闭侧栏"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <BookOpen size={24} strokeWidth={2.1} />
            <span className="brand-sparkle">✦</span>
          </div>
          <div className="brand-text">
            <strong>掌柜智库</strong>
            <span>知识库工作台</span>
          </div>
          <button
            className="icon-button collapse-button"
            title="收起侧栏"
            aria-label="收起侧栏"
            onClick={() => {
              setSidebarOpen(false)
              setMobileOpen(false)
            }}
          >
            <PanelLeftClose size={19} />
          </button>
        </div>
        <button className="new-chat" onClick={() => openSession()}>
          <Plus size={19} /> 新建对话
        </button>
        <div className="sidebar-section">
          <div className="section-label">
            <History size={15} /> 最近对话
          </div>
          <div className="session-list">
            {workspace.sessions.length ? (
              workspace.sessions.map((session) => (
                <button
                  key={session.id}
                  className={`session-item ${workspace.activeId === session.id ? 'active' : ''}`}
                  onClick={() => openSession(session.id)}
                  title={session.title}
                >
                  <MessageCircle size={16} />
                  <span>{session.title}</span>
                  {workspace.busyIds.has(session.id) && (
                    <span className="busy-dot" />
                  )}
                </button>
              ))
            ) : (
              <div className="empty-sessions">你的对话将显示在这里</div>
            )}
          </div>
        </div>
        <div className="sidebar-bottom">
          <div className="section-label">知识库</div>
          <button className="import-link" onClick={() => setImportOpen(true)}>
            <UploadCloud size={19} />
            <span>导入文档</span>
            <ArrowRight size={15} />
          </button>
          <div className="sidebar-divider" />
          <div className="connection">
            <span className={`connection-dot ${connection}`} />
            <span>
              {connection === 'connected'
                ? '知识库服务已连接'
                : connection === 'offline'
                  ? '后端服务未连接'
                  : '正在连接知识库'}
            </span>
            <button
              className="icon-button"
              title="刷新连接和历史"
              aria-label="刷新连接和历史"
              disabled={busy || conversation.loading}
              onClick={() => void workspace.refresh()}
            >
              <RefreshCw size={14} />
            </button>
          </div>
        </div>
      </aside>
      <main className="main-panel">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button menu-button"
              aria-label="展开侧栏"
              onClick={() => {
                setSidebarOpen(true)
                setMobileOpen(window.matchMedia('(max-width: 700px)').matches)
              }}
            >
              <Menu size={21} />
            </button>
            <div className="topbar-icon">
              <MessageCircle size={18} />
            </div>
            <div className="topbar-title">
              {workspace.activeSession?.title || '新对话'}
            </div>
          </div>
          <div className="topbar-right">
            <span className="knowledge-label">
              <Database size={15} /> 知识库问答
            </span>
            <button
              className="icon-button top-refresh"
              title="刷新会话"
              aria-label="刷新会话"
              disabled={busy || conversation.loading}
              onClick={() => void workspace.refresh()}
            >
              <RefreshCw size={17} />
            </button>
          </div>
        </header>
        <div
          className={`conversation-scroll ${empty ? 'empty-conversation' : ''}`}
          ref={scrollArea}
          onScroll={() => {
            const el = scrollArea.current
            if (el)
              followBottom.current =
                el.scrollHeight - el.scrollTop - el.clientHeight < 100
          }}
        >
          {conversation.historyError && (
            <div className="history-error" role="alert">
              {conversation.historyError}
              <button onClick={() => void workspace.refresh()}>重试</button>
            </div>
          )}
          {empty ? (
            <div className="welcome">
              <div className="welcome-icon">
                <BookOpen size={36} strokeWidth={1.65} />
                <Sparkles className="welcome-sparkle" size={20} />
              </div>
              <h1>你好，有什么可以帮你？</h1>
              <p>
                查询商品知识、对比产品规格，
                <br className="mobile-break" />
                从可信资料中获得有据可循的答案。
              </p>
              <div className="suggestions-heading">试着问我</div>
              <div className="suggestions">
                {suggestions.map(
                  ({ icon: Icon, title, description, query }) => (
                    <button
                      key={title}
                      className="suggestion"
                      onClick={() => {
                        setDraft(query)
                        textarea.current?.focus()
                      }}
                    >
                      <span className="suggestion-icon">
                        <Icon size={21} strokeWidth={1.75} />
                      </span>
                      <strong>{title}</strong>
                      <span className="suggestion-description">
                        {description}
                      </span>
                      <ArrowRight size={16} className="suggestion-arrow" />
                    </button>
                  ),
                )}
              </div>
            </div>
          ) : (
            <div className="messages">
              {conversation.hasMore && (
                <button
                  className="load-more"
                  disabled={conversation.loading || busy}
                  onClick={loadOlder}
                >
                  {conversation.loading ? '加载中…' : '加载更早的消息'}
                </button>
              )}
              {messages.map((message) => (
                <MessageCard
                  key={message.id}
                  message={message}
                  resolved={resolvedSelection(message, messages)}
                  busy={busy || conversation.loading}
                  onConfirm={(item, selections) => {
                    if (workspace.confirm(item, selections))
                      followBottom.current = true
                  }}
                />
              ))}
            </div>
          )}
        </div>
        <div className="composer-area">
          <div className="composer">
            <form
              onSubmit={(event) => {
                event.preventDefault()
                send(draft)
              }}
            >
              <textarea
                ref={textarea}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                placeholder="输入你想了解的商品或问题…"
                aria-label="输入问题"
                rows={1}
                onKeyDown={(event) => {
                  if (
                    event.key === 'Enter' &&
                    !event.shiftKey &&
                    !event.nativeEvent.isComposing
                  ) {
                    event.preventDefault()
                    send(draft)
                  }
                }}
              />
              <div className="composer-bottom">
                <div className="composer-tools">
                  <button
                    type="button"
                    className="composer-upload"
                    title="导入知识库文档"
                    onClick={() => setImportOpen(true)}
                  >
                    <Plus size={18} /> <span>导入资料</span>
                  </button>
                  <span className="composer-mode">
                    <Sparkles size={15} /> 智能检索
                  </span>
                </div>
                {busy ? (
                  <button
                    type="button"
                    className="send-button"
                    aria-label="停止接收回答"
                    title="停止接收回答"
                    onClick={workspace.stop}
                  >
                    <Square size={16} fill="currentColor" />
                  </button>
                ) : (
                  <button
                    type="submit"
                    className="send-button"
                    aria-label="发送问题"
                    title="发送问题"
                    disabled={!draft.trim() || conversation.loading}
                  >
                    <ArrowUp size={22} strokeWidth={2.5} />
                  </button>
                )}
              </div>
            </form>
          </div>
          <div className="composer-footer">
            答案基于知识库与网络资料生成，请核实重要信息。
            <span>Enter 发送 · Shift + Enter 换行</span>
          </div>
        </div>
      </main>
      <ImportDialog open={importOpen} onClose={() => setImportOpen(false)} />
    </div>
  )
}
