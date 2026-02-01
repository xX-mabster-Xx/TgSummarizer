/**
 * Утилиты для работы с LocalStorage
 */

const STORAGE_KEYS = {
  CURRENT_ACCOUNT: 'tg_summarizer_current_account',
  AI_PROVIDER: 'tg_summarizer_ai_provider',
  CUSTOM_PROMPT: 'tg_summarizer_custom_prompt',
  CHATS_CACHE: 'tg_summarizer_chats_cache',
  MESSAGE_LIMIT: 'tg_summarizer_message_limit',
  CHUNK_SIZE: 'tg_summarizer_chunk_size'
}

export const storage = {
  // Сохранение текущего аккаунта
  saveCurrentAccount: (accountName) => {
    try {
      localStorage.setItem(STORAGE_KEYS.CURRENT_ACCOUNT, accountName)
    } catch (error) {
      console.error('Ошибка сохранения аккаунта:', error)
    }
  },

  // Получение текущего аккаунта
  getCurrentAccount: () => {
    try {
      return localStorage.getItem(STORAGE_KEYS.CURRENT_ACCOUNT)
    } catch (error) {
      console.error('Ошибка получения аккаунта:', error)
      return null
    }
  },

  // Сохранение AI провайдера
  saveAIProvider: (provider) => {
    try {
      localStorage.setItem(STORAGE_KEYS.AI_PROVIDER, provider)
    } catch (error) {
      console.error('Ошибка сохранения провайдера:', error)
    }
  },

  // Получение AI провайдера
  getAIProvider: () => {
    try {
      return localStorage.getItem(STORAGE_KEYS.AI_PROVIDER) || 'openai'
    } catch (error) {
      console.error('Ошибка получения провайдера:', error)
      return 'openai'
    }
  },

  // Сохранение кастомного промпта
  saveCustomPrompt: (prompt) => {
    try {
      localStorage.setItem(STORAGE_KEYS.CUSTOM_PROMPT, prompt)
    } catch (error) {
      console.error('Ошибка сохранения промпта:', error)
    }
  },

  // Получение кастомного промпта
  getCustomPrompt: () => {
    try {
      return localStorage.getItem(STORAGE_KEYS.CUSTOM_PROMPT) || ''
    } catch (error) {
      console.error('Ошибка получения промпта:', error)
      return ''
    }
  },

  // Сохранение лимита сообщений
  saveMessageLimit: (limit) => {
    try {
      localStorage.setItem(STORAGE_KEYS.MESSAGE_LIMIT, limit.toString())
    } catch (error) {
      console.error('Ошибка сохранения лимита:', error)
    }
  },

  // Получение лимита сообщений
  getMessageLimit: () => {
    try {
      const limit = localStorage.getItem(STORAGE_KEYS.MESSAGE_LIMIT)
      return limit ? parseInt(limit, 10) : 100
    } catch (error) {
      console.error('Ошибка получения лимита:', error)
      return 100
    }
  },

  // Сохранение кеша чатов
  saveChatsCache: (chats) => {
    try {
      const cacheData = {
        chats,
        timestamp: Date.now()
      }
      localStorage.setItem(STORAGE_KEYS.CHATS_CACHE, JSON.stringify(cacheData))
    } catch (error) {
      console.error('Ошибка сохранения кеша чатов:', error)
    }
  },

  // Получение кеша чатов (если не старше 5 минут)
  getChatsCache: () => {
    try {
      const cached = localStorage.getItem(STORAGE_KEYS.CHATS_CACHE)
      if (!cached) return null

      const cacheData = JSON.parse(cached)
      const CACHE_TTL = 5 * 60 * 1000 // 5 минут

      if (Date.now() - cacheData.timestamp > CACHE_TTL) {
        // Кеш устарел
        localStorage.removeItem(STORAGE_KEYS.CHATS_CACHE)
        return null
      }

      return cacheData.chats
    } catch (error) {
      console.error('Ошибка получения кеша чатов:', error)
      return null
    }
  },

  // Сохранение размера чанка
  saveChunkSize: (size) => {
    try {
      localStorage.setItem(STORAGE_KEYS.CHUNK_SIZE, size.toString())
    } catch (error) {
      console.error('Ошибка сохранения размера чанка:', error)
    }
  },

  // Получение размера чанка
  getChunkSize: () => {
    try {
      const size = localStorage.getItem(STORAGE_KEYS.CHUNK_SIZE)
      return size ? parseInt(size, 10) : 150
    } catch (error) {
      console.error('Ошибка получения размера чанка:', error)
      return 150
    }
  },

  // Очистка всех данных
  clearAll: () => {
    try {
      Object.values(STORAGE_KEYS).forEach(key => {
        localStorage.removeItem(key)
      })
    } catch (error) {
      console.error('Ошибка очистки хранилища:', error)
    }
  }
}




