import './Estadisticas.css'

function Estadisticas({ data }) {
  const stats = [
    {
      title: 'Total Alertas',
      value: data.total_alertas || 0,
      color: '#e74c3c',
      icon: '🚨'
    },
    {
      title: 'Alertas Hoy', 
      value: data.alertas_hoy || 0,
      color: '#f39c12',
      icon: '📅'
    },
    {
      title: 'Alto Riesgo',
      value: data.nivel_alto || 0,
      color: '#c0392b',
      icon: '🔴'
    },
    {
      title: 'Medio Riesgo',
      value: data.nivel_medio || 0,
      color: '#e67e22',
      icon: '🟠'
    }
  ]

  return (
    <div className="estadisticas-grid">
      {stats.map((stat, index) => (
        <div key={index} className="stat-card">
          <div className="stat-icon" style={{ backgroundColor: stat.color }}>
            {stat.icon}
          </div>
          <div className="stat-info">
            <h3>{stat.value}</h3>
            <p>{stat.title}</p>
          </div>
        </div>
      ))}
    </div>
  )
}

export default Estadisticas