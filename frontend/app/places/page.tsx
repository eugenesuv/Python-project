'use client'

import { useState, useEffect, useMemo } from 'react'
import { Place } from '@/types'
import { placesAPI } from '@/lib/api'
import Link from 'next/link'
import PlaceFilters from '@/components/PlaceFilters'
import Pagination from '@/components/Pagination'

type SortOption = 'rating' | 'popularity' | 'date' | 'name'

const ITEMS_PER_PAGE = 12

export default function PlacesPage() {
  const [allPlaces, setAllPlaces] = useState<Place[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<SortOption>('rating')
  const [currentPage, setCurrentPage] = useState(1)
  
  // Фильтры
  const [filters, setFilters] = useState({
    categories: [] as string[],
    priceRange: null as string | null,
    minRating: null as number | null,
    city: '',
  })

  // Доступные категории и города (для фильтров)
  const [availableCategories, setAvailableCategories] = useState<string[]>([])
  const [availableCities, setAvailableCities] = useState<string[]>([])
  const [allPlacesForSuggestions, setAllPlacesForSuggestions] = useState<Place[]>([])

  // Загрузка всех мест для получения категорий и городов
  useEffect(() => {
    loadAllPlacesForMetadata()
  }, [])

  // Загрузка мест с фильтрами
  useEffect(() => {
    loadPlaces()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchQuery, filters])

  const loadAllPlacesForMetadata = async () => {
    try {
      const data = await placesAPI.search({
        limit: 10000, // Получаем все места для метаданных
      })
      
      // Сохраняем для автодополнения
      setAllPlacesForSuggestions(data || [])
      
      // Извлекаем уникальные категории
      const categoriesSet = new Set<string>()
      const citiesSet = new Set<string>()
      
      if (data && Array.isArray(data)) {
        data.forEach((place) => {
          if (place.categories && Array.isArray(place.categories)) {
            place.categories.forEach((cat) => categoriesSet.add(cat))
          }
          if (place.city) citiesSet.add(place.city)
        })
      }
      
      setAvailableCategories(Array.from(categoriesSet).sort())
      setAvailableCities(Array.from(citiesSet).sort())
    } catch (err) {
      console.error('Error loading metadata:', err)
      // Не показываем ошибку пользователю для метаданных, только в консоль
    }
  }

  const loadPlaces = async () => {
    try {
      setLoading(true)
      setError('')
      setCurrentPage(1) // Сбрасываем на первую страницу при новом поиске
      
      console.log('Loading places with params:', {
        query: searchQuery || undefined,
        city: filters.city || undefined,
        categories: filters.categories.length > 0 ? filters.categories : undefined,
        price_range: filters.priceRange || undefined,
        min_rating: filters.minRating || undefined,
      })
      
      const data = await placesAPI.search({
        query: searchQuery || undefined,
        city: filters.city || undefined,
        categories: filters.categories.length > 0 ? filters.categories : undefined,
        price_range: filters.priceRange || undefined,
        min_rating: filters.minRating || undefined,
        limit: 10000, // Получаем все результаты для клиентской сортировки и пагинации
      })
      
      console.log('Places loaded:', data?.length || 0, 'items')
      setAllPlaces(data || [])
    } catch (err: any) {
      console.error('Error loading places:', err)
      let errorMessage = 'Ошибка загрузки мест'
      
      if (err.response) {
        // Сервер ответил с ошибкой
        errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`
      } else if (err.request) {
        // Запрос был сделан, но ответа не получено
        errorMessage = 'Не удалось подключиться к серверу. Проверьте, что бэкенд запущен на http://localhost:8000'
      } else {
        // Что-то другое
        errorMessage = err.message || 'Неизвестная ошибка'
      }
      
      setError(errorMessage)
      setAllPlaces([]) // Очищаем места при ошибке
    } finally {
      setLoading(false)
    }
  }

  // Сортировка мест
  const sortedPlaces = useMemo(() => {
    const sorted = [...allPlaces]
    
    switch (sortBy) {
      case 'rating':
        sorted.sort((a, b) => {
          const ratingA = a.avg_rating || 0
          const ratingB = b.avg_rating || 0
          if (ratingA !== ratingB) return ratingB - ratingA
          return (b.review_count || 0) - (a.review_count || 0)
        })
        break
      case 'popularity':
        sorted.sort((a, b) => {
          const reviewsA = a.review_count || 0
          const reviewsB = b.review_count || 0
          if (reviewsA !== reviewsB) return reviewsB - reviewsA
          return (b.avg_rating || 0) - (a.avg_rating || 0)
        })
        break
      case 'date':
        // Сортировка по дате создания (если есть в данных)
        // Поскольку в Place нет created_at, сортируем по ID (предполагаем, что больший ID = новее)
        sorted.sort((a, b) => b.id - a.id)
        break
      case 'name':
        sorted.sort((a, b) => a.name.localeCompare(b.name, 'ru'))
        break
    }
    
    return sorted
  }, [allPlaces, sortBy])

  // Пагинация
  const totalPages = Math.ceil(sortedPlaces.length / ITEMS_PER_PAGE)
  const paginatedPlaces = useMemo(() => {
    const start = (currentPage - 1) * ITEMS_PER_PAGE
    const end = start + ITEMS_PER_PAGE
    return sortedPlaces.slice(start, end)
  }, [sortedPlaces, currentPage])

  // Автодополнение для поиска
  const [searchSuggestions, setSearchSuggestions] = useState<string[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)

  const handleSearchInputChange = (value: string) => {
    setSearchQuery(value)
    
    // Используем все места для автодополнения (из метаданных)
    const placesToSearch = allPlacesForSuggestions.length > 0 
      ? allPlacesForSuggestions 
      : allPlaces
    
    if (value.length > 2 && placesToSearch.length > 0) {
      // Генерируем предложения на основе названий мест
      const suggestions = placesToSearch
        .filter((place) =>
          place.name.toLowerCase().includes(value.toLowerCase())
        )
        .map((place) => place.name)
        .slice(0, 5)
      setSearchSuggestions(suggestions)
      setShowSuggestions(suggestions.length > 0)
    } else {
      setSearchSuggestions([])
      setShowSuggestions(false)
    }
  }

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setShowSuggestions(false)
    loadPlaces()
  }

  const handleSuggestionClick = (suggestion: string) => {
    setSearchQuery(suggestion)
    setShowSuggestions(false)
    loadPlaces()
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-4xl font-bold mb-8 text-gray-900 dark:text-white">Места для отдыха</h1>

        {/* Форма поиска с автодополнением */}
        <form onSubmit={handleSearchSubmit} className="mb-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6">
          <div className="relative mb-4">
            <label className="block mb-2 font-semibold text-gray-700 dark:text-gray-300">Поиск</label>
            <div className="relative">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => handleSearchInputChange(e.target.value)}
                onFocus={() => searchQuery.length > 2 && setShowSuggestions(true)}
                onBlur={() => setTimeout(() => setShowSuggestions(false), 200)}
                placeholder="Название или описание..."
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 dark:text-white bg-white dark:bg-gray-700 placeholder-gray-400 dark:placeholder-gray-500"
              />
              {showSuggestions && searchSuggestions.length > 0 && (
                <div className="absolute z-10 w-full mt-1 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-600 rounded-lg shadow-lg max-h-60 overflow-auto">
                  {searchSuggestions.map((suggestion, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => handleSuggestionClick(suggestion)}
                      className="w-full text-left px-4 py-2 hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-900 dark:text-white"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
          <button
            type="submit"
            className="px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            Найти
          </button>
        </form>

        {/* Фильтры */}
        <PlaceFilters
          filters={filters}
          onFiltersChange={setFilters}
          availableCategories={availableCategories}
          availableCities={availableCities}
        />

        {/* Сортировка */}
        <div className="mb-6 bg-white dark:bg-gray-800 rounded-lg shadow-lg p-4">
          <div className="flex items-center gap-4">
            <label className="font-semibold text-gray-700 dark:text-gray-300">Сортировать по:</label>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortOption)}
              className="px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 dark:text-white bg-white dark:bg-gray-700"
            >
              <option value="rating">Рейтингу</option>
              <option value="popularity">Популярности</option>
              <option value="date">Дате добавления</option>
              <option value="name">Названию</option>
            </select>
            <div className="ml-auto text-sm text-gray-600 dark:text-gray-400">
              Найдено: {sortedPlaces.length} мест
            </div>
          </div>
        </div>

        {/* Сообщения об ошибках */}
        {error && (
          <div className="mb-4 p-4 bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-200 rounded-lg">
            <div className="font-semibold mb-2">Ошибка загрузки данных</div>
            <div>{error}</div>
            <div className="mt-2 text-sm">
              <p>Проверьте:</p>
              <ul className="list-disc list-inside mt-1">
                <li>Запущен ли бэкенд на http://localhost:8000</li>
                <li>Доступен ли API по адресу http://localhost:8000/api/v1/places/search</li>
                <li>Откройте консоль браузера (F12) для деталей ошибки</li>
              </ul>
            </div>
          </div>
        )}

        {/* Загрузка */}
        {loading && (
          <div className="text-center py-8">
            <p className="text-gray-600 dark:text-gray-400">Загрузка...</p>
          </div>
        )}

        {/* Список мест */}
        {!loading && sortedPlaces.length === 0 && !error && (
          <div className="text-center py-8">
            <p className="text-gray-600 dark:text-gray-400">
              Места не найдены. Попробуйте изменить параметры поиска или фильтры.
            </p>
          </div>
        )}

        {!loading && paginatedPlaces.length > 0 && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {paginatedPlaces.map((place) => (
                <Link
                  key={place.id}
                  href={`/places/${place.id}`}
                  className="block bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6 hover:shadow-xl transition-shadow"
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
                  {place.price_range && (
                    <div className="mb-2">
                      <span className="text-sm text-gray-500 dark:text-gray-400">
                        Цена: {place.price_range === 'budget' ? 'Бюджетный' :
                               place.price_range === 'medium' ? 'Средний' :
                               place.price_range === 'expensive' ? 'Дорогой' :
                               place.price_range === 'luxury' ? 'Люкс' : place.price_range}
                      </span>
                    </div>
                  )}
                  {place.avg_rating && (
                    <div className="flex items-center gap-2 mt-2">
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

            {/* Пагинация */}
            <Pagination
              currentPage={currentPage}
              totalPages={totalPages}
              onPageChange={setCurrentPage}
              itemsPerPage={ITEMS_PER_PAGE}
              totalItems={sortedPlaces.length}
            />
          </>
        )}
      </div>
    </div>
  )
}

