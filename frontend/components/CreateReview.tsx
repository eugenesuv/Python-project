'use client'

import { useState, useRef } from 'react'
import { reviewsAPI } from '@/lib/api'

interface CreateReviewProps {
  placeId: number
  onReviewCreated: () => void
}

interface UploadedPhoto {
  url: string
  file: File
  progress: number
  uploading: boolean
}

export default function CreateReview({ placeId, onReviewCreated }: CreateReviewProps) {
  const [rating, setRating] = useState(5)
  const [text, setText] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [photos, setPhotos] = useState<UploadedPhoto[]>([])
  const [uploading, setUploading] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files
    if (!files || files.length === 0) return

    const newPhotos: UploadedPhoto[] = []
    
    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      
      // Проверка типа файла
      if (!file.type.startsWith('image/')) {
        alert(`Файл ${file.name} не является изображением`)
        continue
      }
      
      // Проверка размера (10 MB)
      if (file.size > 10 * 1024 * 1024) {
        alert(`Файл ${file.name} слишком большой (максимум 10 MB)`)
        continue
      }
      
      // Проверка количества фото (максимум 10)
      if (photos.length + newPhotos.length >= 10) {
        alert('Максимум 10 фотографий на отзыв')
        break
      }
      
      const photo: UploadedPhoto = {
        url: URL.createObjectURL(file),
        file,
        progress: 0,
        uploading: true,
      }
      newPhotos.push(photo)
    }
    
    setPhotos([...photos, ...newPhotos])
    setUploading(true)
    
    // Загружаем файлы
    for (let i = 0; i < newPhotos.length; i++) {
      const photoIndex = photos.length + i
      try {
        const url = await reviewsAPI.upload(newPhotos[i].file, (progress) => {
          setPhotos((prev) => {
            const updated = [...prev]
            updated[photoIndex] = { ...updated[photoIndex], progress }
            return updated
          })
        })
        
        setPhotos((prev) => {
          const updated = [...prev]
          updated[photoIndex] = { ...updated[photoIndex], url, uploading: false, progress: 100 }
          return updated
        })
      } catch (error: any) {
        alert(`Ошибка при загрузке ${newPhotos[i].file.name}: ${error.response?.data?.detail || error.message}`)
        setPhotos((prev) => prev.filter((_, idx) => idx !== photoIndex))
      }
    }
    
    setUploading(false)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const removePhoto = (index: number) => {
    setPhotos((prev) => {
      const updated = [...prev]
      const photo = updated[index]
      if (photo.url.startsWith('blob:')) {
        URL.revokeObjectURL(photo.url)
      }
      return updated.filter((_, idx) => idx !== index)
    })
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    
    const token = localStorage.getItem('access_token')
    if (!token) {
      alert('Необходимо войти в систему для создания отзыва')
      return
    }

    // Проверяем, что все фото загружены
    const notUploaded = photos.filter(p => p.uploading)
    if (notUploaded.length > 0) {
      alert('Пожалуйста, дождитесь завершения загрузки всех фотографий')
      return
    }

    setIsSubmitting(true)
    try {
      await reviewsAPI.create({
        place_id: placeId,
        rating,
        text: text || undefined,
        photos: photos.map(p => p.url),
      })
      setText('')
      setRating(5)
      setPhotos([])
      onReviewCreated()
    } catch (error: any) {
      if (error.response?.status === 401) {
        alert('Необходимо войти в систему')
      } else {
        alert('Ошибка при создании отзыва')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="mb-6 p-4 border border-gray-200 rounded-lg">
      <h3 className="text-lg font-semibold mb-4">Оставить отзыв</h3>
      
      <div className="mb-4">
        <label className="block mb-2">Рейтинг</label>
        <div className="flex gap-1">
          {[1, 2, 3, 4, 5].map((star) => (
            <button
              key={star}
              type="button"
              onClick={() => setRating(star)}
              className={`text-2xl ${
                star <= rating ? 'text-yellow-500' : 'text-gray-300'
              } hover:text-yellow-400`}
            >
              ★
            </button>
          ))}
        </div>
      </div>

      <div className="mb-4">
        <label className="block mb-2">Текст отзыва</label>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
          rows={4}
          placeholder="Опишите ваши впечатления..."
        />
      </div>

      <div className="mb-4">
        <label className="block mb-2">Фотографии (максимум 10)</label>
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          multiple
          onChange={handleFileSelect}
          disabled={uploading || photos.length >= 10}
          className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-primary-50 file:text-primary-700 hover:file:bg-primary-100 disabled:opacity-50"
        />
        
        {photos.length > 0 && (
          <div className="mt-4 grid grid-cols-3 gap-4">
            {photos.map((photo, index) => (
              <div key={index} className="relative group">
                <div className="aspect-square relative overflow-hidden rounded-lg border border-gray-200">
                  <img
                    src={photo.url}
                    alt={`Preview ${index + 1}`}
                    className="w-full h-full object-cover"
                  />
                  {photo.uploading && (
                    <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
                      <div className="text-center">
                        <div className="text-white text-sm mb-2">{photo.progress}%</div>
                        <div className="w-32 bg-gray-200 rounded-full h-2">
                          <div
                            className="bg-primary-600 h-2 rounded-full transition-all duration-300"
                            style={{ width: `${photo.progress}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => removePhoto(index)}
                  disabled={photo.uploading}
                  className="absolute top-2 right-2 bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity disabled:opacity-0"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <button
        type="submit"
        disabled={isSubmitting || uploading}
        className="px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:bg-gray-300"
      >
        {isSubmitting ? 'Отправка...' : uploading ? 'Загрузка фото...' : 'Отправить отзыв'}
      </button>
    </form>
  )
}

