import { useState, useEffect } from 'react'
import { marked } from 'marked'
import './StreamingSummaryResult.css'

function StreamingSummaryResult({ 
  chunks, 
  progress, 
  isComplete, 
  finalSummary,
  chatName,
  messagesAnalyzed,
  provider,
  createdAt
}) {
  const [displayedChunks, setDisplayedChunks] = useState([])

  useEffect(() => {
    // Обновляем отображаемые чанки при получении новых
    setDisplayedChunks(chunks)
  }, [chunks])

  return (
    <div className="streaming-summary-result">
      <h3>Сводка по чату: {chatName || 'Загрузка...'}</h3>
      
      {/* Прогресс-бар */}
      {progress && (
        <div className="summary-progress">
          <div className="progress-info">
            {progress.total_chunks ? (
              <>
                <span>Обработка части {progress.current_chunk || 0} из {progress.total_chunks}</span>
                {progress.total_messages && (
                  <span className="messages-info">
                    ({progress.total_messages} сообщений, по {progress.chunk_size} в части)
                  </span>
                )}
              </>
            ) : (
              <span>Начало обработки...</span>
            )}
          </div>
          {progress.total_chunks && progress.current_chunk && (
            <div className="progress-bar">
              <div 
                className="progress-fill"
                style={{ 
                  width: `${(progress.current_chunk / progress.total_chunks) * 100}%` 
                }}
              />
            </div>
          )}
        </div>
      )}

      {/* Анимация загрузки следующей части */}
      {!isComplete && progress?.status === 'processing' && (
        <div className="loading-next-chunk">
          <div className="spinner"></div>
          <span>Обработка следующей части...</span>
        </div>
      )}

      {/* Отображаем чанки по мере их получения */}
      {displayedChunks.length > 0 && (
        <div className="summary-chunks">
          {displayedChunks.map((chunk, index) => (
            <div key={index} className="summary-chunk">
              <div className="chunk-header">
                <span className="chunk-number">Часть {chunk.chunk}</span>
                <span className="chunk-status">✓ Готово</span>
              </div>
              <div
                className="chunk-content"
                dangerouslySetInnerHTML={{
                  __html: marked.parse(chunk.summary)
                }}
              />
            </div>
          ))}
        </div>
      )}

      {/* Финальная сводка */}
      {isComplete && finalSummary && (
        <>
          <div className="summary-meta">
            <span>Провайдер: {provider}</span>
            <span>Проанализировано сообщений: {messagesAnalyzed}</span>
            {createdAt && (
              <span>Создано: {new Date(createdAt).toLocaleString('ru-RU')}</span>
            )}
          </div>
          <div className="final-summary">
            <h4>Итоговая сводка:</h4>
            <div
              className="summary-content"
              dangerouslySetInnerHTML={{
                __html: marked.parse(finalSummary)
              }}
            />
          </div>
        </>
      )}
    </div>
  )
}

export default StreamingSummaryResult

