import cv2
import pytesseract
import os
import re
from PIL import Image, ImageOps
import numpy as np
from datetime import datetime

class PaymentOCR:
    def __init__(self, tesseract_cmd=r'C:\Program Files\Tesseract-OCR\tesseract.exe'):
        self.tesseract_cmd = tesseract_cmd
        pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

    def extract_text(self, image_path: str, lang: str = 'spa') -> str:
        """
        Lee una imagen y extrae el texto usando Tesseract.
        Optimizado para móviles: maneja rotación EXIF y redimensiona si es muy grande.
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"La imagen no existe: {image_path}")

        try:
            # Cargar con PIL para manejar metadatos
            image = Image.open(image_path)
            
            # Corregir orientación basada en EXIF (común en fotos de celular)
            image = ImageOps.exif_transpose(image)
            
            # Redimensionar si es muy grande para acelerar OCR (ej. > 1600px de ancho)
            max_dimension = 1600
            if max(image.size) > max_dimension:
                scale = max_dimension / max(image.size)
                new_size = (int(image.width * scale), int(image.height * scale))
                image = image.resize(new_size, Image.Resampling.LANCZOS)

            # Convertir a escala de grises usando PIL
            image = image.convert('L')
            
            # Extracción directa desde objeto PIL
            text = pytesseract.image_to_string(image, lang=lang)
            return text.strip()

        except Exception as e:
            raise ValueError(f"Error procesando la imagen: {str(e)}")

    def parse_data(self, text: str) -> dict:
        """
        Intenta extraer datos estructurados del texto crudo.
        Nota: Esto usa expresiones regulares básicas y puede necesitar ajustes
        dependiendo del formato exacto de los bancos.
        """
        # Normalizar texto: mayúsculas y quitar líneas vacías
        lines = [line.strip().upper() for line in text.split('\n') if line.strip()]
        full_text_upper = "\n".join(lines)

        data = {
            "banco": None,
            "monto": None,
            "referencia": None,
            "fecha": None,
            "raw_text": text
        }

        # 1. Detectar Banco (Lista de bancos comunes en Venezuela/Latam como ejemplo)
        bancos_conocidos = ["BANESCO", "MERCANTIL", "VENEZUELA", "PROVINCIAL", "BNC", "BOD"]
        for banco in bancos_conocidos:
            if banco in full_text_upper:
                data["banco"] = banco
                break
        
        
        # 2. Extract Monto (Mejorado V2)
        # Estrategia: Buscar candidatos numéricos y puntuarlos
        # Prioridad 1: Etiqueta explícita de moneda + numero
        monto_regex_explicit = r'(?:BS\.?|BSD|VES|BOLIVARES|USD|\$)\s*[:\.]?\s*(\d+(?:[.,]\d+)*)'
        monto_match = re.search(monto_regex_explicit, full_text_upper)
        
        if monto_match:
            data["monto"] = monto_match.group(1)
        else:
             # Prioridad 2: Buscar cualquier formato decimal "X,XX" o "X.XX" al final de linea o aislado
             # Captura: 123,45 | 1234.56 | 1.234,56
             # \b asegura limites de palabra.
             candidates = re.findall(r'\b\d+(?:[.,]\d+)*[.,]\d{2}\b', full_text_upper)
             if candidates:
                 # Heurística: El monto suelo ser el número con decimales más 'relevante'
                 # A veces aparecen otros montos menores. Tomamos el último que aparezca (comun en totales) 
                 # o el que esté cerca de palabras clave "Monto", "Valor", "Importe"
                 
                 # Por simplicidad, buscamos si alguna linea dice "MONTO"
                 monto_line_match = re.search(r'(?:MONTO|IMPORTE|TOTAL|CANTIDAD)\s*[:\.]?\s*(\d+(?:[.,]\d+)*[.,]\d{2})', full_text_upper)
                 if monto_line_match:
                     data["monto"] = monto_line_match.group(1)
                 else:
                     # Si no hay etiqueta, tomamos el candidato más probable (el último suele ser el total, o el mayor)
                     # Filtrar candidatos que parecen fechas (ej 29.12)
                     valid_candidates = [c for c in candidates if len(re.sub(r'[^\d]', '', c)) > 3] # Al menos 4 digitos
                     if valid_candidates:
                        data["monto"] = valid_candidates[-1]
                     elif candidates:
                        data["monto"] = candidates[0]

        # Limpieza final del monto
        if data["monto"]:
            # Normalizar: quitar letras si se colaron, dejar solo digitos y separadores
            data["monto"] = re.sub(r'[^\d.,]', '', data["monto"])

        # 3. Extract Referencia (Mejorado V2)
        # Patrones comunes: REF: 123456, REF. 123456, REFERENCIA 123456
        ref_keywords = r'(?:REF|REFERENCIA|RECIBO|NRO|NUMERO|OP|OPERACION|TRANSACCION|DOCUMENTO|SECUENCIA)'
        
        # Regex 1: Etiqueta + Digitos (Permite espacios, puntos, dos puntos)
        ref_match = re.search(rf'{ref_keywords}[:\.\s]*(\d{{4,}})', full_text_upper)
        
        if ref_match:
            data["referencia"] = ref_match.group(1)
        else:
            # Fallback: Buscar "sufijos" comunes de banco
            # A veces aparece solo el numero largo.
            # Buscar secuencias de 6 a 12 digitos aislados
            digits_candidates = re.findall(r'\b\d{6,12}\b', full_text_upper)
            # Filtrar candidatos que sean montos (con decimales cerca no capturados) o fechas
            # Nos quedamos con el que parezca más una referencia (mayor longitud suele ser mejor, pero ref de banco suelen ser 6-8)
            for cand in digits_candidates:
                # Evitar cedulas (si coinciden con la cedula ingresada? no tenemos la cedula aqui)
                # Simplemente tomamos el primero que encontremos de longitud razonable (6-10)
                 if 5 <= len(cand) <= 20: 
                     data["referencia"] = cand
                     break

        # 4. Extract Fecha (DD/MM/AAAA o similar)

        # 4. Extract Fecha (DD/MM/AAAA o similar)
        fecha_match = re.search(r'(\d{2}[-/]\d{2}[-/]\d{4})', full_text_upper)
        if fecha_match:
            data["fecha"] = fecha_match.group(1)

        return data
