import { io } from 'socket.io-client';

class WebSocketService {
  constructor() {
    this.socket = null;
    this.isConnected = false;
    this.listeners = new Map();
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
  }

  connect() {
    if (this.socket && this.isConnected) return;

    console.log('🔗 Conectando WebSocket al chatbot...');
    
    // Conexión al servidor Flask (puerto 5000)
    this.socket = io('http://localhost:5000', {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: this.maxReconnectAttempts,
      reconnectionDelay: 1000,
      timeout: 20000
    });

    // Eventos del socket
    this.socket.on('connect', () => {
      console.log('✅ Conectado al panel de alertas');
      this.isConnected = true;
      this.reconnectAttempts = 0;
      this.emit('connection_change', { connected: true });
    });

    this.socket.on('connect_error', (error) => {
      console.error('❌ Error conexión WebSocket:', error);
      this.isConnected = false;
    });

    this.socket.on('disconnect', (reason) => {
      console.log('📡 Desconectado:', reason);
      this.isConnected = false;
      this.emit('connection_change', { connected: false });
    });

    this.socket.on('nueva_alerta', (alerta) => {
      console.log('🚨 Nueva alerta recibida:', alerta);
      this.emit('nueva_alerta', alerta);
    });

    this.socket.on('estado_inicial', (data) => {
      console.log('📊 Estado inicial:', data);
      this.emit('estado_inicial', data);
    });
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
      this.isConnected = false;
    }
  }

  on(event, callback) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, []);
    }
    this.listeners.get(event).push(callback);
  }

  off(event, callback) {
    if (this.listeners.has(event)) {
      const listeners = this.listeners.get(event);
      const index = listeners.indexOf(callback);
      if (index > -1) listeners.splice(index, 1);
    }
  }

  emit(event, data) {
    if (this.listeners.has(event)) {
      this.listeners.get(event).forEach(callback => {
        try {
          callback(data);
        } catch (error) {
          console.error(`Error en listener ${event}:`, error);
        }
      });
    }
  }

  getConnectionStatus() {
    return this.isConnected;
  }
}

// Singleton
const webSocketService = new WebSocketService();
export default webSocketService;