import { useState, useEffect, useRef } from 'react'
import { getChats } from '../services/api'
import { storage } from '../utils/localStorage'
import './ChatList.css'

function ChatList({ onChatSelect, selectedChatId }) {
  const [chats, setChats] = useState([])
  const [filteredChats, setFilteredChats] = useState([])
  const [searchResults, setSearchResults] = useState([]) // Результаты поиска с бэкенда
  const [searchTerm, setSearchTerm] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [searching, setSearching] = useState(false) // Индикатор поиска на бэкенде
  const [hasMore, setHasMore] = useState(false)
  const [offset, setOffset] = useState(0)
  const [archivedChats, setArchivedChats] = useState([])
  const [showArchived, setShowArchived] = useState(false)
  const [loadingArchived, setLoadingArchived] = useState(false)
  const chatListRef = useRef(null)
  const searchTimeoutRef = useRef(null)
  const limit = 50

  useEffect(() => {
    // Пытаемся загрузить из кеша
    const cachedChats = storage.getChatsCache()
    if (cachedChats && cachedChats.length > 0) {
      setChats(cachedChats)
      setFilteredChats(cachedChats)
      setOffset(cachedChats.length)
      setLoading(false)
      // Загружаем свежие данные в фоне
      loadChats(true)
    } else {
      loadChats(true)
    }
  }, [])

  // Мгновенный поиск по загруженным чатам
  useEffect(() => {
    let filtered = chats
    if (searchTerm) {
      filtered = chats.filter(chat =>
        chat.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        (chat.username && chat.username.toLowerCase().includes(searchTerm.toLowerCase()))
      )
    }
    setFilteredChats(filtered)
  }, [searchTerm, chats])

  // Поиск на бэкенде при вводе
  useEffect(() => {
    // Очищаем предыдущий таймаут
    if (searchTimeoutRef.current) {
      clearTimeout(searchTimeoutRef.current)
    }

    // Если поиск пустой, очищаем результаты
    if (!searchTerm || searchTerm.trim().length < 2) {
      setSearchResults([])
      setSearching(false)
      return
    }

    // Задержка перед запросом к бэкенду (debounce)
    searchTimeoutRef.current = setTimeout(async () => {
      await searchOnBackend(searchTerm.trim())
    }, 300) // 300ms задержка

    return () => {
      if (searchTimeoutRef.current) {
        clearTimeout(searchTimeoutRef.current)
      }
    }
  }, [searchTerm])

  const searchOnBackend = async (query) => {
    if (!query || query.length < 2) {
      setSearchResults([])
      setSearching(false)
      return
    }

    try {
      setSearching(true)
      // Поиск в обычных диалогах и архиве параллельно
      const [normalResults, archivedResults] = await Promise.all([
        getChats(100, 0, 0, query), // Обычные диалоги
        getChats(100, 0, 1, query)  // Архив
      ])
      
      const allBackendResults = [
        ...(normalResults.dialogs || []),
        ...(archivedResults.dialogs || [])
      ]
      
      // Убираем дубликаты (чаты, которые уже есть в загруженных или архивных)
      const allLoadedIds = new Set([
        ...chats.map(c => c.id),
        ...archivedChats.map(c => c.id)
      ])
      const uniqueResults = allBackendResults.filter(chat => !allLoadedIds.has(chat.id))
      
      setSearchResults(uniqueResults)
    } catch (error) {
      console.error('Ошибка поиска на бэкенде:', error)
      setSearchResults([])
    } finally {
      setSearching(false)
    }
  }

  // Автоматическая подгрузка при скролле (только если не идет поиск)
  useEffect(() => {
    const handleScroll = () => {
      // Не загружаем, если идет поиск, уже загружаем, или нет больше чатов
      if (searchTerm || loadingMore || !hasMore || !chatListRef.current) return
      
      const { scrollTop, scrollHeight, clientHeight } = chatListRef.current
      // Загружаем, когда до конца осталось 100px
      if (scrollHeight - scrollTop - clientHeight < 100) {
        loadMoreChats()
      }
    }

    const listElement = chatListRef.current
    if (listElement) {
      listElement.addEventListener('scroll', handleScroll)
      return () => listElement.removeEventListener('scroll', handleScroll)
    }
  }, [loadingMore, hasMore, searchTerm, chats.length]) // Добавил chats.length для обновления при изменении списка

  const loadChats = async (reset = false) => {
    try {
      if (reset) {
        setLoading(true)
        setOffset(0)
        if (!storage.getChatsCache()) {
          setChats([])
        }
      } else {
        setLoadingMore(true)
      }

      const response = await getChats(limit, reset ? 0 : offset, 0)
      const newChats = response.dialogs || []
      
      if (reset) {
        setChats(newChats)
        setOffset(newChats.length)
        // Сохраняем в кеш
        storage.saveChatsCache(newChats)
      } else {
        const updatedChats = [...chats, ...newChats]
        setChats(updatedChats)
        setOffset(prev => prev + newChats.length)
        // Обновляем кеш
        storage.saveChatsCache(updatedChats)
      }
      
      setHasMore(response.has_more || false)
    } catch (error) {
      console.error('Ошибка загрузки чатов:', error)
      if (reset) {
        setChats([])
      }
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }

  const loadMoreChats = () => {
    if (!loadingMore && hasMore && !searchTerm) {
      loadChats(false)
    }
  }

  const loadArchivedChats = async () => {
    if (showArchived || archivedChats.length > 0) {
      // Если уже загружены, просто показываем/скрываем
      setShowArchived(!showArchived)
      return
    }

    try {
      setLoadingArchived(true)
      const response = await getChats(100, 0, 1) // Загружаем до 100 архивных чатов
      const archived = response.dialogs || []
      setArchivedChats(archived)
      setShowArchived(true)
      // Сохраняем архивные чаты в кеш (можно расширить storage для отдельного кеша архива)
    } catch (error) {
      console.error('Ошибка загрузки архивных чатов:', error)
      alert('Ошибка загрузки архивных чатов: ' + (error.response?.data?.detail || error.message))
    } finally {
      setLoadingArchived(false)
    }
  }

  const handleChatClick = (chat) => {
    onChatSelect(chat.id)
  }

  const getTypeLabel = (type) => {
    const labels = {
      'user': '👤',
      'bot': '🤖',
      'group': '👥',
      'supergroup': '💬',
      'channel': '📢'
    }
    return labels[type] || '❓'
  }

  // Фильтруем архивные чаты по поиску, если нужно
  const filteredArchived = searchTerm
    ? archivedChats.filter(chat =>
        chat.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        (chat.username && chat.username.toLowerCase().includes(searchTerm.toLowerCase()))
      )
    : archivedChats

  // Объединяем результаты: сначала найденные в загруженных, потом результаты поиска с бэкенда
  const allChats = showArchived 
    ? [...filteredChats, ...filteredArchived, ...searchResults]
    : [...filteredChats, ...searchResults]
  
  // Убираем дубликаты по ID
  const uniqueChats = allChats.filter((chat, index, self) =>
    index === self.findIndex(c => c.id === chat.id)
  )

  if (loading && chats.length === 0) {
    return (
      <div className="chat-list-container">
        <div className="chat-list-header">
          <h3>Чаты</h3>
          <button onClick={() => loadChats(true)} className="refresh-btn" disabled>
            🔄
          </button>
        </div>
        <div className="loading-state">Загрузка чатов...</div>
      </div>
    )
  }

  return (
    <div className="chat-list-container">
      <div className="chat-list-header">
        <h3>Чаты</h3>
        <button onClick={() => loadChats(true)} className="refresh-btn" title="Обновить список">
          🔄
        </button>
      </div>
      
      <div className="chat-search">
        <input
          type="text"
          placeholder="🔍 Поиск..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="chat-search-input"
        />
      </div>

      <div className="chat-list" ref={chatListRef}>
        {uniqueChats.length === 0 && !searching ? (
          <div className="empty-state">
            {chats.length === 0 ? 'Чаты не найдены' : 'Ничего не найдено'}
          </div>
        ) : (
          <>
            {/* Индикатор поиска */}
            {searching && (
              <div className="searching-indicator">
                🔍 Идет поиск по всем диалогам...
              </div>
            )}
            
            {/* Показываем отфильтрованные чаты из загруженных */}
            {filteredChats.length > 0 && (
              <>
                {filteredChats.map(chat => (
                  <div
                    key={chat.id}
                    className={`chat-item ${selectedChatId === chat.id ? 'selected' : ''}`}
                    onClick={() => handleChatClick(chat)}
                  >
                    <div className="chat-item-icon">
                      {getTypeLabel(chat.type)}
                    </div>
                    <div className="chat-item-info">
                      <div className="chat-item-name">
                        {chat.name}
                        {chat.unread_count > 0 && (
                          <span className="unread-badge">{chat.unread_count}</span>
                        )}
                      </div>
                      <div className="chat-item-meta">
                        {chat.username && <span className="chat-username">@{chat.username}</span>}
                      </div>
                    </div>
                  </div>
                ))}
              </>
            )}
            
            {/* Результаты поиска с бэкенда */}
            {searchTerm && searchResults.length > 0 && (
              <>
                {filteredChats.length > 0 && (
                  <div className="search-results-divider">
                    <span>🔍 Результаты поиска</span>
                  </div>
                )}
                {searchResults.map(chat => (
                  <div
                    key={`search-${chat.id}`}
                    className={`chat-item search-result ${selectedChatId === chat.id ? 'selected' : ''}`}
                    onClick={() => handleChatClick(chat)}
                  >
                    <div className="chat-item-icon">
                      {getTypeLabel(chat.type)}
                    </div>
                    <div className="chat-item-info">
                      <div className="chat-item-name">
                        {chat.name}
                        {chat.unread_count > 0 && (
                          <span className="unread-badge">{chat.unread_count}</span>
                        )}
                      </div>
                      <div className="chat-item-meta">
                        {chat.username && <span className="chat-username">@{chat.username}</span>}
                      </div>
                    </div>
                  </div>
                ))}
              </>
            )}
            
            {/* Архивные чаты */}
            {showArchived && filteredArchived.length > 0 && (
              <>
                {(filteredChats.length > 0 || searchResults.length > 0) && (
                  <div className="archive-divider">
                    <span>📁 Архив</span>
                  </div>
                )}
                {filteredArchived.map(chat => (
                  <div
                    key={`archived-${chat.id}`}
                    className={`chat-item archived ${selectedChatId === chat.id ? 'selected' : ''}`}
                    onClick={() => handleChatClick(chat)}
                  >
                    <div className="chat-item-icon">
                      {getTypeLabel(chat.type)}
                    </div>
                    <div className="chat-item-info">
                      <div className="chat-item-name">
                        {chat.name}
                        {chat.unread_count > 0 && (
                          <span className="unread-badge">{chat.unread_count}</span>
                        )}
                      </div>
                      <div className="chat-item-meta">
                        {chat.username && <span className="chat-username">@{chat.username}</span>}
                      </div>
                    </div>
                  </div>
                ))}
              </>
            )}
            
            {loadingMore && !searchTerm && (
              <div className="loading-more">Загрузка...</div>
            )}
            
            {/* Кнопка "Загрузить еще" внутри списка, если есть еще чаты */}
            {hasMore && !loadingMore && !searchTerm && (
              <div className="load-more-container">
                <button 
                  className="load-more-btn"
                  onClick={loadMoreChats}
                >
                  📥 Загрузить еще чаты
                </button>
              </div>
            )}
          </>
        )}
      </div>

      <button
        className={`archive-btn ${showArchived ? 'active' : ''}`}
        onClick={loadArchivedChats}
        disabled={loadingArchived}
      >
        {loadingArchived ? '⏳ Загрузка...' : showArchived ? '📁 Скрыть архив' : '📁 Показать архив'}
      </button>
    </div>
  )
}

export default ChatList
