import serial
import time
import sys

class ArduinoReader:
    def __init__(self, port=None, baudrate=9600):
        self.port = port
        self.baudrate = baudrate
        self.connection = None
        
    def detect_port(self):
        """Intenta detectar el puerto automáticamente"""
        ports = []
        
        # Windows
        if sys.platform.startswith('win'):
            ports = [f'COM{i}' for i in range(1, 10)]
        # Linux
        elif sys.platform.startswith('linux'):
            ports = ['/dev/ttyUSB0', '/dev/ttyUSB1', '/dev/ttyACM0', '/dev/ttyACM1']
        # Mac
        elif sys.platform.startswith('darwin'):
            ports = ['/dev/tty.usbmodem14101', '/dev/tty.usbmodem14102', '/dev/tty.usbserial']
        
        for port in ports:
            try:
                test_serial = serial.Serial(port, self.baudrate, timeout=1)
                test_serial.close()
                print(f"✅ Puerto detectado: {port}")
                return port
            except:
                continue
        
        print("❌ No se pudo detectar el puerto automáticamente")
        return None
    
    def connect(self, port=None):
        """Conectar al Arduino"""
        if port:
            self.port = port
        else:
            self.port = self.detect_port()
            
        if not self.port:
            return False
            
        try:
            self.connection = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(2)  # Esperar inicialización del Arduino
            
            # 🔄 AGREGAR ESTAS LÍNEAS:
            self.connection.reset_input_buffer()  # Limpiar buffer
            self.connection.reset_output_buffer()
            
            print(f"✅ Conectado a Arduino en {self.port}")
            return True
        except Exception as e:
            print(f"❌ Error conectando: {e}")
            return False
    
    def read_line(self):
        """Leer una línea del Arduino"""
        if not self.connection or not self.connection.is_open:
            return None
            
        try:
            if self.connection.in_waiting > 0:
                raw_data = self.connection.readline()
                print(f"🔢 Raw bytes: {raw_data}")  # Debug
                try:
                    line = raw_data.decode('utf-8').strip()
                    return line
                except UnicodeDecodeError:
                    # Intentar otras codificaciones
                    try:
                        line = raw_data.decode('latin-1').strip()
                        return line
                    except:
                        return None
        except Exception as e:
            print(f"❌ Error leyendo: {e}")
            
        return None
    
    def close(self):
        """Cerrar conexión"""
        if self.connection and self.connection.is_open:
            self.connection.close()
            print("🔌 Conexión cerrada")

def procesar_lectura(linea):
    """Procesa la línea del Arduino SEN0203 y convierte voltaje a pulsos"""
    try:
        print(f"📄 Raw data: {linea}")
        
        # Tu formato: "Lectura ADC: 512	Voltaje: 2.501 V"
        if 'Voltaje:' in linea and 'V' in linea:
            # Extraer el número del voltaje
            voltaje_str = linea.split('Voltaje:')[1].split('V')[0].strip()
            voltaje = float(voltaje_str)
            
            # Convertir voltaje a pulsos (BPM)
            pulsos = convertir_voltaje_a_pulsos(voltaje)
            
            print(f"🔌 Voltaje: {voltaje} V → ❤️ {pulsos} BPM")
            return pulsos
                
    except Exception as e:
        print(f"❌ Error procesando línea: {e}")
    
    return None

def convertir_voltaje_a_pulsos(voltaje):
    """
    Convierte voltaje del sensor SEN0203 a pulsos cardíacos (BPM)
    FÓRMULA DE EJEMPLO - DEBES CALIBRAR CON TUS DATOS REALES
    """
    # ⚠️ CALIBRAR ESTOS VALORES SEGÚN TU SENSOR ⚠️
    
    # Para el sensor SEN0203, el voltaje suele variar con los latidos
    # Esta es una conversión básica - AJUSTA SEGÚN TUS PRUEBAS
    
    if voltaje < 1.0:
        pulsos = 60   # Reposo completo
    elif voltaje < 1.5:
        pulsos = 65   # Reposo ligero
    elif voltaje < 2.0:
        pulsos = 70   # Reposo normal
    elif voltaje < 2.2:
        pulsos = 75   # Actividad muy ligera
    elif voltaje < 2.5:
        pulsos = 80   # Actividad muy ligera
    elif voltaje < 3.0:
        pulsos = 90   # Actividad ligera
    elif voltaje < 3.5:
        pulsos = 100  # Actividad moderada
    elif voltaje < 3.6:
        pulsos = 103  # Actividad moderada
    elif voltaje < 3.7:
        pulsos = 105  # Actividad moderada
    elif voltaje < 3.8:
        pulsos = 108  # Actividad moderada
    elif voltaje < 3.9:
        pulsos = 111  # Actividad intenso
    elif voltaje < 4.0:
        pulsos = 114  # Actividad intensa
    elif voltaje < 4.1:
        pulsos = 117  # Actividad intensa
    elif voltaje < 4.2:
        pulsos = 120  # Actividad intensa
    elif voltaje < 4.3:
        pulsos = 123  # Esfuerzo máximo
    elif voltaje < 4.4:
        pulsos = 126  # Esfuerzo máximo
    elif voltaje < 4.5:
        pulsos = 129  # Esfuerzo máximo
    elif voltaje < 4.6:
        pulsos = 132  # Esfuerzo máximo
    elif voltaje < 4.7:
        pulsos = 135  # Esfuerzo máximo
    elif voltaje < 4.8:
        pulsos = 138  # Esfuerzo máximo
    elif voltaje < 4.9:
        pulsos = 140  # Esfuerzo máximo
    
    else:
        pulsos = 120  # Esfuerzo máximo
    
    # Asegurar que esté en rango razonable
    pulsos = max(40, min(200, pulsos))
    
    return pulsos