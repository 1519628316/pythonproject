import { useCallback, useEffect, useRef, useState } from 'react'
import { getHistory, streamChat } from './api'
import type { ChatResponse, HistoryMessage, Message, Session } from './types'

interface Workspace {
  sessions: Session[]
  activeId: string
}

interface Conversation {
  messages: Message[]
  loaded: boolean
  loading: boolean
  hasMore: boolean
  historyError: string
}

const STORE_KEY = 'zhanggui-workspace-v1'
const EMPTY: Conversation = {
  messages: [],
  loaded: false,
  loading: false,
  hasMore: false,
  historyError: '',
}

function newId(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  return [...crypto.getRandomValues(new Uint8Array(16))]
    .map((n) => n.toString(16).padStart(2, '0'))
    .join('')
}

function readWorkspace(): Workspace {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) ?? 'null')
    if (
      saved &&
      typeof saved.activeId === 'string' &&
      Array.isArray(saved.sessions)
    ) {
      const sessions = saved.sessions.filter(
        (session: Session) =>
          typeof session?.id === 'string' &&
          typeof session.title === 'string' &&
          typeof session.updatedAt === 'number',
      )
      return { activeId: saved.activeId || newId(), sessions }
    }
  } catch {
    // 历史消息仍可从后端获取；浏览器存储不可用时使用新会话。
  }
  return { sessions: [], activeId: newId() }
}

function fromHistory(message: HistoryMessage): Message {
  return {
    id: message.message_id,
    role: message.role,
    text: message.text,
    time: message.ts * 1000,
    persisted: true,
    threadId: message.thread_id,
    answerType: message.answer_type,
    references: message.references ?? [],
    candidateItems: message.candidate_items ?? [],
    candidateGroups: message.candidate_groups ?? {},
    selectedItems: message.selected_items ?? {},
    unmatchedItems: message.unmatched_items ?? [],
  }
}

function finishedMessage(message: Message, result: ChatResponse): Message {
  return {
    id: result.assistant_message_id ?? message.id,
    role: 'assistant',
    text: result.answer,
    time: message.time,
    persisted: Boolean(result.assistant_message_id),
    threadId: result.thread_id,
    answerType: result.answer_type,
    references: result.references,
    candidateItems: result.candidate_items,
    candidateGroups: result.candidate_groups,
    selectedItems: result.selected_items,
    unmatchedItems: result.unmatched_items,
  }
}

interface RunRequest {
  sessionId: string
  assistantId: string
  userId?: string
  confirmationId?: string
  path: '/api/chat/stream' | '/api/chat/confirm'
  payload: object
}

export function useWorkspace() {
  const [workspace, setWorkspace] = useState(readWorkspace)
  const [conversations, setConversations] = useState<
    Record<string, Conversation>
  >({})
  const [busyIds, setBusyIds] = useState<Set<string>>(() => new Set())
  const [connection, setConnection] = useState<
    'connecting' | 'connected' | 'offline'
  >('connecting')
  const historyRequests = useRef(new Set<string>())
  const runs = useRef(new Map<string, AbortController>())
  const active = conversations[workspace.activeId] ?? EMPTY

  useEffect(() => {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(workspace))
    } catch {
      /* 浏览器可能禁用存储。 */
    }
  }, [workspace])

  const updateConversation = useCallback(
    (id: string, update: (conversation: Conversation) => Conversation) => {
      setConversations((previous) => ({
        ...previous,
        [id]: update(previous[id] ?? EMPTY),
      }))
    },
    [],
  )

  const updateMessages = useCallback(
    (id: string, update: (messages: Message[]) => Message[]) => {
      updateConversation(id, (conversation) => ({
        ...conversation,
        messages: update(conversation.messages),
      }))
    },
    [updateConversation],
  )

  const loadHistory = useCallback(
    async (id: string, offset = 0) => {
      if (historyRequests.current.has(id) || runs.current.has(id)) return
      historyRequests.current.add(id)
      updateConversation(id, (conversation) => ({
        ...conversation,
        loading: true,
        historyError: '',
      }))
      try {
        const result = await getHistory(id, offset)
        const incoming = result.messages.map(fromHistory)
        updateConversation(id, (conversation) => ({
          messages: offset
            ? [
                ...incoming.filter(
                  (message) =>
                    !conversation.messages.some(
                      (existing) => existing.id === message.id,
                    ),
                ),
                ...conversation.messages,
              ]
            : incoming,
          loaded: true,
          loading: false,
          hasMore: result.has_more,
          historyError: '',
        }))
        setConnection('connected')
      } catch (error) {
        updateConversation(id, (conversation) => ({
          ...conversation,
          loading: false,
          loaded: true,
          historyError:
            error instanceof Error ? error.message : '历史消息加载失败',
        }))
        setConnection('offline')
      } finally {
        historyRequests.current.delete(id)
      }
    },
    [updateConversation],
  )

  useEffect(() => {
    if (!active.loaded && !active.loading) void loadHistory(workspace.activeId)
  }, [workspace.activeId, active.loaded, active.loading, loadHistory])

  function touchSession(id: string, query?: string) {
    setWorkspace((previous) => {
      const existing = previous.sessions.find((session) => session.id === id)
      const title =
        existing?.title ??
        (query?.replace(/\s+/g, ' ').slice(0, 34) || '新对话')
      return {
        ...previous,
        sessions: [
          { id, title, updatedAt: Date.now() },
          ...previous.sessions.filter((session) => session.id !== id),
        ],
      }
    })
  }

  function selectSession(id: string) {
    setWorkspace((previous) => ({ ...previous, activeId: id }))
  }

  function newChat() {
    selectSession(newId())
  }

  async function execute(run: RunRequest) {
    const { sessionId, assistantId, userId, confirmationId } = run
    const controller = new AbortController()
    runs.current.set(sessionId, controller)
    setBusyIds((previous) => new Set([...previous, sessionId]))
    let finished = false
    try {
      for await (const event of streamChat(
        run.path,
        run.payload,
        controller.signal,
      )) {
        setConnection('connected')
        if (event.event === 'error') throw new Error(event.data.detail)
        if (event.event === 'status') {
          updateMessages(sessionId, (messages) =>
            messages.map((message) => {
              if (message.id === assistantId)
                return {
                  ...message,
                  progress: event.data.message,
                  threadId: event.data.thread_id,
                }
              if (message.id === userId)
                return { ...message, threadId: event.data.thread_id }
              return message
            }),
          )
        } else if (event.event === 'delta') {
          updateMessages(sessionId, (messages) =>
            messages.map((message) =>
              message.id === assistantId
                ? {
                    ...message,
                    text: message.text + event.data.content,
                    threadId: event.data.thread_id,
                  }
                : message,
            ),
          )
        } else if (event.event === 'references') {
          updateMessages(sessionId, (messages) =>
            messages.map((message) =>
              message.id === assistantId
                ? { ...message, references: event.data.references }
                : message,
            ),
          )
        } else {
          const result = event.data
          updateMessages(sessionId, (messages) =>
            messages.map((message) => {
              if (message.id === assistantId)
                return finishedMessage(message, result)
              if (message.id === userId)
                return {
                  ...message,
                  id: result.message_id ?? message.id,
                  threadId: result.thread_id,
                  persisted: Boolean(result.message_id),
                }
              if (
                confirmationId &&
                (message.id === confirmationId ||
                  (message.role === 'user' &&
                    message.threadId === result.thread_id))
              ) {
                return { ...message, selectedItems: result.selected_items }
              }
              return message
            }),
          )
          finished = true
          break
        }
      }
      if (!finished) throw new Error('回答连接已中断，请重试或刷新历史消息')
    } catch (error) {
      const stopped = controller.signal.aborted
      const detail = stopped
        ? '已停止接收回答'
        : error instanceof Error
          ? error.message
          : '回答失败，请重试'
      if (!stopped && detail.includes('无法连接后端')) setConnection('offline')
      updateMessages(sessionId, (messages) =>
        messages.map((message) =>
          message.id === assistantId
            ? {
                ...message,
                phase: stopped ? 'stopped' : 'error',
                error: detail,
                progress: undefined,
              }
            : message,
        ),
      )
    } finally {
      runs.current.delete(sessionId)
      setBusyIds((previous) => {
        const next = new Set(previous)
        next.delete(sessionId)
        return next
      })
    }
  }

  function send(query: string): boolean {
    const sessionId = workspace.activeId
    const text = query.trim()
    if (!text || runs.current.has(sessionId) || active.loading) return false
    const userId = newId()
    const assistantId = newId()
    const time = Date.now()
    touchSession(sessionId, text)
    updateMessages(sessionId, (messages) => [
      ...messages,
      { id: userId, role: 'user', text, time, persisted: false },
      {
        id: assistantId,
        role: 'assistant',
        text: '',
        time,
        persisted: false,
        phase: 'streaming',
        progress: '正在理解您的问题',
      },
    ])
    void execute({
      sessionId,
      assistantId,
      userId,
      path: '/api/chat/stream',
      payload: { session_id: sessionId, query: text },
    })
    return true
  }

  function confirm(
    message: Message,
    selections: Record<string, string>,
  ): boolean {
    const sessionId = workspace.activeId
    if (!message.threadId || runs.current.has(sessionId) || active.loading)
      return false
    const assistantId = newId()
    touchSession(sessionId)
    updateMessages(sessionId, (messages) => [
      ...messages,
      {
        id: assistantId,
        role: 'assistant',
        text: '',
        time: Date.now(),
        persisted: false,
        phase: 'streaming',
        progress: '正在恢复原始查询',
        threadId: message.threadId,
      },
    ])
    void execute({
      sessionId,
      assistantId,
      confirmationId: message.id,
      path: '/api/chat/confirm',
      payload: {
        session_id: sessionId,
        thread_id: message.threadId,
        selections,
        stream: true,
      },
    })
    return true
  }

  return {
    sessions: workspace.sessions,
    activeId: workspace.activeId,
    activeSession: workspace.sessions.find(
      (session) => session.id === workspace.activeId,
    ),
    conversation: active,
    connection,
    busy: busyIds.has(workspace.activeId),
    busyIds,
    selectSession,
    newChat,
    send,
    confirm,
    stop: () => runs.current.get(workspace.activeId)?.abort(),
    refresh: () => loadHistory(workspace.activeId),
    loadMore: () =>
      loadHistory(
        workspace.activeId,
        active.messages.filter((message) => message.persisted).length,
      ),
  }
}
