import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import SummarizePage from './pages/SummarizePage'
import LoginPage from './pages/LoginPage'
import './App.css'

function App() {
  return (
    <Router>
      <div className="app">
        <Routes>
          <Route path="/" element={<SummarizePage />} />
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </div>
    </Router>
  )
}

export default App

