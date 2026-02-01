import { useState, useEffect } from 'react'
import { getAccounts, switchAccount } from '../services/api'
import { storage } from '../utils/localStorage'
import './AccountSelector.css'

function AccountSelector({ onAccountChange }) {
  const [accounts, setAccounts] = useState([])
  const [loading, setLoading] = useState(true)
  const [currentAccount, setCurrentAccount] = useState(null)

  useEffect(() => {
    loadAccounts()
  }, [])

  const loadAccounts = async () => {
    try {
      setLoading(true)
      const accountsList = await getAccounts()
      setAccounts(accountsList)
      
      // Пытаемся восстановить сохраненный аккаунт
      const savedAccount = storage.getCurrentAccount()
      let accountToUse = null
      
      if (savedAccount) {
        // Проверяем, существует ли сохраненный аккаунт в списке
        const savedAccountExists = accountsList.find(acc => acc.account_name === savedAccount)
        if (savedAccountExists) {
          accountToUse = savedAccount
          // Если сохраненный аккаунт не активен, переключаемся на него
          if (!savedAccountExists.is_active) {
            try {
              await switchAccount(savedAccount)
            } catch (error) {
              console.error('Ошибка переключения на сохраненный аккаунт:', error)
            }
          }
        }
      }
      
      // Если сохраненного аккаунта нет или он не найден, используем активный
      if (!accountToUse) {
        const active = accountsList.find(acc => acc.is_active)
        if (active) {
          accountToUse = active.account_name
        }
      }
      
      if (accountToUse) {
        setCurrentAccount(accountToUse)
        storage.saveCurrentAccount(accountToUse)
        if (onAccountChange) {
          onAccountChange(accountToUse)
        }
      }
    } catch (error) {
      console.error('Ошибка загрузки аккаунтов:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleSwitch = async (accountName) => {
    try {
      await switchAccount(accountName)
      setCurrentAccount(accountName)
      storage.saveCurrentAccount(accountName)
      if (onAccountChange) {
        onAccountChange(accountName)
      }
      // Перезагружаем страницу для обновления данных
      window.location.reload()
    } catch (error) {
      console.error('Ошибка переключения аккаунта:', error)
      alert('Ошибка переключения аккаунта: ' + (error.response?.data?.detail || error.message))
    }
  }

  if (loading) {
    return (
      <div className="account-selector">
        <select disabled>
          <option>Загрузка...</option>
        </select>
      </div>
    )
  }

  return (
    <div className="account-selector">
      <select
        value={currentAccount || ''}
        onChange={(e) => handleSwitch(e.target.value)}
        className="account-select"
      >
        {accounts.length === 0 ? (
          <option value="">Нет аккаунтов</option>
        ) : (
          accounts.map(account => (
            <option key={account.account_name} value={account.account_name}>
              {account.account_name}
              {account.first_name ? ` (${account.first_name})` : ''}
              {account.is_active ? ' ✓' : ''}
            </option>
          ))
        )}
      </select>
      <button
        className="add-account-btn"
        onClick={() => window.location.href = '/login'}
      >
        + Добавить аккаунт
      </button>
    </div>
  )
}

export default AccountSelector

