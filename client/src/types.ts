export type RetrievalMethod =
  | 'gemini_agent'
  | 'seed_cache'
  | 'hybrid_semantic'
  | 'lexical_bm25'
  | 'abstain'
  | 'empty'
  | 'error'

export interface SourceCitationData {
  id: string
  surah_name: string
  surah_no: number
  ayah_no: number
  reference: string
  text_tr: string
  score: number
  matched_words: string[]
}

export interface ChatResponse {
  answer: string
  reference: string | null
  method: RetrievalMethod
  abstained: boolean
  confidence: number
  sources: SourceCitationData[]
  latency_ms: number
  request_id?: string | null
  tool_calls?: string[]
  cache_hit?: boolean
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  timestamp: string
  verse_count: number
  embedding_enabled: boolean
  reranker_enabled?: boolean
  agent_enabled?: boolean
  embedding_model: string
  reranker_model?: string
  gemini_model?: string
  embeddings_mode: string
  llm_calls_enabled: boolean
  abstain_threshold: number
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: SourceCitationData[]
  abstained?: boolean
  lowConfidence?: boolean
  method?: RetrievalMethod
  latencyMs?: number
  timestamp: number
}
