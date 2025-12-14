'use client'

import { useState } from 'react'
import { Review } from '@/types'

interface ReviewListProps {
  reviews: Review[]
}

export default function ReviewList({ reviews }: ReviewListProps) {
  const [lightboxImage, setLightboxImage] = useState<string | null>(null)
  const [lightboxIndex, setLightboxIndex] = useState(0)
  const [currentReviewPhotos, setCurrentReviewPhotos] = useState<string[]>([])

  if (reviews.length === 0) {
    return <p className="text-gray-500">Пока нет отзывов</p>
  }

  const openLightbox = (photoUrl: string, photos: string[], index: number) => {
    setLightboxImage(photoUrl)
    setLightboxIndex(index)
    setCurrentReviewPhotos(photos)
  }

  const closeLightbox = () => {
    setLightboxImage(null)
    setCurrentReviewPhotos([])
  }

  const navigateLightbox = (direction: 'prev' | 'next') => {
    if (currentReviewPhotos.length === 0) return
    
    if (direction === 'prev') {
      const newIndex = lightboxIndex > 0 ? lightboxIndex - 1 : currentReviewPhotos.length - 1
      setLightboxIndex(newIndex)
      setLightboxImage(currentReviewPhotos[newIndex])
    } else {
      const newIndex = lightboxIndex < currentReviewPhotos.length - 1 ? lightboxIndex + 1 : 0
      setLightboxIndex(newIndex)
      setLightboxImage(currentReviewPhotos[newIndex])
    }
  }

  return (
    <>
      <div className="space-y-4 mt-4">
        {reviews.map((review) => (
          <div key={review.id} className="border border-gray-200 rounded-lg p-4">
            <div className="flex items-center gap-2 mb-2">
              <div className="flex">
                {[...Array(5)].map((_, i) => (
                  <span
                    key={i}
                    className={i < review.rating ? 'text-yellow-500' : 'text-gray-300'}
                  >
                    ★
                  </span>
                ))}
              </div>
              <span className="text-sm text-gray-500">
                {new Date(review.created_at).toLocaleDateString('ru-RU')}
              </span>
            </div>
            {review.text && <p className="text-gray-700">{review.text}</p>}
            {review.photos && review.photos.length > 0 && (
              <div className="mt-4">
                <div className="grid grid-cols-3 gap-2">
                  {review.photos.map((photo, idx) => (
                    <div
                      key={idx}
                      className="relative aspect-square cursor-pointer group overflow-hidden rounded-lg"
                      onClick={() => openLightbox(photo, review.photos, idx)}
                    >
                      <img
                        src={photo}
                        alt={`Photo ${idx + 1}`}
                        className="w-full h-full object-cover transition-transform duration-200 group-hover:scale-105"
                      />
                      <div className="absolute inset-0 bg-black bg-opacity-0 group-hover:bg-opacity-20 transition-opacity duration-200" />
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Lightbox */}
      {lightboxImage && (
        <div
          className="fixed inset-0 bg-black bg-opacity-90 z-50 flex items-center justify-center"
          onClick={closeLightbox}
        >
          <div className="relative max-w-7xl max-h-full p-4" onClick={(e) => e.stopPropagation()}>
            <button
              onClick={closeLightbox}
              className="absolute top-4 right-4 text-white text-4xl hover:text-gray-300 z-10"
            >
              ×
            </button>
            
            {currentReviewPhotos.length > 1 && (
              <>
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    navigateLightbox('prev')
                  }}
                  className="absolute left-4 top-1/2 transform -translate-y-1/2 text-white text-4xl hover:text-gray-300 z-10"
                >
                  ‹
                </button>
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    navigateLightbox('next')
                  }}
                  className="absolute right-4 top-1/2 transform -translate-y-1/2 text-white text-4xl hover:text-gray-300 z-10"
                >
                  ›
                </button>
              </>
            )}
            
            <img
              src={lightboxImage}
              alt="Lightbox"
              className="max-w-full max-h-[90vh] object-contain"
            />
          </div>
        </div>
      )}
    </>
  )
}

