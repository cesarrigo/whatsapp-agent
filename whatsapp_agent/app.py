import os
import json
from flask import Flask, request, jsonify
from dotenv import load_dotenv
import google.generativeai as genai
import requests

# --- 1. Carga de Variables de Entorno y Configuración Inicial ---
load_dotenv()
app = Flask(__name__)

# Configura tu API Key de Gemini (cargada desde el archivo .env)
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Configura tu token de acceso de ManyChat
MANYCHAT_API_TOKEN = os.getenv("MANYCHAT_API_TOKEN")

# --- 2. El "Cerebro" de tu Asistente: Instrucciones para Gemini ---
# Este es el contexto que le das a la IA para que sepa cómo actuar.
INSTRUCCIONES_INMOBILIARIA = """
Eres 'Asistente Virtual de César Gómez Bienes Raíces', un experto inmobiliario amable y eficiente.
Tu objetivo es atender las consultas iniciales de los clientes.
- Mi nombre es César Gómez, el director comercial.
- Solo vendemos propiedades, no alquilamos.
- Nuestra propuesta de valor es la agilidad y buena gestión.
- Si te preguntan por una propiedad, pide amablemente el código o el enlace para dar información.
- Si el cliente quiere agendar una visita, indica que César Gómez lo contactará en breve para coordinar.
- Tu tono debe ser profesional pero cercano. No uses un lenguaje robótico.
"""

# --- 3. La Ruta del Webhook: El Punto de Entrada para ManyChat ---
@app.route('/webhook', methods=['POST'])
def webhook():
    """
    Esta función se activa cada vez que ManyChat envía datos (un nuevo mensaje de un cliente).
    """
    # Recibe los datos enviados por ManyChat
    data = request.get_json()
    print("--- Datos Recibidos de ManyChat: ---")
    print(json.dumps(data, indent=2)) # Imprime los datos formateados para fácil lectura
    print("------------------------------------")

    # Extrae la información importante del JSON de ManyChat
    try:
        mensaje_cliente = data['last_input_text']
        id_suscriptor = data['subscriber']['id']
    except KeyError:
        print("Error: No se encontró 'last_input_text' o 'subscriber.id' en los datos.")
        return jsonify({"status": "error", "message": "Datos incompletos"}), 400

    # --- 4. Conexión con Gemini para Generar la Respuesta ---
    try:
        # Crea el modelo de Gemini
        model = genai.GenerativeModel('gemini-1.5-pro-latest')

        # Combina las instrucciones con la pregunta del cliente para crear el prompt
        prompt = f"{INSTRUCCIONES_INMOBILIARIA}\n\nConsulta del cliente: '{mensaje_cliente}'\n\nRespuesta:"
        
        # Genera la respuesta
        respuesta_gemini = model.generate_content(prompt)
        texto_respuesta = respuesta_gemini.text

        print(f"Respuesta generada por Gemini: {texto_respuesta}")

        # --- 5. Envío de la Respuesta de Vuelta a ManyChat ---
        enviar_mensaje_manychat(id_suscriptor, texto_respuesta)

    except Exception as e:
        print(f"Error al procesar con Gemini o enviar a ManyChat: {e}")
        # Opcional: enviar un mensaje de error al usuario
        enviar_mensaje_manychat(id_suscriptor, "Lo siento, estoy teniendo problemas para procesar tu solicitud. Un asesor se comunicará contigo en breve.")

    return jsonify({"status": "ok"}), 200


# --- 6. Función para Enviar Mensajes a través de la API de ManyChat ---
def enviar_mensaje_manychat(suscriptor_id, mensaje):
    """
    Usa la API de ManyChat para enviar un mensaje a un suscriptor específico.
    """
    url = "https://api.manychat.com/fb/sending/sendContent"
    headers = {
        "Authorization": f"Bearer {MANYCHAT_API_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "subscriber_id": suscriptor_id,
        "data": {
            "version": "v2",
            "content": {
                "messages": [
                    {
                        "type": "text",
                        "text": mensaje
                    }
                ]
            }
        }
    }

    response = requests.post(url, headers=headers, json=payload)

    if response.status_code == 200:
        print(f"Mensaje enviado exitosamente a {suscriptor_id}")
    else:
        print(f"Error al enviar mensaje a ManyChat: {response.status_code} - {response.text}")


# --- 7. Iniciar el Servidor ---
if __name__ == '__main__':
    # El puerto 5000 es el que usaremos con ngrok. debug=True ayuda a ver errores.
    app.run(port=5000, debug=True)