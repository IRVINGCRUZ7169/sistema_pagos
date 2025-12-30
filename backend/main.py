from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from datetime import datetime
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import shutil
import os
import uuid
from typing import Optional
from ocr_engine import PaymentOCR
from luka_gateway import LukaGateway

from luka_gateway import LukaGateway

# Instanciar gateway (asegurar variables de entorno LUKA_USERNAME y LUKA_PASSWORD)
gateway = LukaGateway()

app = FastAPI(title="Sistema de Validación de Pagos")

from fastapi.staticfiles import StaticFiles

# Configurar CORS (Permitir todo por ahora para desarrollo)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar archivos estáticos del frontend
# Asumimos que la carpeta 'frontend' está al mismo nivel que 'backend' (../frontend)
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "../frontend")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# Ruta raíz para servir el index.html
@app.get("/")
async def read_root():
    return JSONResponse(content={"message": "Bienvenido al Sistema de Pagos. Acceda a /static/index.html para ver la interfaz."})

# Opcional: Servir index.html directamente en /app si se prefiere
@app.get("/app")
async def read_app():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

# Configuración
UPLOAD_DIR = "../uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Instanciar motor OCR
ocr_engine = PaymentOCR()

@app.post("/process-image")
async def process_image(
    cedula_rif: str = Form(...),
    telefono_pagador: str = Form(...),
    fecha_pago: str = Form(...),
    banco_emisor: str = Form(...),
    file: UploadFile = File(...)
):
    """
    Paso 1: Recibe imagen y datos. Ejecuta OCR y devuelve datos extraídos.
    NO realiza validación bancaria aún.
    """
    
    # 1. Guardar imagen temporalmente
    extension = os.path.splitext(file.filename)[1]
    temp_filename = f"{uuid.uuid4()}{extension}"
    temp_path = os.path.join(UPLOAD_DIR, temp_filename)
    
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        print(f"Imagen guardada en: {temp_path}")

        # Generar timestamp para el nombre del archivo
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"{cedula_rif}_{timestamp_str}"

        # 2. Ejecutar OCR y Parser
        try:
            extracted_text = ocr_engine.extract_text(temp_path)
            
            # Guardar texto extraído
            txt_filename = f"{base_name}.txt"
            txt_path = os.path.join(UPLOAD_DIR, txt_filename)
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(extracted_text)
            print(f"Texto OCR guardado en: {txt_path}")

            parsed_data = ocr_engine.parse_data(extracted_text)
        except Exception as e:
            print(f"Error OCR: {e}")
            raise HTTPException(status_code=500, detail=f"Error procesando la imagen: {str(e)}")

        # 4. Construir JSON final
        payload = {
            "usuario_data": {
                "cedula_rif": cedula_rif,
                "telefono_pagador": telefono_pagador,
                "fecha_declarada": fecha_pago,
                "banco_declarado": banco_emisor
            },
            "pago_data": {
                "banco": parsed_data.get("banco", "No detectado"),
                "monto": parsed_data.get("monto", "No detectado"),
                "referencia": parsed_data.get("referencia", "No detectada"),
                "fecha_detectada": parsed_data.get("fecha", "No detectada")
            },
            "metadata": {
                "imagen_procesada": True,
                "timestamp": datetime.now().isoformat()
            }
        }

        # 5. Guardar JSON en archivo físico
        json_filename = f"{base_name}.json"
        json_path = os.path.join(UPLOAD_DIR, json_filename)
        
        import json
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
            
        print(f"JSON guardado en: {json_path}")
        
        return {
            "status": "success",
            "message": f"Imagen procesada. Datos guardados en '{json_filename}'",
            "data": payload,
            "json_file": json_path,
            "ocr_text_file": txt_path,
            "base_name": base_name # Add base_name for frontend use
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # Limpiar archivo temporal
        if os.path.exists(temp_path):
            os.remove(temp_path)

from pydantic import BaseModel

class VerificationRequest(BaseModel):
    cedula_rif: str
    telefono_pagador: str
    banco_emisor: str
    monto: float
    referencia: str
    base_name: Optional[str] = None # Added optional base_name

@app.post("/verify-bank")
async def verify_bank(request: VerificationRequest):
    """
    Paso 2: Recibe los datos confirmados por el usuario y consulta a Lukapay.
    """
    print(f"--- INICIO SOLICITUD VERIFY-BANK ---")
    print(f"Datos recibidos: {request}")
    try:
        # El frontend ahora envía directamente el código (ej. "0102")
        codigo_banco = request.banco_emisor
        print(f"Banco emisivo (Código): {codigo_banco}")
        print(f"Nombre base archivo: {request.base_name}")
        
        print("Llamando a gateway.validate_banplus...")
        validation_result = gateway.validate_banplus(
            cedula=request.cedula_rif,
            telefono=request.telefono_pagador, 
            banco_codigo=codigo_banco,
            monto=request.monto,
            referencia=request.referencia,
            base_filename=request.base_name # Pass new param
        )
        print(f"Resultado Gateway: {validation_result}")
        print(f"--- FIN SOLICITUD VERIFY-BANK (EXITO) ---")
        return validation_result

    except Exception as e:
        print(f"!!! EXCEPCION EN VERIFY-BANK !!!")
        print(f"Tipo: {type(e)}")
        print(f"Mensaje: {e}")
        import traceback
        traceback.print_exc()
        # Devolver el error como JSON 200 para que el frontend lo muestre bonito en vez de 500
        return JSONResponse(
            status_code=200, 
            content={
                "codigo": "99", 
                "mensaje": f"Error interno Servidor: {str(e)}",
                "referencia": request.referencia
            }
        )
