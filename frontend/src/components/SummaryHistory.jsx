import { useState, useEffect } from 'react'
import { getSummaryHistory } from '../services/api'
import { marked } from 'marked'
import './SummaryHistory.css'

function SummaryHistory({ onSummarySelect }) {
  const [summaries, setSummaries] = useState([])
  const [loading, setLoading] = useState(true)
  const [expandedId, setExpandedId] = useState(null)

  useEffect(() => {
    loadHistory()
  }, [])

  const loadHistory = async () => {
    try {
      setLoading(true)
      const data = await getSummaryHistory(50, 0)
      setSummaries(data.summaries || [])
    } catch (error) {
      console.error('Ошибка загрузки истории:', error)
    } finally {
      setLoading(false)
    }
  }

  const toggleExpand = (id) => {
    setExpandedId(expandedId === id ? null : id)
  }

  if (loading) {
    return (
      <div className="summary-history">
        <h2>История сводок</h2>
        <div className="loading">Загрузка истории...</div>
      </div>
    )
  }

  if (summaries.length === 0) {
    return (
      <div className="summary-history">
        <h2>История сводок</h2>
        <div className="empty-state">История пуста. Создайте первую сводку!</div>
      </div>
    )
  }

  return (
    <div className="summary-history">
      <div className="history-header">
        <h2>История сводок</h2>
        <button onClick={loadHistory} className="refresh-btn">
          🔄 Обновить
        </button>
      </div>
      <div className="history-list">
        {summaries.map(summary => (
          <div
            key={summary.id}
            className={`history-item ${expandedId === summary.id ? 'expanded' : ''}`}
            onClick={() => toggleExpand(summary.id)}
          >
            <div className="history-item-header">
              <div className="history-item-title">{summary.chat_name}</div>
              <div className="history-item-meta">
                <span>{summary.provider}</span>
                <span>{summary.messages_analyzed} сообщений</span>
                <span>{new Date(summary.created_at).toLocaleString('ru-RU')}</span>
              </div>
            </div>
            <div className="history-item-preview">
              {summary.summary.substring(0, 150)}
              {summary.summary.length > 150 && '...'}
            </div>
            {expandedId === summary.id && (
              <div className="history-item-content">
                <div
                  className="summary-markdown"
                  dangerouslySetInnerHTML={{
                    __html: marked.parse(summary.summary)
                  }}
                />
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export default SummaryHistory

