'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { ModerationQueueItem, ModerationEntityType, ModerationStatus, User } from '@/types'
import { moderationAPI, authAPI } from '@/lib/api'
import ModerationQueue from '@/components/ModerationQueue'

export default function ModerationPage() {
  const router = useRouter()
  const [queue, setQueue] = useState<ModerationQueueItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [user, setUser] = useState<User | null>(null)
  
  // Фильтры
  const [entityTypeFilter, setEntityTypeFilter] = useState<ModerationEntityType | 'all'>('all')
  const [statusFilter, setStatusFilter] = useState<ModerationStatus | 'all'>('pending')

  useEffect(() => {
    checkAuth()
  }, [])

  useEffect(() => {
    if (user) {
      loadQueue()
    }
  }, [user, entityTypeFilter, statusFilter])

  const checkAuth = async () => {
    try {
      const userData = await authAPI.getMe()
      setUser(userData)
      
      // Проверяем, что пользователь модератор или админ
      if (userData.role !== 'moderator' && userData.role !== 'admin') {
        router.push('/')
        return
      }
    } catch (error) {
      console.error('Auth error:', error)
      router.push('/login')
    }
  }

  const loadQueue = async () => {
    try {
      setLoading(true)
      setError('')
      
      const params: any = {}
      if (entityTypeFilter !== 'all') {
        params.entity_type = entityTypeFilter
      }
      if (statusFilter !== 'all') {
        params.status = statusFilter
      }
      
      const data = await moderationAPI.getQueue(params)
      setQueue(data)
    } catch (err: any) {
      console.error('Error loading moderation queue:', err)
      let errorMessage = 'Ошибка загрузки очереди модерации'
      
      if (err.response) {
        if (err.response.status === 403) {
          errorMessage = 'У вас нет прав доступа к модерации'
          router.push('/')
        } else {
          errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`
        }
      } else if (err.request) {
        errorMessage = 'Не удалось подключиться к серверу. Проверьте, что бэкенд запущен на http://localhost:8000'
      } else {
        errorMessage = err.message || 'Неизвестная ошибка'
      }
      
      setError(errorMessage)
    } finally {
      setLoading(false)
    }
  }

  const handleResolve = () => {
    loadQueue()
  }

  const getEntityTypeLabel = (type: ModerationEntityType | 'all') => {
    switch (type) {
      case 'review':
        return 'Отзывы'
      case 'place':
        return 'Места'
      case 'user':
        return 'Пользователи'
      case 'all':
        return 'Все типы'
      default:
        return type
    }
  }

  const getStatusLabel = (status: ModerationStatus | 'all') => {
    switch (status) {
      case 'pending':
        return 'Ожидают'
      case 'approved':
        return 'Одобренные'
      case 'rejected':
        return 'Отклоненные'
      case 'all':
        return 'Все статусы'
      default:
        return status
    }
  }

  if (!user) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="text-center">Проверка доступа...</div>
      </div>
    )
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="max-w-7xl mx-auto">
        <h1 className="text-4xl font-bold mb-8 text-gray-900 dark:text-white">
          Модерация контента
        </h1>

        {/* Фильтры */}
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6 mb-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                Тип сущности
              </label>
              <select
                value={entityTypeFilter}
                onChange={(e) => setEntityTypeFilter(e.target.value as ModerationEntityType | 'all')}
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 dark:text-white bg-white dark:bg-gray-700"
              >
                <option value="all">Все типы</option>
                <option value="review">Отзывы</option>
                <option value="place">Места</option>
                <option value="user">Пользователи</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                Статус
              </label>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as ModerationStatus | 'all')}
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 dark:text-white bg-white dark:bg-gray-700"
              >
                <option value="all">Все статусы</option>
                <option value="pending">Ожидают</option>
                <option value="approved">Одобренные</option>
                <option value="rejected">Отклоненные</option>
              </select>
            </div>
          </div>
        </div>

        {/* Сообщения об ошибках */}
        {error && (
          <div className="mb-4 p-4 bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-200 rounded-lg">
            <div className="font-semibold mb-2">Ошибка</div>
            <div>{error}</div>
          </div>
        )}

        {/* Загрузка */}
        {loading && (
          <div className="text-center py-8">
            <p className="text-gray-600 dark:text-gray-400">Загрузка очереди модерации...</p>
          </div>
        )}

        {/* Очередь модерации */}
        {!loading && (
          <ModerationQueue queue={queue} onResolve={handleResolve} />
        )}
      </div>
    </div>
  )
}

