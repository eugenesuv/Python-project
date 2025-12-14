'use client'

import { useState } from 'react'
import ChatInterface from '@/components/ChatInterface'
import PlaceList from '@/components/PlaceList'
import { Place } from '@/types'

export default function Home() {
  const [recommendedPlaces, setRecommendedPlaces] = useState<Place[]>([])

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-4xl font-bold text-center mb-8 text-gray-900 dark:text-white">
          Найди идеальное место для отдыха
        </h1>
        <p className="text-center text-gray-600 dark:text-gray-300 mb-8">
          Просто опиши, что ты ищешь, и получи персональные рекомендации
        </p>
        
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div>
            <ChatInterface onPlacesReceived={setRecommendedPlaces} />
          </div>
          <div>
            <PlaceList places={recommendedPlaces} />
          </div>
        </div>
      </div>
    </div>
  )
}

