import { useState, useEffect } from 'react'
import { useSearchParams, useNavigate } from 'react-router-dom'
import { getAccounts } from '../services/api'
import './LoginPage.css'

function LoginPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [accountName, setAccountName] = useState('')
  const [qrCode, setQrCode] = useState(null)
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('')
  const [requiresPassword, setRequiresPassword] = useState(false)
  const [password, setPassword] = useState('')
  const [checkInterval, setCheckInterval] = useState(null)

  const accountNameParam = searchParams.get('account_name')

  useEffect(() => {
    if (accountNameParam) {
      startQRLogin(accountNameParam)
    }
  }, [accountNameParam])

  useEffect(() => {
    return () => {
      if (checkInterval) {
        clearInterval(checkInterval)
      }
    }
  }, [checkInterval])

  const startQRLogin = async (name) => {
    if (!name) {
      setStatus('Введите имя аккаунта')
      return
    }

    setLoading(true)
    setStatus('')
    setQrCode(null)
    setRequiresPassword(false)

    try {
      const response = await fetch(`/api/v1/telegram/qr-login?account_name=${encodeURIComponent(name)}`)
      const data = await response.json()

      if (response.ok) {
        setQrCode(data.qr_code_data)
        setStatus('Ожидание сканирования QR-кода...')
        startStatusCheck(name)
      } else {
        if (data.detail?.includes('Password required')) {
          setRequiresPassword(true)
          setStatus('Требуется пароль для двухфакторной аутентификации')
        } else {
          setStatus('Ошибка: ' + (data.detail || 'Неизвестная ошибка'))
        }
      }
    } catch (error) {
      setStatus('Ошибка: ' + error.message)
    } finally {
      setLoading(false)
    }
  }

  const startStatusCheck = (name) => {
    const interval = setInterval(async () => {
      try {
        const response = await fetch(`/api/v1/telegram/qr-login/status?account_name=${encodeURIComponent(name)}`)
        const data = await response.json()

        if (data.authorized && data.connected) {
          setStatus('✓ Авторизация успешна! Перенаправление...')
          clearInterval(interval)
          setTimeout(() => {
            navigate('/')
          }, 2000)
        } else if (data.requires_password) {
          setRequiresPassword(true)
          setStatus('Требуется пароль для двухфакторной аутентификации')
          clearInterval(interval)
        } else if (data.error) {
          setStatus('⚠ ' + data.error)
        }
      } catch (error) {
        console.error('Ошибка проверки статуса:', error)
      }
    }, 2000)

    setCheckInterval(interval)
  }

  const submitPassword = async () => {
    if (!password || !accountNameParam) return

    setLoading(true)
    setStatus('Проверка пароля...')

    try {
      const response = await fetch(`/api/v1/telegram/qr-login/password?account_name=${encodeURIComponent(accountNameParam)}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ password })
      })

      const data = await response.json()

      if (data.success && data.connected) {
        setStatus('✓ Пароль принят! Авторизация успешна! Перенаправление...')
        setTimeout(() => {
          navigate('/')
        }, 2000)
      } else {
        setStatus('✗ Ошибка: ' + (data.error || 'Неверный пароль'))
        setPassword('')
      }
    } catch (error) {
      setStatus('✗ Ошибка: ' + error.message)
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    if (accountName) {
      navigate(`/login?account_name=${encodeURIComponent(accountName)}`)
    }
  }

  if (!accountNameParam) {
    return (
      <div className="login-page">
        <div className="login-container">
          <h1>Добавить аккаунт</h1>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="accountName">Имя аккаунта:</label>
              <input
                type="text"
                id="accountName"
                value={accountName}
                onChange={(e) => setAccountName(e.target.value)}
                placeholder="Например: main, work, personal"
                required
              />
              <small>Введите уникальное имя для этого аккаунта</small>
            </div>
            <button type="submit">Продолжить</button>
          </form>
          <a href="/" className="back-link">← Вернуться на главную</a>
        </div>
      </div>
    )
  }

  return (
    <div className="login-page">
      <div className="login-container">
        <h1>🔐 Telegram Авторизация</h1>
        <p className="subtitle">
          {requiresPassword ? 'Введите пароль для завершения авторизации' : 'Отсканируйте QR-код для подключения'}
        </p>

        {!requiresPassword && (
          <div className="instructions">
            <strong>Инструкция:</strong>
            <ol>
              <li>Откройте Telegram на телефоне</li>
              <li>Перейдите в Настройки → Устройства → Связанные устройства</li>
              <li>Нажмите "Подключить устройство"</li>
              <li>Отсканируйте QR-код ниже</li>
            </ol>
          </div>
        )}

        {requiresPassword ? (
          <div className="password-form">
            <label htmlFor="passwordInput"><strong>Пароль 2FA:</strong></label>
            <input
              type="password"
              id="passwordInput"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && submitPassword()}
              placeholder="Введите пароль"
              autoComplete="off"
            />
            <button onClick={submitPassword} disabled={loading || !password}>
              {loading ? 'Проверка...' : 'Отправить пароль'}
            </button>
          </div>
        ) : (
          <div className="qr-container">
            {loading && !qrCode && <div className="loading">Загрузка QR-кода...</div>}
            {qrCode && (
              <img
                src={`data:image/png;base64,${qrCode}`}
                alt="QR Code"
                className="qr-image"
              />
            )}
          </div>
        )}

        {status && (
          <div className={`status ${status.includes('✓') ? 'success' : status.includes('✗') || status.includes('Ошибка') ? 'error' : 'waiting'}`}>
            {status}
          </div>
        )}

        {!requiresPassword && qrCode && (
          <button onClick={() => startQRLogin(accountNameParam)} disabled={loading} className="refresh-btn">
            Обновить QR-код
          </button>
        )}
      </div>
    </div>
  )
}

export default LoginPage

