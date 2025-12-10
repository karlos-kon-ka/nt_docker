import './Header.css'

function Header() {
  return (
    <header className="admin-header">
      <div className="header-content">
        <div className="logo">
          <h1>🛡️ Panel Admin - Santiator</h1>
          <p>Monitor de alertas y seguridad</p>
        </div>
        <div className="status">
          <span className="status-indicator online"></span>
          Sistema Activo
        </div>
      </div>
    </header>
  )
}

export default Header