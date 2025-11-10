import requests
import time
import json
from serial_reader import ArduinoReader, procesar_lectura

class ArduinoBridge:
    def __init__(self, ec2_url, device_id="arduino_001"):
        self.ec2_url = ec2_url
        self.device_id = device_id
        self.reader = ArduinoReader()
        self.ultima_lectura = None
        
    def start(self, port=None):
        """Iniciar el bridge"""
        print("🚀 Iniciando Arduino Bridge...")
        
        if not self.reader.connect(port):
            print("❌ No se pudo conectar al Arduino")
            return False
            
        print("✅ Conectado al Arduino. Iniciando envío de datos...")
        self.main_loop()
        
    def enviar_a_ec2(self, pulsos):
        """Enviar lectura al servidor EC2"""
        data = {
            "device_id": self.device_id,
            "pulsos": pulsos,
            "timestamp": time.time(),
            "user_id": 1  # Puedes cambiar esto según tu usuario
        }
        
        try:
            response = requests.post(self.ec2_url, json=data, timeout=10)
            if response.status_code == 200:
                print(f"✅ {pulsos} bpm → EC2")
                return True
            else:
                print(f"❌ Error HTTP {response.status_code}: {response.text}")
                return False
        except Exception as e:
            print(f"❌ Error de conexión: {e}")
            return False
    
    def main_loop(self):
        """Loop principal de lectura y envío"""
        contador = 0
        
        try:
            while True:
                # Leer del Arduino
                linea = self.reader.read_line()
                
                if linea:
                    pulsos = procesar_lectura(linea)
                    
                    if pulsos and self.es_lectura_valida(pulsos):
                        self.ultima_lectura = pulsos
                        contador += 1
                        
                        # Enviar cada lectura (o puedes cambiar esto)
                        success = self.enviar_a_ec2(pulsos)
                        
                        print(f"📊 Estadísticas: {contador} lecturas enviadas")
                
                time.sleep(1)  # Pequeña pausa entre lecturas
                
        except KeyboardInterrupt:
            print("\n🛑 Deteniendo bridge...")
        finally:
            self.reader.close()
    
    def es_lectura_valida(self, pulsos):
        """Validar que los pulsos estén en rango razonable"""
        return 40 <= pulsos <= 200

# Configuración
if __name__ == "__main__":
    # ⚠️ CORREGIR CON EL PREFIJO /user
    EC2_URL = "http://3.129.244.30:6002/user/api/pulsos"  # ← URL CORRECTA
    
    PORT = "COM4"  # Tu puerto Arduino
    
    bridge = ArduinoBridge(EC2_URL, "arduino_sensor_01")
    bridge.start(PORT)