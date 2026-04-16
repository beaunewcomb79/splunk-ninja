import React from 'react'
import ReactDOM from 'react-dom/client'
import { HashRouter } from 'react-router-dom'
import App from './App'
import './index.css'

function mount() {
  // Find #root — may be in Splunk's HTML panel or at document level
  let root = document.getElementById('root')
  if (!root) {
    // Splunk Simple XML: create root inside .dashboard-body or body
    const container = document.querySelector('.dashboard-body') ?? document.body
    root = document.createElement('div')
    root.id = 'root'
    container.appendChild(root)
  }
  ReactDOM.createRoot(root).render(
    <React.StrictMode>
      <HashRouter>
        <App />
      </HashRouter>
    </React.StrictMode>,
  )
}

// Wait for DOM — Splunk may load our script before the HTML panel renders
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', mount)
} else {
  mount()
}
