import { useState, useEffect } from 'react'
import { storage } from '../utils/localStorage'
import { getDefaultPrompt } from '../services/api'
import './SummarizeForm.css'

function SummarizeForm({ onSubmit, loading, selectedChatId, onChatIdChange }) {
  const [defaultPrompt, setDefaultPrompt] = useState('')
  const [loadingPrompt, setLoadingPrompt] = useState(true)
  
  // Загружаем сохраненные значения из LocalStorage
  const [formData, setFormData] = useState(() => ({
    chat_id: '',
    message_limit: storage.getMessageLimit(),
    ai_provider: storage.getAIProvider(),
    custom_prompt: storage.getCustomPrompt(),
    chunk_size: storage.getChunkSize()
  }))

  // Загружаем дефолтный промпт при монтировании
  useEffect(() => {
    const loadDefaultPrompt = async () => {
      try {
        const prompt = await getDefaultPrompt()
        setDefaultPrompt(prompt)
        
        // Если в LocalStorage нет сохраненного промпта, используем дефолтный
        const savedPrompt = storage.getCustomPrompt()
        if (!savedPrompt || savedPrompt.trim() === '') {
          setFormData(prev => ({ ...prev, custom_prompt: prompt }))
          storage.saveCustomPrompt(prompt)
        }
      } catch (error) {
        console.error('Ошибка загрузки дефолтного промпта:', error)
      } finally {
        setLoadingPrompt(false)
      }
    }
    
    loadDefaultPrompt()
  }, [])

  // Синхронизируем chat_id с пропсом
  useEffect(() => {
    if (selectedChatId) {
      setFormData(prev => {
        if (prev.chat_id !== selectedChatId) {
          return { ...prev, chat_id: selectedChatId }
        }
        return prev
      })
    }
  }, [selectedChatId])

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!formData.chat_id) {
      alert('Пожалуйста, выберите чат из списка слева')
      return
    }
    onSubmit(formData)
  }

  const handleChange = (e) => {
    const { name, value } = e.target
    const newValue = (name === 'message_limit' || name === 'chunk_size') ? parseInt(value) : value
    
    setFormData(prev => ({
      ...prev,
      [name]: newValue
    }))
    
    // Сохраняем в LocalStorage при изменении
    if (name === 'ai_provider') {
      storage.saveAIProvider(newValue)
    } else if (name === 'custom_prompt') {
      storage.saveCustomPrompt(newValue)
    } else if (name === 'message_limit') {
      storage.saveMessageLimit(newValue)
    } else if (name === 'chunk_size') {
      storage.saveChunkSize(newValue)
    }
    
    // Если изменился chat_id, уведомляем родителя
    if (name === 'chat_id' && onChatIdChange) {
      onChatIdChange(value)
    }
  }

  return (
    <form className="summarize-form" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="chat_id">ID чата (выберите из списка слева или введите вручную)</label>
        <input
          type="text"
          id="chat_id"
          name="chat_id"
          value={formData.chat_id}
          onChange={handleChange}
          required
          placeholder="Выберите чат из списка слева или введите ID вручную"
          className="chat-id-input"
        />
      </div>

      <div className="form-group">
        <label htmlFor="message_limit">Количество сообщений</label>
        <input
          type="number"
          id="message_limit"
          name="message_limit"
          value={formData.message_limit}
          onChange={handleChange}
          min="1"
        />
      </div>

      {formData.message_limit > 120 && (
        <div className="form-group">
          <label htmlFor="chunk_size">Размер чанка (для потоковой обработки)</label>
          <input
            type="number"
            id="chunk_size"
            name="chunk_size"
            value={formData.chunk_size}
            onChange={handleChange}
            min="50"
            max="500"
            title="Количество сообщений, обрабатываемых за один запрос к AI. Используется при обработке больших объемов (>120 сообщений)"
          />
          <small className="form-hint">
            Количество сообщений в одном чанке (от 50 до 500). Используется при потоковой обработке больших объемов.
          </small>
        </div>
      )}

      <div className="form-group">
        <label htmlFor="ai_provider">AI Провайдер</label>
        <select
          id="ai_provider"
          name="ai_provider"
          value={formData.ai_provider}
          onChange={handleChange}
        >
          <option value="openai">OpenAI</option>
          <option value="deepseek">DeepSeek</option>
        </select>
      </div>

      <div className="form-group">
        <label htmlFor="custom_prompt">Промпт для сводки</label>
        {loadingPrompt ? (
          <div className="loading-prompt">Загрузка дефолтного промпта...</div>
        ) : (
          <textarea
            id="custom_prompt"
            name="custom_prompt"
            value={formData.custom_prompt || defaultPrompt || ''}
            onChange={handleChange}
            rows="6"
            placeholder="Введите промпт для создания сводки"
          />
        )}
      </div>

      <button type="submit" disabled={loading}>
        {loading ? 'Создание сводки...' : 'Создать сводку'}
      </button>
    </form>
  )
}

export default SummarizeForm

