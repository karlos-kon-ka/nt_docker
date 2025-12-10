import { useState, useEffect, useCallback } from 'react'
import { motion } from 'framer-motion'
import { Filter, RefreshCw, AlertTriangle, AlertCircle, Info, Clock, User as UserIcon } from 'lucide-react'
import webSocketService from '../lib/websocket'
import './AlertasList.css'

function AlertasList() {
  const [alertas, setAlertas] = useState([])
  const [filtro, setFiltro] = useState('todos')
  const [isConnected, setIsConnected] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)

  useEffect(() => {
    webSocketService.connect()
    
    const handleConnectionChange = (data) => {
      setIsConnected(data.connected)
    }

    const handleNewAlert = (nuevaAlerta) => {
      setAlertas(prev => [nuevaAlerta, ...prev].slice(0, 50))
    }

    webSocketService.on('connection_change', handleConnectionChange)
    webSocketService.on('nueva_alerta', handleNewAlert)
    webSocketService.on('estado_inicial', (data) => {
      if (data.alertas_recientes) {
        setAlertas(data.alertas_recientes)
      }
    })

    fetchAlertas()

    return () => {
      webSocketService.disconnect()
    }
  }, [])

  const fetchAlertas = useCallback(async () => {
    try {
      const response = await fetch('http://localhost:5000/api/alertas?limit=50')
      const data = await response.json()
      if (data.status === 'success') {
        setAlertas(data.alertas)
      }
    } catch (error) {
      console.error('Error cargando alertas:', error)
    }
  }, [])

  const handleRefresh = async () => {
    setIsRefreshing(true)
    await fetchAlertas()
    setTimeout(() => setIsRefreshing(false), 500)
  }

  const alertasFiltradas = alertas.filter(alerta => 
    filtro === 'todos' || alerta.riesgo === filtro
  )

  const getRiesgoConfig = (riesgo) => {
    const configs = {
      alto: {
        color: '#ef4444',
        icon: <AlertTriangle size={16} />,
        label: 'ALTO'
      },
      medio: {
        color: '#f59e0b',
        icon: <AlertCircle size={16} />,
        label: 'MEDIO'
      },
      bajo: {
        color: '#10b981',
        icon: <Info size={16} />,
        label: 'BAJO'
      }
    }
    return configs[riesgo] || configs.bajo
  }

  return (
    <div className="alertas-panel">
      {/* Panel Header */}
      <div className="panel-header">
        <div className="panel-title">
          <h2>Alertas en Tiempo Real</h2>
          <p>Monitoreo activo de conversaciones</p>
        </div>
        
        <div className="panel-controls">
          <div className="filter-control">
            <Filter size={18} />
            <select 
              value={filtro} 
              onChange={(e) => setFiltro(e.target.value)}
              className="filter-select"
            >
              <option value="todos">Todas las alertas</option>
              <option value="alto">Alto riesgo</option>
              <option value="medio">Medio riesgo</option>
              <option value="bajo">Bajo riesgo</option>
            </select>
          </div>
          
          <button 
            onClick={handleRefresh} 
            className="refresh-button"
            disabled={isRefreshing}
          >
            <RefreshCw size={18} className={isRefreshing ? 'spinning' : ''} />
            Actualizar
          </button>
        </div>
      </div>

      {/* Connection Status */}
      <div className={`connection-banner ${isConnected ? 'connected' : 'disconnected'}`}>
        <div className="status-indicator" />
        <span>
          {isConnected 
            ? '✅ Conectado al servidor Flask - Recibiendo alertas en tiempo real'
            : '❌ Desconectado - Inicia el servidor Flask en puerto 5000'
          }
        </span>
      </div>

      {/* Alertas List */}
      <div className="alertas-container">
        {alertasFiltradas.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">📭</div>
            <h3>No hay alertas</h3>
            <p>
              {filtro !== 'todos' 
                ? `No hay alertas de ${filtro} riesgo en este momento`
                : 'El sistema está monitoreando activamente todas las conversaciones'
              }
            </p>
          </div>
        ) : (
          <div className="alertas-list">
            {alertasFiltradas.map((alerta, index) => {
              const config = getRiesgoConfig(alerta.riesgo)
              return (
                <motion.div
                  key={alerta.id}
                  className="alerta-card"
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  {/* Alerta Header */}
                  <div className="alerta-header">
                    <div className="riesgo-tag" style={{ backgroundColor: config.color }}>
                      {config.icon}
                      <span>{config.label}</span>
                    </div>
                    
                    <div className="alerta-meta">
                      <div className="meta-item">
                        <Clock size={14} />
                        <span>{new Date(alerta.timestamp).toLocaleTimeString()}</span>
                      </div>
                      
                      {alerta.sesion_id && (
                        <div className="meta-item">
                          <UserIcon size={14} />
                          <span>ID: {alerta.sesion_id.substring(0, 8)}</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Alerta Content */}
                  <div className="alerta-content">
                    <div className="message-section">
                      <div className="section-label">Mensaje del usuario</div>
                      <div className="message-content">{alerta.mensaje}</div>
                    </div>
                    
                    <div className="response-section">
                      <div className="section-label">Respuesta del sistema</div>
                      <div className="response-content">{alerta.respuesta}</div>
                    </div>
                  </div>
                </motion.div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}

export default AlertasList