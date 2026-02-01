import { useState, useEffect, useRef } from 'react'
import AccountSelector from '../components/AccountSelector'
import ChatList from '../components/ChatList'
import SummarizeForm from '../components/SummarizeForm'
import SummaryResult from '../components/SummaryResult'
import StreamingSummaryResult from '../components/StreamingSummaryResult'
import SummaryHistory from '../components/SummaryHistory'
import { summarizeChat, summarizeChatStream } from '../services/api'
import { storage } from '../utils/localStorage'
import './SummarizePage.css'

function SummarizePage() {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [currentAccount, setCurrentAccount] = useState(null)
  const [selectedChatId, setSelectedChatId] = useState('')
  
  // Состояния для потоковой передачи
  const [streamingChunks, setStreamingChunks] = useState([])
  const [streamingProgress, setStreamingProgress] = useState(null)
  const [isStreaming, setIsStreaming] = useState(false)
  const [isStreamingComplete, setIsStreamingComplete] = useState(false)
  const [streamingFinalSummary, setStreamingFinalSummary] = useState(null)
  const [streamingMetadata, setStreamingMetadata] = useState(null)
  const streamAbortController = useRef(null)

  // Восстанавливаем сохраненный аккаунт при загрузке
  useEffect(() => {
    const savedAccount = storage.getCurrentAccount()
    if (savedAccount) {
      setCurrentAccount(savedAccount)
    }
  }, [])

  const handleSummarize = async (formData) => {
    // Определяем, нужно ли использовать потоковую передачу
    // Используем SSE если сообщений больше размера чанка
    const chunkSize = formData.chunk_size || 150
    const useStreaming = formData.message_limit > chunkSize

    if (useStreaming) {
      // Используем потоковую передачу
      handleSummarizeStream(formData)
    } else {
      // Используем обычный запрос
      handleSummarizeNormal(formData)
    }
  }

  const handleSummarizeNormal = async (formData) => {
    setLoading(true)
    setError(null)
    setSummary(null)
    setStreamingChunks([])
    setStreamingProgress(null)
    setIsStreaming(false)

    try {
      const result = await summarizeChat(formData)
      setSummary(result)
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Произошла ошибка при создании сводки')
    } finally {
      setLoading(false)
    }
  }

  const handleSummarizeStream = (formData) => {
    setLoading(true)
    setError(null)
    setSummary(null)
    setStreamingChunks([])
    setStreamingProgress(null)
    setIsStreaming(true)
    setIsStreamingComplete(false)
    setStreamingFinalSummary(null)
    setStreamingMetadata(null)

    // Создаем AbortController для возможности отмены
    streamAbortController.current = new AbortController()

    summarizeChatStream(
      formData,
      {
        onProgress: (progress) => {
          setStreamingProgress(progress)
        },
        onChunk: (chunk) => {
          setStreamingChunks(prev => [...prev, chunk])
        },
        onComplete: (result) => {
          setStreamingFinalSummary(result.summary)
          setStreamingMetadata({
            chat_name: result.chat_name,
            messages_analyzed: result.messages_analyzed,
            provider: result.provider,
            created_at: result.created_at
          })
          setIsStreamingComplete(true)
          setLoading(false)
          setIsStreaming(false)
        },
        onError: (err) => {
          setError(err.message || 'Произошла ошибка при создании сводки')
          setLoading(false)
          setIsStreaming(false)
        }
      }
    )
  }

  const handleAccountChange = (accountName) => {
    setCurrentAccount(accountName)
    // Сбрасываем выбранный чат при смене аккаунта
    setSelectedChatId('')
  }

  const handleChatSelect = (chatId) => {
    setSelectedChatId(chatId)
  }

  return (
    <div className="summarize-page">
      <header className="page-header">
        <h1>📊 Telegram Summarizer</h1>
        <div className="header-right">
          <AccountSelector onAccountChange={handleAccountChange} />
          <div className="status-badge">✓ Подключено</div>
        </div>
      </header>

      <main className="page-main">
        <div className="main-content">
          <h2>Создать сводку по чату</h2>
          
          {error && (
            <div className="error-message">
              ✗ Ошибка: {error}
            </div>
          )}

          <div className="content-layout">
            {/* Левая колонка - список чатов */}
            <aside className="sidebar">
              <ChatList 
                onChatSelect={handleChatSelect}
                selectedChatId={selectedChatId}
              />
            </aside>

            {/* Правая колонка - форма настроек */}
            <div className="form-section">
              <SummarizeForm 
                onSubmit={handleSummarize} 
                loading={loading}
                selectedChatId={selectedChatId}
              />
            </div>
          </div>
          
          {isStreaming ? (
            <StreamingSummaryResult
              chunks={streamingChunks}
              progress={streamingProgress}
              isComplete={isStreamingComplete}
              finalSummary={streamingFinalSummary}
              chatName={streamingMetadata?.chat_name}
              messagesAnalyzed={streamingMetadata?.messages_analyzed}
              provider={streamingMetadata?.provider}
              createdAt={streamingMetadata?.created_at}
            />
          ) : summary && (
            <SummaryResult summary={summary} />
          )}

          <SummaryHistory />
        </div>
      </main>
    </div>
  )
}

export default SummarizePage
