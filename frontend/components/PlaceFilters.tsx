'use client'

import { useState, useEffect } from 'react'
import { Place } from '@/types'
import { placesAPI } from '@/lib/api'

interface PlaceFiltersProps {
  filters: {
    categories: string[]
    priceRange: string | null
    minRating: number | null
    city: string
  }
  onFiltersChange: (filters: {
    categories: string[]
    priceRange: string | null
    minRating: number | null
    city: string
  }) => void
  availableCategories: string[]
  availableCities: string[]
}

const PRICE_RANGES = [
  { value: 'budget', label: 'Бюджетный' },
  { value: 'medium', label: 'Средний' },
  { value: 'expensive', label: 'Дорогой' },
  { value: 'luxury', label: 'Люкс' },
]

export default function PlaceFilters({
  filters,
  onFiltersChange,
  availableCategories,
  availableCities,
}: PlaceFiltersProps) {
  const [isExpanded, setIsExpanded] = useState(false)

  const handleCategoryToggle = (category: string) => {
    const newCategories = filters.categories.includes(category)
      ? filters.categories.filter((c) => c !== category)
      : [...filters.categories, category]
    onFiltersChange({ ...filters, categories: newCategories })
  }

  const handlePriceRangeChange = (priceRange: string | null) => {
    onFiltersChange({
      ...filters,
      priceRange: filters.priceRange === priceRange ? null : priceRange,
    })
  }

  const handleRatingChange = (rating: number | null) => {
    onFiltersChange({
      ...filters,
      minRating: filters.minRating === rating ? null : rating,
    })
  }

  const handleCityChange = (city: string) => {
    onFiltersChange({ ...filters, city })
  }

  const clearFilters = () => {
    onFiltersChange({
      categories: [],
      priceRange: null,
      minRating: null,
      city: '',
    })
  }

  const hasActiveFilters =
    filters.categories.length > 0 ||
    filters.priceRange !== null ||
    filters.minRating !== null ||
    filters.city !== ''

  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6 mb-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
          Фильтры
        </h2>
        <div className="flex gap-2">
          {hasActiveFilters && (
            <button
              onClick={clearFilters}
              className="px-4 py-2 text-sm text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white"
            >
              Сбросить
            </button>
          )}
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="px-4 py-2 text-sm bg-primary-600 text-white rounded-lg hover:bg-primary-700"
          >
            {isExpanded ? 'Свернуть' : 'Развернуть'}
          </button>
        </div>
      </div>

      {isExpanded && (
        <div className="space-y-6">
          {/* Город */}
          <div>
            <label className="block mb-2 font-semibold text-gray-700 dark:text-gray-300">
              Город
            </label>
            <input
              type="text"
              value={filters.city}
              onChange={(e) => handleCityChange(e.target.value)}
              placeholder="Введите город..."
              list="cities-list"
              className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 dark:text-white bg-white dark:bg-gray-700 placeholder-gray-400 dark:placeholder-gray-500"
            />
            <datalist id="cities-list">
              {availableCities.map((city) => (
                <option key={city} value={city} />
              ))}
            </datalist>
          </div>

          {/* Категории */}
          <div>
            <label className="block mb-2 font-semibold text-gray-700 dark:text-gray-300">
              Категории
            </label>
            <div className="flex flex-wrap gap-2">
              {availableCategories.map((category) => (
                <button
                  key={category}
                  onClick={() => handleCategoryToggle(category)}
                  className={`px-3 py-1 rounded-lg text-sm transition-colors ${
                    filters.categories.includes(category)
                      ? 'bg-primary-600 text-white'
                      : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-600'
                  }`}
                >
                  {category}
                </button>
              ))}
            </div>
          </div>

          {/* Ценовой диапазон */}
          <div>
            <label className="block mb-2 font-semibold text-gray-700 dark:text-gray-300">
              Ценовой диапазон
            </label>
            <div className="flex flex-wrap gap-2">
              {PRICE_RANGES.map((range) => (
                <button
                  key={range.value}
                  onClick={() => handlePriceRangeChange(range.value)}
                  className={`px-4 py-2 rounded-lg text-sm transition-colors ${
                    filters.priceRange === range.value
                      ? 'bg-primary-600 text-white'
                      : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-600'
                  }`}
                >
                  {range.label}
                </button>
              ))}
            </div>
          </div>

          {/* Рейтинг */}
          <div>
            <label className="block mb-2 font-semibold text-gray-700 dark:text-gray-300">
              Минимальный рейтинг
            </label>
            <div className="flex flex-wrap gap-2">
              {[4.5, 4.0, 3.5, 3.0].map((rating) => (
                <button
                  key={rating}
                  onClick={() => handleRatingChange(rating)}
                  className={`px-4 py-2 rounded-lg text-sm transition-colors flex items-center gap-1 ${
                    filters.minRating === rating
                      ? 'bg-primary-600 text-white'
                      : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-600'
                  }`}
                >
                  <span className="text-yellow-500">★</span>
                  <span>{rating}+</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Показываем активные фильтры даже когда свернуто */}
      {!isExpanded && hasActiveFilters && (
        <div className="mt-4 flex flex-wrap gap-2">
          {filters.city && (
            <span className="px-3 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded text-sm">
              Город: {filters.city}
            </span>
          )}
          {filters.categories.map((cat) => (
            <span
              key={cat}
              className="px-3 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded text-sm"
            >
              {cat}
            </span>
          ))}
          {filters.priceRange && (
            <span className="px-3 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded text-sm">
              {PRICE_RANGES.find((r) => r.value === filters.priceRange)?.label}
            </span>
          )}
          {filters.minRating && (
            <span className="px-3 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded text-sm">
              ★ {filters.minRating}+
            </span>
          )}
        </div>
      )}
    </div>
  )
}




