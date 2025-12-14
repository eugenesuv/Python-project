'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { authAPI } from '@/lib/api'
import { User } from '@/types'

export default function ProfilePage() {
  const router = useRouter()
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const loadUser = async () => {
      const token = localStorage.getItem('access_token')
      if (!token) {
        router.push('/login')
        return
      }

      try {
        const userData = await authAPI.getMe()
        setUser(userData)
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Ошибка загрузки профиля')
        // Если токен невалидный, перенаправляем на страницу входа
        if (err.response?.status === 401) {
          localStorage.removeItem('access_token')
          router.push('/login')
        }
      } finally {
        setIsLoading(false)
      }
    }
    loadUser()
  }, [router])

  const handleLogout = () => {
    authAPI.logout()
    router.push('/')
  }

  if (isLoading) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-2xl mx-auto">
          <div className="text-center">Загрузка...</div>
        </div>
      </div>
    )
  }

  if (error && !user) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-2xl mx-auto">
          <div className="bg-red-100 text-red-700 p-4 rounded">{error}</div>
        </div>
      </div>
    )
  }

  if (!user) {
    return null
  }

  const getRoleLabel = (role: string) => {
    const labels: Record<string, string> = {
      guest: 'Гость',
      user: 'Пользователь',
      moderator: 'Модератор',
      admin: 'Администратор',
    }
    return labels[role] || role
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-3xl font-bold mb-6">Профиль пользователя</h1>

        <div className="bg-white rounded-lg shadow-lg p-8">
          <div className="space-y-6">
            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">
                Email
              </label>
              <div className="px-4 py-2 bg-gray-50 rounded-lg border border-gray-200">
                {user.email}
              </div>
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">
                Роль
              </label>
              <div className="px-4 py-2 bg-gray-50 rounded-lg border border-gray-200">
                {getRoleLabel(user.role)}
              </div>
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">
                Статус
              </label>
              <div className="px-4 py-2 bg-gray-50 rounded-lg border border-gray-200">
                {user.is_active ? (
                  <span className="text-green-600 font-semibold">Активен</span>
                ) : (
                  <span className="text-red-600 font-semibold">Неактивен</span>
                )}
              </div>
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">
                Дата регистрации
              </label>
              <div className="px-4 py-2 bg-gray-50 rounded-lg border border-gray-200">
                {new Date(user.created_at).toLocaleDateString('ru-RU', {
                  year: 'numeric',
                  month: 'long',
                  day: 'numeric',
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </div>
            </div>

            <div className="pt-4 border-t border-gray-200">
              <button
                onClick={handleLogout}
                className="px-6 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
              >
                Выйти из аккаунта
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

