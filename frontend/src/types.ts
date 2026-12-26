export type AnswerType = 'answer' | 'clarification' | 'not_found' | 'no_context'

export interface Reference {
  id: number
  source: string | null
  title: string | null
  file_title: string | null
  item_name: string | null
  chunk_id: number | string | null
  url: string | null
}

export interface ChatResponse {
  status: 'completed' | 'waiting_confirmation'
  session_id: string
  thread_id: string
  message_id: string | null
  assistant_message_id: string | null
  answer_type: AnswerType
  answer: string
  item_names: string[]
  candidate_items: string[]
  candidate_groups: Record<string, string[]>
  selected_items: Record<string, string>
  unmatched_items: string[]
  references: Reference[]
}

export interface HistoryMessage {
  message_id: string
  thread_id: string | null
  role: 'user' | 'assistant'
  text: string
  ts: number
  answer_type: AnswerType | null
  item_names: string[] | null
  candidate_items: string[] | null
  candidate_groups: Record<string, string[]> | null
  selected_items: Record<string, string> | null
  unmatched_items: string[] | null
  references: Reference[] | null
}

export interface HistoryResponse {
  session_id: string
  messages: HistoryMessage[]
  limit: number
  offset: number
  has_more: boolean
}

export interface ImportResponse {
  status: 'completed'
  task_id: string
  file_name: string
  file_title: string
  item_name: string
  chunk_count: number
}

export type StreamEvent =
  | { event: 'status'; data: { thread_id: string; message: string } }
  | { event: 'delta'; data: { thread_id: string; content: string } }
  | {
      event: 'references'
      data: { thread_id: string; references: Reference[] }
    }
  | { event: 'clarification' | 'done'; data: ChatResponse }
  | {
      event: 'error'
      data: { thread_id: string; status_code: number; detail: string }
    }

export interface Session {
  id: string
  title: string
  updatedAt: number
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  text: string
  time: number
  persisted: boolean
  threadId?: string | null
  answerType?: AnswerType | null
  references?: Reference[]
  candidateItems?: string[]
  candidateGroups?: Record<string, string[]>
  selectedItems?: Record<string, string>
  unmatchedItems?: string[]
  progress?: string
  phase?: 'streaming' | 'error' | 'stopped'
  error?: string
}
