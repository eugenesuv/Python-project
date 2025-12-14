'use client'

import { useState, useEffect } from 'react'
import { ModerationQueueItem, ModerationStatus, ModerationEntityType, Review, Place } from '@/types'
import { moderationAPI, reviewsAPI, placesAPI } from '@/lib/api'

interface ModerationQueueProps {
  queue: ModerationQueueItem[]
  onResolve: () => void
}

export default function ModerationQueue({ queue, onResolve }: ModerationQueueProps) {
  const [selectedItem, setSelectedItem] = useState<ModerationQueueItem | null>(null)
  const [contentPreview, setContentPreview] = useState<Review | Place | null>(null)
  const [loadingPreview, setLoadingPreview] = useState(false)
  const [resolving, setResolving] = useState<number | null>(null)
  const [comment, setComment] = useState('')

  // Загружаем превью контента при выборе элемента
  useEffect(() => {
    if (selectedItem) {
      loadContentPreview(selectedItem)
    }
  }, [selectedItem])

  const loadContentPreview = async (item: ModerationQueueItem) => {
    setLoadingPreview(true)
    try {
      if (item.entity_type === 'review') {
        const review = await reviewsAPI.getById(item.entity_id)
        if (review) {
          setContentPreview(review)
        }
      } else if (item.entity_type === 'place') {
        const place = await placesAPI.getById(item.entity_id)
        if (place) {
          setContentPreview(place)
        }
      }
    } catch (error) {
      console.error('Error loading content preview:', error)
    } finally {
      setLoadingPreview(false)
    }
  }

  const handleResolve = async (item: ModerationQueueItem, status: ModerationStatus) => {
    setResolving(item.id)
    try {
      await moderationAPI.resolve({
        moderation_id: item.id,
        status,
        comment: comment || undefined,
      })
      setComment('')
      setSelectedItem(null)
      setContentPreview(null)
      onResolve()
    } catch (error) {
      console.error('Error resolving moderation:', error)
      alert('Ошибка при обработке модерации')
    } finally {
      setResolving(null)
    }
  }

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleString('ru-RU')
  }

  const getEntityTypeLabel = (type: ModerationEntityType) => {
    switch (type) {
      case 'review':
        return 'Отзыв'
      case 'place':
        return 'Место'
      case 'user':
        return 'Пользователь'
      default:
        return type
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Список очереди */}
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6">
        <h2 className="text-2xl font-bold mb-4 text-gray-900 dark:text-white">
          Очередь модерации ({queue.length})
        </h2>
        
        {queue.length === 0 ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            Очередь пуста
          </div>
        ) : (
          <div className="space-y-3 max-h-[600px] overflow-y-auto">
            {queue.map((item) => (
              <div
                key={item.id}
                onClick={() => setSelectedItem(item)}
                className={`p-4 border rounded-lg cursor-pointer transition-colors ${
                  selectedItem?.id === item.id
                    ? 'border-primary-500 bg-primary-50 dark:bg-primary-900'
                    : 'border-gray-300 dark:border-gray-600 hover:border-primary-300 dark:hover:border-primary-700'
                }`}
              >
                <div className="flex justify-between items-start">
                  <div>
                    <div className="font-semibold text-gray-900 dark:text-white">
                      {getEntityTypeLabel(item.entity_type)} #{item.entity_id}
                    </div>
                    <div className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                      {formatDate(item.created_at)}
                    </div>
                    {item.reason && (
                      <div className="text-sm text-red-600 dark:text-red-400 mt-1">
                        Причина: {item.reason}
                      </div>
                    )}
                  </div>
                  <span
                    className={`px-2 py-1 rounded text-xs font-semibold ${
                      item.status === 'pending'
                        ? 'bg-yellow-100 dark:bg-yellow-900 text-yellow-800 dark:text-yellow-200'
                        : item.status === 'approved'
                        ? 'bg-green-100 dark:bg-green-900 text-green-800 dark:text-green-200'
                        : 'bg-red-100 dark:bg-red-900 text-red-800 dark:text-red-200'
                    }`}
                  >
                    {item.status === 'pending' ? 'Ожидает' : item.status === 'approved' ? 'Одобрено' : 'Отклонено'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Превью и действия */}
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6">
        {selectedItem ? (
          <>
            <h2 className="text-2xl font-bold mb-4 text-gray-900 dark:text-white">
              Превью контента
            </h2>

            {loadingPreview ? (
              <div className="text-center py-8 text-gray-500 dark:text-gray-400">
                Загрузка...
              </div>
            ) : contentPreview ? (
              <div className="space-y-4">
                {/* Превью отзыва */}
                {selectedItem.entity_type === 'review' && 'rating' in contentPreview && (
                  <div className="border border-gray-300 dark:border-gray-600 rounded-lg p-4">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-yellow-500 text-xl">★</span>
                      <span className="font-semibold text-gray-900 dark:text-white">
                        {(contentPreview as Review).rating}/5
                      </span>
                    </div>
                    {(contentPreview as Review).text && (
                      <p className="text-gray-700 dark:text-gray-300 mb-2">
                        {(contentPreview as Review).text}
                      </p>
                    )}
                    {(contentPreview as Review).photos && (contentPreview as Review).photos.length > 0 && (
                      <div className="grid grid-cols-2 gap-2 mt-2">
                        {(contentPreview as Review).photos.map((photo, idx) => (
                          <img
                            key={idx}
                            src={photo}
                            alt={`Photo ${idx + 1}`}
                            className="w-full h-32 object-cover rounded"
                          />
                        ))}
                      </div>
                    )}
                    <div className="text-sm text-gray-500 dark:text-gray-400 mt-2">
                      Место ID: {(contentPreview as Review).place_id}
                    </div>
                  </div>
                )}

                {/* Превью места */}
                {selectedItem.entity_type === 'place' && 'name' in contentPreview && (
                  <div className="border border-gray-300 dark:border-gray-600 rounded-lg p-4">
                    <h3 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
                      {(contentPreview as Place).name}
                    </h3>
                    <p className="text-gray-600 dark:text-gray-400 mb-2">
                      {(contentPreview as Place).city}
                    </p>
                    {(contentPreview as Place).address && (
                      <p className="text-sm text-gray-500 dark:text-gray-400 mb-2">
                        {(contentPreview as Place).address}
                      </p>
                    )}
                    {(contentPreview as Place).description && (
                      <p className="text-gray-700 dark:text-gray-300 mb-2">
                        {(contentPreview as Place).description}
                      </p>
                    )}
                    {(contentPreview as Place).categories && (contentPreview as Place).categories.length > 0 && (
                      <div className="flex flex-wrap gap-2 mt-2">
                        {(contentPreview as Place).categories.map((cat, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded text-sm"
                          >
                            {cat}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Комментарий */}
                <div>
                  <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
                    Комментарий (необязательно)
                  </label>
                  <textarea
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    placeholder="Добавьте комментарий к решению..."
                    className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 dark:text-white bg-white dark:bg-gray-700"
                    rows={3}
                  />
                </div>

                {/* Кнопки действий */}
                <div className="flex gap-3">
                  <button
                    onClick={() => handleResolve(selectedItem, 'approved')}
                    disabled={resolving === selectedItem.id}
                    className="flex-1 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  >
                    {resolving === selectedItem.id ? 'Обработка...' : 'Одобрить'}
                  </button>
                  <button
                    onClick={() => handleResolve(selectedItem, 'rejected')}
                    disabled={resolving === selectedItem.id}
                    className="flex-1 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  >
                    {resolving === selectedItem.id ? 'Обработка...' : 'Отклонить'}
                  </button>
                </div>
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500 dark:text-gray-400">
                Не удалось загрузить превью контента
              </div>
            )}
          </>
        ) : (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            Выберите элемент из очереди для просмотра
          </div>
        )}
      </div>
    </div>
  )
}

