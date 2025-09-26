import os
import requests
import speech_recognition as sr
from flask import Flask, request, jsonify, render_template, send_file
from gtts import gTTS
import logging
import time

app = Flask(__name__)
logging.basicConfig(level=logging.DEBUG)

# GROQ API configuration
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
os.environ["GROQ_API_KEY"] = "your_api_key"
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

AUDIO_DIR = "static/audio"
os.makedirs(AUDIO_DIR, exist_ok=True)

def speech_to_text():
    recognizer = sr.Recognizer()

    try:
        if sr.Microphone.list_microphone_names():
            with sr.Microphone() as source:
                logging.info("Listening...")
                try:
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=5)
                except sr.WaitTimeoutError:
                    logging.warning("Listening timed out - no speech detected")
                    return "No speech detected. Please try again."

            try:
                text = recognizer.recognize_google(audio)
                logging.info(f"Recognized text: {text}")
                return text
            except sr.UnknownValueError:
                logging.warning("Could not understand audio")
                return "Sorry, I could not understand the audio."
            except sr.RequestError as e:
                logging.error(f"Speech recognition error: {str(e)}")
                return "Sorry, there was an error with the speech recognition service."
        else:
            logging.error("No default input device available")
            return "Error: No default input device available. Please connect a microphone."
    except Exception as e:
        logging.error(f"Microphone error: {str(e)}")
        return "Error accessing the microphone."

def get_groq_response(text):
    if not GROQ_API_KEY:
        logging.error("GROQ API key is not set")
        return "Error: GROQ API key is not set. Please check the API key in the code."

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [
            {"role": "system", "content": "You are a helpful AI assistant. Respond to the user's input in a friendly and informative manner."},
            {"role": "user", "content": text}
        ]
    }
    
    try:
        response = requests.post(GROQ_API_URL, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        groq_response = response.json()["choices"][0]["message"]["content"]
        logging.info(f"GROQ API response: {groq_response}")
        return groq_response
    except requests.RequestException as e:
        logging.error(f"API error: {str(e)}")
        return "I'm sorry, I'm having trouble connecting to my knowledge base right now. Can you try again later."

def text_to_speech(text):
    try:
        tts = gTTS(text=text, lang='en')
        timestamp = int(time.time())
        output_file = os.path.join(AUDIO_DIR, f'response_{timestamp}.mp3')
        tts.save(output_file)
        logging.info(f"Audio saved to {output_file}")
        return output_file
    except Exception as e:
        logging.error(f"Text-to-speech error: {str(e)}")
        return None

@app.route('/')
def index():
    return render_template('voice.html')

@app.route('/voice', methods=['POST'])
def voice():
    user_input = speech_to_text()
    logging.info(f"User said: {user_input}")

    if user_input.lower() in [
        "sorry, i could not understand the audio.",
        "sorry, there was an error with the speech recognition service.",
        "error: no default input device available. please connect a microphone.",
        "no speech detected. please try again.",
        "error accessing the microphone."
    ]:
        response_text = "I'm having trouble understanding you. Could you please try speaking again?"
    else:
        response_text = get_groq_response(user_input)
    
    logging.info(f"Bot response: {response_text}")

    audio_file = text_to_speech(response_text)
    
    if audio_file:
        audio_url = f'/audio/{os.path.basename(audio_file)}'
    else:
        audio_url = None
        logging.error("Failed to generate audio file")

    response = jsonify({
        'text': response_text,
        'audio_url': audio_url
    })
    logging.info(f"Sending response: {response.get_data(as_text=True)}")
    return response

@app.route('/audio/<filename>')
def serve_audio(filename):
    logging.info(f"Serving audio file: {filename}")
    return send_file(os.path.join(AUDIO_DIR, filename), mimetype='audio/mpeg')

if __name__ == '__main__':
    app.run(debug=True)
