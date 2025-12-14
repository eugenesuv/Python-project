import axios from 'axios'
import { Place, Review, ReviewSummary, ChatResponse, Event, EventCreate, EventType, ModerationQueueItem, ModerationResolve, ModerationStatus } from '@/types'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Добавляем токен в запросы если есть
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Обработка ошибок ответов
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Логируем ошибки для отладки
    if (error.response) {
      console.error('API Error Response:', {
        status: error.response.status,
        data: error.response.data,
        url: error.config?.url,
      })
      // Для ошибок чата, логируем детали
      if (error.config?.url?.includes('/chat/')) {
        console.error('Chat API Error Details:', {
          message: error.response.data?.detail || error.response.data?.message || 'Unknown error',
          status: error.response.status,
        })
      }
    } else if (error.request) {
      console.error('API Error Request:', {
        message: 'No response received',
        url: error.config?.url,
      })
    } else {
      console.error('API Error:', error.message)
    }
    return Promise.reject(error)
  }
)

export const authAPI = {
  signup: async (email: string, password: string) => {
    const response = await api.post('/auth/signup', { email, password })
    return response.data
  },
  login: async (email: string, password: string) => {
    const formData = new FormData()
    formData.append('username', email)
    formData.append('password', password)
    const response = await api.post('/auth/login', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    if (response.data.access_token) {
      localStorage.setItem('access_token', response.data.access_token)
    }
    return response.data
  },
  logout: () => {
    localStorage.removeItem('access_token')
  },
  getMe: async () => {
    const response = await api.get('/auth/me')
    return response.data
  },
}

export const placesAPI = {
  search: async (params: {
    query?: string
    city?: string
    categories?: string[]
    price_range?: string
    min_rating?: number
    limit?: number
    offset?: number
  }): Promise<Place[]> => {
    // Преобразуем массив категорий в строку с запятыми для API
    const apiParams: any = { ...params }
    if (apiParams.categories && Array.isArray(apiParams.categories) && apiParams.categories.length > 0) {
      apiParams.categories = apiParams.categories.join(',')
    } else {
      delete apiParams.categories
    }
    const response = await api.get('/places/search', { params: apiParams })
    return response.data
  },
  getById: async (id: number): Promise<Place> => {
    const response = await api.get(`/places/${id}`)
    return response.data
  },
  getRecommendations: async (limit: number = 10): Promise<Place[]> => {
    const response = await api.get('/places/recommendations/personal', {
      params: { limit },
    })
    return response.data
  },
}

export const reviewsAPI = {
  create: async (review: {
    place_id: number
    rating: number
    text?: string
    photos?: string[]
  }): Promise<Review> => {
    const response = await api.post('/reviews', review)
    return response.data
  },
  getById: async (reviewId: number): Promise<Review> => {
    const response = await api.get(`/reviews/${reviewId}`)
    return response.data
  },
  getByPlace: async (placeId: number): Promise<Review[]> => {
    const response = await api.get(`/reviews/place/${placeId}`)
    return response.data
  },
  getSummary: async (placeId: number): Promise<ReviewSummary> => {
    const response = await api.get(`/places/${placeId}/reviews/summary`)
    return response.data
  },
  upload: async (file: File, onProgress?: (progress: number) => void): Promise<string> => {
    const formData = new FormData()
    formData.append('file', file)
    
    const response = await api.post('/reviews/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const progress = Math.round((progressEvent.loaded * 100) / progressEvent.total)
          onProgress(progress)
        }
      },
    })
    
    // Возвращаем полный URL
    const fileUrl = response.data.url
    const fullUrl = fileUrl.startsWith('http') 
      ? fileUrl 
      : `${API_URL}${fileUrl}`
    
    return fullUrl
  },
}

export const chatAPI = {
  sendMessage: async (
    message: string,
    conversationId?: number
  ): Promise<ChatResponse> => {
    const response = await api.post('/chat/', {
      message,
      conversation_id: conversationId,
    })
    return response.data
  },
}

export const eventsAPI = {
  recordEvent: async (placeId: number, event: EventCreate): Promise<Event> => {
    const response = await api.post(`/places/${placeId}/events`, event)
    return response.data
  },
  getPlaceEvents: async (
    placeId: number,
    eventType?: EventType
  ): Promise<Event[]> => {
    const params = eventType ? { event_type: eventType } : {}
    const response = await api.get(`/places/${placeId}/events`, { params })
    return response.data
  },
}

export const moderationAPI = {
  getQueue: async (params?: {
    entity_type?: string
    status?: string
    limit?: number
  }): Promise<ModerationQueueItem[]> => {
    const response = await api.get('/moderation/queue', { params })
    return response.data
  },
  resolve: async (resolveData: ModerationResolve): Promise<void> => {
    await api.post('/moderation/resolve', resolveData)
  },
}

