'use client'

import { Place } from '@/types'
import Link from 'next/link'
import { useEffect, useRef } from 'react'
import { eventsAPI } from '@/lib/api'

interface PlaceListProps {
  places: Place[]
}

export default function PlaceList({ places }: PlaceListProps) {
  const viewedPlaces = useRef<Set<number>>(new Set())

  useEffect(() => {
    // Автоматическая запись view событий для всех мест в списке
    const recordViewEvents = async () => {
      for (const place of places) {
        // Записываем view только один раз для каждого места
        if (!viewedPlaces.current.has(place.id)) {
          viewedPlaces.current.add(place.id)
          try {
            await eventsAPI.recordEvent(place.id, {
              place_id: place.id,
              type: 'view',
            })
          } catch (error) {
            // Игнорируем ошибки при записи событий, чтобы не нарушать UX
            console.error('Failed to record view event:', error)
          }
        }
      }
    }

    if (places.length > 0) {
      recordViewEvents()
    }
  }, [places])

  const handleClick = async (placeId: number) => {
    try {
      await eventsAPI.recordEvent(placeId, {
        place_id: placeId,
        type: 'click',
      })
    } catch (error) {
      // Игнорируем ошибки при записи событий
      console.error('Failed to record click event:', error)
    }
  }

  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6 h-[600px] flex flex-col">
      <h2 className="text-2xl font-bold mb-4 text-gray-900 dark:text-white">
        Рекомендуемые места
      </h2>
      
      {places.length === 0 ? (
        <div className="flex-1 flex items-center justify-center text-gray-500 dark:text-gray-400 text-center">
          <div>
            <p className="mb-2">Здесь будут отображаться места,</p>
            <p>рекомендованные AI в ответе на ваш запрос</p>
          </div>
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto space-y-4">
          {places.map((place) => (
            <Link
              key={place.id}
              href={`/places/${place.id}`}
              onClick={() => handleClick(place.id)}
              className="block p-4 border border-gray-200 dark:border-gray-700 rounded-lg hover:shadow-md transition-shadow bg-white dark:bg-gray-700"
            >
              <h3 className="text-xl font-semibold mb-2 text-gray-900 dark:text-white">
                {place.name}
              </h3>
              <p className="text-gray-600 dark:text-gray-300 mb-2">{place.city}</p>
              {place.address && (
                <p className="text-sm text-gray-500 dark:text-gray-400 mb-2">
                  {place.address}
                </p>
              )}
              {place.categories && place.categories.length > 0 && (
                <div className="flex flex-wrap gap-2 mb-2">
                  {place.categories.map((cat, idx) => (
                    <span
                      key={idx}
                      className="px-2 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded text-sm"
                    >
                      {cat}
                    </span>
                  ))}
                </div>
              )}
              {place.avg_rating && (
                <div className="flex items-center gap-2">
                  <span className="text-yellow-500">★</span>
                  <span className="font-semibold text-gray-900 dark:text-white">
                    {place.avg_rating.toFixed(1)}
                  </span>
                  {place.review_count && (
                    <span className="text-gray-500 dark:text-gray-400 text-sm">
                      ({place.review_count} отзывов)
                    </span>
                  )}
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

