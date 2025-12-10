import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Shield, Activity, Bell, LogOut, User } from 'lucide-react'
import './App.css'
import AlertasList from './components/AlertasList'
import webSocketService from './lib/websocket'
import { useAuth, ProtectedRoute } from './components/AuthContext'

function App() {
  const [connectionStatus, setConnectionStatus] = useState('disconnected')
  const [notificationCount, setNotificationCount] = useState(0)
  const [systemStats, setSystemStats] = useState({
    activeSessions: 0,
    alertsToday: 0,
    avgResponseTime: '0.2s'
  })
  const { user, logout } = useAuth()

  useEffect(() => {
    // Conexión WebSocket
    webSocketService.connect()

    webSocketService.on('connection_change', (data) => {
      setConnectionStatus(data.connected ? 'connected' : 'disconnected')
    })

    webSocketService.on('nueva_alerta', () => {
      setNotificationCount(prev => prev + 1)
      setSystemStats(prev => ({
        ...prev,
        alertsToday: prev.alertsToday + 1
      }))
    })

    // Simular datos del sistema
    const interval = setInterval(() => {
      setSystemStats(prev => ({
        ...prev,
        activeSessions: Math.floor(Math.random() * 30) + 10
      }))
    }, 10000)

    return () => {
      clearInterval(interval)
      webSocketService.disconnect()
    }
  }, [])

  return (
    <div className="app">
      {/* Header Simple */}
      <header className="header">
        <div className="header-content">
          <div className="brand">
            <div className="brand-icon">
              <Shield size={28} />
            </div>
            <div className="brand-text">
              <h1>Guardian<span className="ai">AI</span></h1>
              <p className="tagline">Panel de Seguridad</p>
            </div>
          </div>

          <div className="header-actions">
            <div className="connection-status">
              <div className={`status-dot ${connectionStatus}`} />
              <span>{connectionStatus === 'connected' ? 'Conectado' : 'Desconectado'}</span>
            </div>

            <div className="notifications">
              <Bell size={20} />
              {notificationCount > 0 && (
                <span className="notification-count">{notificationCount}</span>
              )}
            </div>

            <div className="user-menu">
              <div className="user-info">
                <User size={16} />
                <span>{user?.name || 'Usuario'}</span>
              </div>
              <button onClick={logout} className="logout-btn" title="Cerrar sesión">
                <LogOut size={16} />
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Stats Bar Simple */}
      <div className="stats-bar">
        <div className="stat-item">
          <Activity size={18} />
          <div className="stat-content">
            <div className="stat-value">{systemStats.activeSessions}</div>
            <div className="stat-label">Sesiones Activas</div>
          </div>
        </div>

        <div className="stat-item">
          <div className="stat-icon">🛡️</div>
          <div className="stat-content">
            <div className="stat-value">{systemStats.alertsToday}</div>
            <div className="stat-label">Alertas Hoy</div>
          </div>
        </div>

        <div className="stat-item">
          <div className="stat-icon">⚡</div>
          <div className="stat-content">
            <div className="stat-value">{systemStats.avgResponseTime}</div>
            <div className="stat-label">Respuesta</div>
          </div>
        </div>

        <div className="stat-item">
          <div className={`status-indicator ${connectionStatus}`}>
            {connectionStatus === 'connected' ? '✓' : '✗'}
          </div>
          <div className="stat-content">
            <div className="stat-value">Sistema</div>
            <div className="stat-label">
              {connectionStatus === 'connected' ? 'Operativo' : 'Offline'}
            </div>
          </div>
        </div>
      </div>

      {/* Contenido Principal */}
      <main className="main-content">
        <AlertasList />
      </main>

      {/* Footer Simple */}
      <footer className="footer">
        <p>© 2024 GuardianAI - Sistema de protección infantil en tiempo real</p>
        <p className="footer-info">Usuario: {user?.username} | Rol: {user?.role === 'admin' ? 'Administrador' : 'Operador'}</p>
      </footer>
    </div>
  )
}

// Componente principal con autenticación
export default function AppWrapper() {
  return (
    <ProtectedRoute>
      <App />
    </ProtectedRoute>
  )
}