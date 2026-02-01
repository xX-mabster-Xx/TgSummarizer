/**
 * API клиент для взаимодействия с backend
 */
import axios from 'axios'

// Используем прокси из vite.config.js или прямой URL
const API_BASE_URL = import.meta.env.VITE_API_URL || '/api/v1'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

/**
 * Создание сводки по чату
 */
export const summarizeChat = async (data) => {
  const response = await api.post('/summarize', data)
  return response.data
}

/**
 * Получение информации о чате
 */
export const getChatInfo = async (chatId) => {
  const response = await api.get(`/chats/${chatId}`)
  return response.data
}

/**
 * Получение списка доступных провайдеров
 */
export const getAvailableProviders = async () => {
  const response = await api.get('/providers')
  return response.data
}

/**
 * Проверка здоровья сервиса
 */
export const healthCheck = async () => {
  const response = await api.get('/health')
  return response.data
}

/**
 * Получение списка аккаунтов
 */
export const getAccounts = async () => {
  const response = await api.get('/telegram/accounts')
  return response.data
}

/**
 * Переключение аккаунта
 */
export const switchAccount = async (accountName) => {
  const response = await api.post('/telegram/accounts/switch', {
    account_name: accountName
  })
  return response.data
}

/**
 * Получение списка чатов с пагинацией
 */
export const getChats = async (limit = 50, offset = 0, folder = 0, search = null) => {
  const params = { limit, offset, folder }
  if (search) {
    params.search = search
  }
  const response = await api.get('/chats', { params })
  return response.data
}

/**
 * Получение истории сводок
 */
export const getSummaryHistory = async (limit = 20, offset = 0) => {
  const response = await api.get('/summaries', {
    params: { limit, offset }
  })
  return response.data
}

/**
 * Получение дефолтного промпта
 */
export const getDefaultPrompt = async () => {
  const response = await api.get('/default-prompt')
  return response.data.prompt
}

/**
 * Создание сводки с потоковой передачей через SSE
 * @param {Object} data - Данные для создания сводки
 * @param {Function} onChunk - Callback для обработки каждого чанка
 * @param {Function} onProgress - Callback для обработки прогресса
 * @param {Function} onComplete - Callback для обработки завершения
 * @param {Function} onError - Callback для обработки ошибок
 */
export const summarizeChatStream = async (data, { onChunk, onProgress, onComplete, onError }) => {
  try {
    // Формируем URL для SSE
    let baseURL = API_BASE_URL
    if (!baseURL.startsWith('http')) {
      // Если относительный URL, используем текущий origin
      baseURL = window.location.origin + baseURL
    }
    baseURL = baseURL.replace(/\/$/, '')
    const url = `${baseURL}/summarize/stream`
    
    // Отправляем POST запрос и получаем SSE stream
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(data)
    })
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    
    try {
      while (true) {
        const { done, value } = await reader.read()
        
        if (done) {
          break
        }
        
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || '' // Оставляем неполную строку в буфере
        
        for (const line of lines) {
          if (line.trim() === '') continue
          
          if (line.startsWith('data: ')) {
            try {
              const eventData = JSON.parse(line.slice(6))
              
              switch (eventData.type) {
                case 'start':
                  if (onProgress) {
                    onProgress({
                      total_messages: eventData.total_messages,
                      chunk_size: eventData.chunk_size,
                      total_chunks: Math.ceil(eventData.total_messages / eventData.chunk_size)
                    })
                  }
                  break
                  
                case 'chunk_start':
                  if (onProgress) {
                    onProgress({
                      ...eventData,
                      status: 'processing'
                    })
                  }
                  break
                  
                case 'chunk_complete':
                  if (onChunk) {
                    onChunk({
                      chunk: eventData.chunk,
                      summary: eventData.summary
                    })
                  }
                  break
                  
                case 'complete':
                  if (onComplete) {
                    onComplete({
                      summary: eventData.summary,
                      chat_name: eventData.chat_name,
                      messages_analyzed: eventData.messages_analyzed,
                      provider: eventData.provider,
                      created_at: eventData.created_at
                    })
                  }
                  return
                  
                case 'error':
                  if (onError) {
                    onError(new Error(eventData.message))
                  }
                  return
              }
            } catch (parseError) {
              console.error('Ошибка парсинга SSE данных:', parseError, line)
            }
          }
        }
      }
    } catch (error) {
      if (onError) {
        onError(error)
      }
    }
  } catch (error) {
    if (onError) {
      onError(error)
    }
  }
}

