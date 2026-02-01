import { marked } from 'marked'
import './SummaryResult.css'

function SummaryResult({ summary }) {
  return (
    <div className="summary-result">
      <h3>Сводка по чату: {summary.chat_name}</h3>
      <div className="summary-meta">
        <span>Провайдер: {summary.provider}</span>
        <span>Проанализировано сообщений: {summary.messages_analyzed}</span>
        <span>Создано: {new Date(summary.created_at).toLocaleString('ru-RU')}</span>
      </div>
      <div
        className="summary-content"
        dangerouslySetInnerHTML={{
          __html: marked.parse(summary.summary)
        }}
      />
    </div>
  )
}

export default SummaryResult

