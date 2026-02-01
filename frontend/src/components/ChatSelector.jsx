import { useState, useEffect } from 'react'
import { getChats } from '../services/api'
import './ChatSelector.css'

function ChatSelector({ onChatSelect, selectedChatId, onManualInput }) {
  const [chats, setChats] = useState([])
  const [filteredChats, setFilteredChats] = useState([])
  const [searchTerm, setSearchTerm] = useState('')
  const [loading, setLoading] = useState(false)
  const [showSelector, setShowSelector] = useState(false)

  useEffect(() => {
    if (searchTerm) {
      const filtered = chats.filter(chat =>
        chat.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        (chat.username && chat.username.toLowerCase().includes(searchTerm.toLowerCase()))
      )
      setFilteredChats(filtered)
    } else {
      setFilteredChats(chats)
    }
  }, [searchTerm, chats])

  const loadChats = async () => {
    try {
      setLoading(true)
      const chatsList = await getChats()
      setChats(chatsList)
      setFilteredChats(chatsList)
      setShowSelector(true)
    } catch (error) {
      console.error('Ошибка загрузки чатов:', error)
      alert('Ошибка загрузки чатов: ' + (error.response?.data?.detail || error.message))
    } finally {
      setLoading(false)
    }
  }

  const handleChatClick = (chat) => {
    onChatSelect(chat.id)
    setShowSelector(false)
    setSearchTerm('')
  }

  const getTypeLabel = (type) => {
    const labels = {
      'user': '👤 Пользователь',
      'bot': '🤖 Бот',
      'group': '👥 Группа',
      'supergroup': '💬 Супергруппа',
      'channel': '📢 Канал'
    }
    return labels[type] || type
  }

  return (
    <div className="chat-selector-wrapper">
      <div className="chat-selector-buttons">
        <button
          type="button"
          onClick={loadChats}
          disabled={loading}
          className="load-chats-btn"
        >
          {loading ? '⏳ Загрузка...' : '📋 Загрузить список чатов'}
        </button>
        <button
          type="button"
          onClick={() => {
            setShowSelector(false)
            setSearchTerm('')
            if (onManualInput) {
              onManualInput()
            }
          }}
          className="manual-input-btn"
        >
          ✏️ Ввести вручную
        </button>
      </div>

      {showSelector && (
        <div className="chat-selector">
          <div className="chat-search">
            <input
              type="text"
              placeholder="🔍 Поиск по чатам..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="chat-search-input"
            />
          </div>
          <div className="chat-list">
            {filteredChats.length === 0 ? (
              <div className="empty-state">Чаты не найдены</div>
            ) : (
              filteredChats.map(chat => (
                <div
                  key={chat.id}
                  className={`chat-item ${selectedChatId === chat.id ? 'selected' : ''}`}
                  onClick={() => handleChatClick(chat)}
                >
                  <div className="chat-info">
                    <div className="chat-name">
                      {chat.name}
                      {chat.unread_count > 0 && (
                        <span className="unread-badge">{chat.unread_count}</span>
                      )}
                    </div>
                    <div className="chat-meta">
                      <span className={`chat-type ${chat.type}`}>
                        {getTypeLabel(chat.type)}
                      </span>
                      {chat.username && (
                        <span className="chat-username">@{chat.username}</span>
                      )}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export default ChatSelector

