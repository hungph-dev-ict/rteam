import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// import './index.css' // PHASE 6 (dark theme of the full UI)
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
