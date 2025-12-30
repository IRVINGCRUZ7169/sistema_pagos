
import requests
import argparse
import sys
import json
import os
from datetime import datetime

class LukaGateway:
    def __init__(self, username=None, password=None, environment="qa"):
        self.username = username or os.getenv("LUKA_USERNAME", "test_user")
        self.password = password or os.getenv("LUKA_PASSWORD", "test_pass")
        # Nuevos parámetros de configuración sugeridos
        self.cuenta = os.getenv("LUKA_ACCOUNT", "01740000000000000000") # Cuenta Banplus Comercio
        self.rif = os.getenv("LUKA_RIF", "J000000000") # RIF Comercio
        
        # Directorio para guardar respuestas
        self.output_dir = os.path.join(os.path.dirname(__file__), "../pagosmovil")
        os.makedirs(self.output_dir, exist_ok=True)
        
        if environment == "prod":
            self.base_url = "https://api.lukapay.io"
        else:
            self.base_url = "https://luka-api-qa.payco.net.ve"
            
        self.token = None

    def login(self):
        """
        Autentica y obtiene el token JWT.
        """
        # Endpoint hipotético basado en prácticas comunes y docs parciales
        login_url = f"{self.base_url}/api/v1/Auth/login" 
        
        payload = {
            "Username": self.username,
            "Password": self.password
        }
        
        try:
            # En un caso real, descomentar el request
            # response = requests.post(login_url, json=payload)
            # response.raise_for_status()
            # self.token = response.json().get("token")
            
            # Simulando token para desarrollo sin credenciales reales
            print(f"[MOCK] Login exitoso para {self.username}")
            self.token = "mock_jwt_token_example"
            
        except Exception as e:
            print(f"Error en login: {e}")
            raise

    def validate_banplus(self, cedula, telefono, banco_codigo, monto, referencia, fecha=None, base_filename=None):
        """
        Envía consulta de pago móvil al endpoint de Banplus.
        """
        if not self.token:
            self.login()
            
        endpoint = f"{self.base_url}/api/v1/transaccion/banplus.p2c"
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
            "userIp": "127.0.0.1" # Debería ser la IP real del cliente
        }
        
        # Formatear fecha si es necesario (YYYY-MM-DD)
        if not fecha:
            fecha = datetime.now().strftime("%Y-%m-%d")

        payload = {
            "NombrePagador": "Desconocido", 
            "CodigoBancoPagador": banco_codigo,
            "TelefonoPagador": telefono,
            "Cedula": cedula, # Cédula/RIF enviado desde el formulario
            "NumeroReferencia": referencia,
            "Monto": float(monto),
            "Email": "cliente@example.com", 
            "IdTraza": str(datetime.now().timestamp()).replace('.', ''),
            "Referencia": referencia,
            "idCanal": 2, 
            "FechaMovimiento": fecha,
            # Campos adicionales de configuración del comercio
            "NumeroCuenta": self.cuenta,
            "RifComercio": self.rif
        }
        
        print(f"Enviando consulta a: {endpoint}")
        print(f"Payload: {json.dumps(payload, indent=2)}")
        
        try:
            # En un caso real, descomentar request
            # response = requests.post(endpoint, json=payload, headers=headers)
            # response.raise_for_status()
            # return response.json()
            
            # Simulando respuesta positiva
            print("[MOCK] Respuesta de Banplus recibida")
            response_data = {
                "codigo": "00",
                "mensaje": "Transacción Exitosa",
                "referencia": referencia,
                "data": payload
            }
            
            self._save_response(referencia, response_data, base_filename)
            return response_data
            
        except Exception as e:
            print(f"Error en validación Banplus: {e}")
             # Retornar error estructurado
            error_data = {
                "codigo": "99",
                "mensaje": f"Error de comunicación: {str(e)}"
            }
            self._save_response(referencia, error_data, base_filename)
            return error_data

    def _save_response(self, referencia, data, base_filename=None):
        """Guarda la respuesta en un archivo JSON en el directorio pagosmovil"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            if base_filename:
                # Usar formato solicitado: PM + nombre_original_uploads
                filename = f"PM{base_filename}.json"
            else:
                filename = f"luka_{referencia}_{timestamp}.json"
                
            filepath = os.path.join(self.output_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            print(f"Respuesta guardada en: {filepath}")
        except Exception as e:
            print(f"Error guardando respuesta en archivo: {e}")

def main():
    parser = argparse.ArgumentParser(description='Script para consultar Pago Móvil a través de Lukapay (Banplus)')
    parser.add_argument('--cedula', required=True, help='Cédula del pagador (ej. V12345678)')
    parser.add_argument('--telefono', required=True, help='Teléfono del pagador (ej. 584141234567)')
    parser.add_argument('--banco', required=True, help='Código bancario del pagador (ej. 0102)')
    parser.add_argument('--monto', required=True, type=float, help='Monto del pago')
    parser.add_argument('--referencia', required=True, help='Número de referencia del pago')
    parser.add_argument('--env', default='qa', choices=['qa', 'prod'], help='Entorno de ejecución')
    
    args = parser.parse_args()
    
    gateway = LukaGateway(environment=args.env)
    
    # Intenta validar
    result = gateway.validate_banplus(
        cedula=args.cedula,
        telefono=args.telefono,
        banco_codigo=args.banco,
        monto=args.monto,
        referencia=args.referencia
    )
    
    # Imprime resultado en JSON para que pueda ser consumido por otros procesos
    print(json.dumps(result, indent=4, ensure_ascii=False))

if __name__ == "__main__":
    main()
