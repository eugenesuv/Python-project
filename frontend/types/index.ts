export interface Place {
  id: number
  name: string
  city: string
  address?: string
  geo_point?: { lat: number; lng: number }
  categories: string[]
  tags: string[]
  price_range?: string
  hours_json?: Record<string, string>
  description?: string
  avg_rating?: number
  review_count?: number
}

export interface Review {
  id: number
  place_id: number
  user_id?: number
  rating: number
  text?: string
  photos: string[]
  is_public: boolean
  created_at: string
}

export interface ReviewSummary {
  summary: string
  pros: string[]
  cons: string[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  text: string
  timestamp: Date
}

export interface ChatResponse {
  response: string
  conversation_id: number
  recommended_places: Place[]
  explanation?: string
}

export interface User {
  id: number
  email: string
  role: 'guest' | 'user' | 'moderator' | 'admin'
  is_active: boolean
  created_at: string
}

export type EventType = 'view' | 'click' | 'save' | 'share'

export interface Event {
  id: number
  user_id?: number
  place_id: number
  type: EventType
  ts: string
}

export interface EventCreate {
  place_id: number
  type: EventType
}

export interface EventAnalytics {
  place_id: number
  event_type: EventType
  count: number
  unique_users: number
}

export type ModerationStatus = 'pending' | 'approved' | 'rejected'

export type ModerationEntityType = 'review' | 'place' | 'user'

export interface ModerationQueueItem {
  id: number
  entity_type: ModerationEntityType
  entity_id: number
  reason?: string
  status: ModerationStatus
  created_at: string
  reviewed_by?: number
  reviewed_at?: string
}

export interface ModerationResolve {
  moderation_id: number
  status: ModerationStatus
  comment?: string
}

