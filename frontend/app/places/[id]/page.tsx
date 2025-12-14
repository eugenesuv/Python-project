'use client'

import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import { Place, Review, ReviewSummary } from '@/types'
import { placesAPI, reviewsAPI } from '@/lib/api'
import ReviewList from '@/components/ReviewList'
import CreateReview from '@/components/CreateReview'

export default function PlacePage() {
  const params = useParams()
  const placeId = parseInt(params.id as string)
  const [place, setPlace] = useState<Place | null>(null)
  const [reviews, setReviews] = useState<Review[]>([])
  const [summary, setSummary] = useState<ReviewSummary | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [placeData, reviewsData, summaryData] = await Promise.all([
          placesAPI.getById(placeId),
          reviewsAPI.getByPlace(placeId),
          reviewsAPI.getSummary(placeId).catch(() => null), // Игнорируем ошибки для суммаризации
        ])
        setPlace(placeData)
        setReviews(reviewsData)
        setSummary(summaryData)
      } catch (error) {
        console.error('Error fetching place:', error)
      } finally {
        setLoading(false)
      }
    }

    if (placeId) {
      fetchData()
    }
  }, [placeId])

  if (loading) {
    return <div className="container mx-auto px-4 py-8">Загрузка...</div>
  }

  if (!place) {
    return <div className="container mx-auto px-4 py-8">Место не найдено</div>
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="max-w-4xl mx-auto">
        <h1 className="text-4xl font-bold mb-4">{place.name}</h1>
        <p className="text-gray-600 mb-2">{place.city}</p>
        {place.address && (
          <p className="text-gray-500 mb-4">{place.address}</p>
        )}
        
        {place.avg_rating && (
          <div className="flex items-center gap-2 mb-4">
            <span className="text-yellow-500 text-2xl">★</span>
            <span className="text-2xl font-semibold">{place.avg_rating.toFixed(1)}</span>
            {place.review_count && (
              <span className="text-gray-500">({place.review_count} отзывов)</span>
            )}
          </div>
        )}

        {place.description && (
          <p className="text-gray-700 mb-6">{place.description}</p>
        )}

        {place.categories.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-6">
            {place.categories.map((cat, idx) => (
              <span
                key={idx}
                className="px-3 py-1 bg-primary-100 text-primary-700 rounded-full"
              >
                {cat}
              </span>
            ))}
          </div>
        )}

        {summary && (summary.summary || summary.pros.length > 0 || summary.cons.length > 0) && (
          <div className="mt-8 mb-8 bg-gray-50 rounded-lg p-6">
            <h2 className="text-2xl font-bold mb-4">Сводка отзывов</h2>
            {summary.summary && (
              <p className="text-gray-700 mb-4">{summary.summary}</p>
            )}
            <div className="grid md:grid-cols-2 gap-4">
              {summary.pros.length > 0 && (
                <div>
                  <h3 className="font-semibold text-green-700 mb-2">Плюсы:</h3>
                  <ul className="list-disc list-inside space-y-1 text-gray-700">
                    {summary.pros.map((pro, idx) => (
                      <li key={idx}>{pro}</li>
                    ))}
                  </ul>
                </div>
              )}
              {summary.cons.length > 0 && (
                <div>
                  <h3 className="font-semibold text-red-700 mb-2">Минусы:</h3>
                  <ul className="list-disc list-inside space-y-1 text-gray-700">
                    {summary.cons.map((con, idx) => (
                      <li key={idx}>{con}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="mt-8">
          <h2 className="text-2xl font-bold mb-4">Отзывы</h2>
          <CreateReview placeId={placeId} onReviewCreated={async () => {
            const [reviewsData, summaryData] = await Promise.all([
              reviewsAPI.getByPlace(placeId),
              reviewsAPI.getSummary(placeId).catch(() => null),
            ])
            setReviews(reviewsData)
            setSummary(summaryData)
          }} />
          <ReviewList reviews={reviews} />
        </div>
      </div>
    </div>
  )
}

