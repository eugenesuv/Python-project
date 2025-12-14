'use client'

import { useState, useEffect } from 'react'
import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { authAPI } from '@/lib/api'
import { User } from '@/types'

export default function Navbar() {
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const pathname = usePathname()

  const loadUser = async () => {
    const token = localStorage.getItem('access_token')
    if (token) {
      setIsAuthenticated(true)
      try {
        const userData = await authAPI.getMe()
        setUser(userData)
      } catch (error) {
        // Токен невалидный, удаляем его
        localStorage.removeItem('access_token')
        setIsAuthenticated(false)
        setUser(null)
      }
    } else {
      setIsAuthenticated(false)
      setUser(null)
    }
    setIsLoading(false)
  }

  useEffect(() => {
    // Загружаем пользователя при монтировании
    loadUser()
  }, [])

  useEffect(() => {
    // Обновляем пользователя при изменении маршрута
    loadUser()
  }, [pathname])

  useEffect(() => {
    // Слушаем изменения в localStorage (для обновления между вкладками)
    const handleStorageChange = (e: StorageEvent) => {
      if (e.key === 'access_token') {
        loadUser()
      }
    }

    // Слушаем кастомное событие для обновления в той же вкладке
    const handleCustomStorageChange = () => {
      loadUser()
    }

    window.addEventListener('storage', handleStorageChange)
    window.addEventListener('auth-change', handleCustomStorageChange)

    return () => {
      window.removeEventListener('storage', handleStorageChange)
      window.removeEventListener('auth-change', handleCustomStorageChange)
    }
  }, [])

  const handleLogout = () => {
    authAPI.logout()
    setIsAuthenticated(false)
    setUser(null)
    // Отправляем событие для обновления других компонентов
    window.dispatchEvent(new Event('auth-change'))
    window.location.href = '/'
  }

  return (
    <nav className="bg-white dark:bg-gray-800 shadow-lg">
      <div className="container mx-auto px-4">
        <div className="flex justify-between items-center py-4">
          <Link href="/" className="text-2xl font-bold text-primary-600 dark:text-primary-400">
            Места отдыха
          </Link>
          
          <div className="flex gap-4 items-center">
            <Link href="/places" className="text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400">
              Места
            </Link>
            {isAuthenticated && user ? (
              <>
                {(user.role === 'moderator' || user.role === 'admin') && (
                  <Link href="/moderation" className="text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400">
                    Модерация
                  </Link>
                )}
                <Link href="/profile" className="text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400 flex items-center gap-2">
                  <span className="text-sm">👤</span>
                  <span>{user.email}</span>
                </Link>
                <Link href="/reviews" className="text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400">
                  Мои отзывы
                </Link>
                <button
                  onClick={handleLogout}
                  className="px-4 py-2 bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded hover:bg-gray-300 dark:hover:bg-gray-600"
                >
                  Выйти
                </button>
              </>
            ) : !isLoading ? (
              <>
                <Link href="/login" className="text-gray-700 dark:text-gray-300 hover:text-primary-600 dark:hover:text-primary-400">
                  Войти
                </Link>
                <Link
                  href="/signup"
                  className="px-4 py-2 bg-primary-600 text-white rounded hover:bg-primary-700"
                >
                  Регистрация
                </Link>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </nav>
  )
}

