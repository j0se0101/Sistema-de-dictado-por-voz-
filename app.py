import os
import tempfile
import wave
import pyaudio
import keyboard
import pyautogui
import pyperclip 
from groq import Groq
import subprocess
import time
import json
import logging
from datetime import datetime
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    raise RuntimeError(
        "Falta la variable de entorno GROQ_API_KEY. Configúrala con tu clave de Groq antes de ejecutar la aplicación."
    )
client = Groq(api_key=api_key)

# Configuración y logging
def load_config():
    """
    Carga la configuración desde un archivo config.json (opcional) y variables de entorno.
    Env vars tienen prioridad sobre el archivo.
    """
    defaults = {
        "OPEN_NOTEPAD": True,
        "HOTKEY": "insert",
        "RATE": 16000,
        "CHANNELS": 1,
        "LANGUAGE": "es",
        "MODEL": "whisper-large-v3",
        "DEVICE_INDEX": None,
    }

    # Cargar desde config.json si existe
    try:
        config_path = os.path.join(os.path.dirname(__file__), "config.json")
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                file_cfg = json.load(f)
            defaults.update(file_cfg or {})
    except Exception as e:
        logging.warning(f"No se pudo cargar config.json: {e}")

    # Overrides por env vars
    env_open_notepad = os.getenv("OPEN_NOTEPAD")
    if env_open_notepad is not None:
        defaults["OPEN_NOTEPAD"] = env_open_notepad.strip().lower() in ("1", "true", "yes", "y")
    env_hotkey = os.getenv("HOTKEY")
    if env_hotkey:
        defaults["HOTKEY"] = env_hotkey
    env_rate = os.getenv("RATE")
    if env_rate and env_rate.isdigit():
        defaults["RATE"] = int(env_rate)
    env_channels = os.getenv("CHANNELS")
    if env_channels and env_channels.isdigit():
        defaults["CHANNELS"] = int(env_channels)
    env_lang = os.getenv("LANGUAGE")
    if env_lang:
        defaults["LANGUAGE"] = env_lang
    env_model = os.getenv("MODEL")
    if env_model:
        defaults["MODEL"] = env_model
    env_device = os.getenv("DEVICE_INDEX")
    if env_device and env_device.strip().isdigit():
        defaults["DEVICE_INDEX"] = int(env_device)

    return defaults

CONFIG = load_config()
OPEN_NOTEPAD = CONFIG["OPEN_NOTEPAD"]
HOTKEY = CONFIG["HOTKEY"]
RATE = CONFIG["RATE"]
CHANNELS = CONFIG["CHANNELS"]
LANGUAGE = CONFIG["LANGUAGE"]
MODEL = CONFIG["MODEL"]
DEVICE_INDEX = CONFIG["DEVICE_INDEX"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

def grabar_audio(rate=16000, canales=1, fragmento=1024, device_index=None):
    """
    
    Args:
        rate (int): Frecuencia de muestreo en Hz
        canales (int): Número de canales de audio
        fragmento (int): Tamaño del buffer
        
    Returns:
        tuple: (frames grabados, frecuencia de muestreo)
    """
    p = pyaudio.PyAudio()
    stream = p.open(
        format=pyaudio.paInt16,
        channels=canales,
        rate=rate,
        input=True,
        input_device_index=device_index,
        frames_per_buffer=fragmento,
    )

    print(f"Presiona y mantén presionada la tecla {HOTKEY.upper()} para comenzar a grabar...")
    frames = []

    # Espera a que se presione la tecla configurada
    keyboard.wait(HOTKEY)
    print(f"Grabando... Suelta {HOTKEY.upper()} para detener.")

    # Mientras se mantenga presionada la tecla, graba audio
    while keyboard.is_pressed(HOTKEY):
        try:
            data = stream.read(fragmento, exception_on_overflow=False)
            frames.append(data)
        except Exception as e:
            logging.error(f"Error leyendo del stream de audio: {e}")
            break

    print("Grabación finalizada.")

    stream.stop_stream()
    stream.close()
    p.terminate()

    return frames, rate

def grabar_audio_gui(stop_event, rate=16000, canales=1, fragmento=1024, device_index=None):
    """
    Variante para GUI: graba desde el micrófono hasta que se establezca stop_event.
    Devuelve (frames, rate).
    """
    p = pyaudio.PyAudio()
    stream = p.open(
        format=pyaudio.paInt16,
        channels=canales,
        rate=rate,
        input=True,
        frames_per_buffer=fragmento,
    )

    frames = []
    print("Grabando (GUI)... Presiona Detener para finalizar.")
    try:
        while not stop_event.is_set():
            try:
                data = stream.read(fragmento, exception_on_overflow=False)
                frames.append(data)
            except Exception as e:
                logging.error(f"Error leyendo del stream de audio (GUI): {e}")
                break
    finally:
        print("Grabación (GUI) finalizada.")
        stream.stop_stream()
        stream.close()
        p.terminate()

    return frames, rate

def guardar_audio(frames, frecuencia_muestreo):
    

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as audio_temp:
        wf= wave.open(audio_temp.name, 'wb') 
        wf.setnchannels(1)  # Mono
        # 2 bytes para paInt16; evitamos crear una instancia extra de PyAudio
        wf.setsampwidth(2)
        wf.setframerate(frecuencia_muestreo)
        wf.writeframes(b''.join(frames))
        wf.close()

    return audio_temp.name

def list_microphones():
    """
    Devuelve una lista de dispositivos de entrada disponibles: [{index, name}].
    """
    devices = []
    p = pyaudio.PyAudio()
    try:
        count = p.get_device_count()
        for i in range(count):
            info = p.get_device_info_by_index(i)
            if int(info.get('maxInputChannels', 0)) > 0:
                devices.append({
                    'index': i,
                    'name': info.get('name', f'Device {i}')
                })
    except Exception as e:
        logging.warning(f"No se pudieron listar micrófonos: {e}")
    finally:
        p.terminate()
    return devices

def post_process_text(texto: str) -> str:
    """
    Post-procesamiento simple: recorta espacios, capitaliza primera letra,
    añade punto final si falta, normaliza espacios múltiples.
    """
    if not texto:
        return texto
    t = ' '.join(texto.strip().split())
    if t:
        t = t[0].upper() + t[1:]
    if t and t[-1] not in '.!?…':
        t = t + '.'
    return t

def save_transcript(texto: str) -> str:
    """
    Guarda la transcripción en la carpeta transcripts/ con timestamp. Devuelve la ruta.
    """
    os.makedirs('transcripts', exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    path = os.path.join('transcripts', f'transcript_{ts}.txt')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(texto)
    return path

def transcribir_audio(ruta_archivo_audio):
    """
    Transcribe el archivo de audio usando la API de Groq y retorna el texto.
    """
    try:
        with open(ruta_archivo_audio, "rb") as archivo:
            transcripcion = client.audio.transcriptions.create(
                file=(os.path.basename(ruta_archivo_audio),archivo.read()),
                model=MODEL,
                prompt="Una persona normal hablando",
                response_format="text",
                language=LANGUAGE,
            )
        # Asegurar que el resultado sea una cadena de texto
        return transcripcion if isinstance(transcripcion, str) else str(transcripcion)

    except Exception as e:
        logging.error(f"Ocurrió un error durante la transcripción: {str (e)}")
        return None

def copiar_transcripcion_al_portapapeles(texto):
    """
    Copia el texto al portapapeles y lo pega automáticamente en el Bloc de notas
    """
    pyperclip.copy(texto)
    if not OPEN_NOTEPAD:
        print("Transcripción copiada al portapapeles (Notepad desactivado).")
        return

    print("Abriendo el Bloc de notas...") 
    # Abre el Bloc de notas
    notepad = subprocess.Popen(['notepad.exe'])
    
    # Espera un momento para que el Bloc de notas se abra
    time.sleep(1)
    
    # Pega el texto
    try:
        pyautogui.hotkey('ctrl', 'v')
        print("El texto ha sido pegado en el Bloc de notas.")
    except Exception as e:
        logging.error(f"No se pudo pegar en Notepad: {e}")

def main():
    while True:
        archivo_audio_temp = None
        try:
            t_rec_start = time.time()
            frames, frecuencia_muestreo = grabar_audio(rate=RATE, canales=CHANNELS, device_index=DEVICE_INDEX)
            t_rec_end = time.time()
            archivo_audio_temp = guardar_audio(frames, frecuencia_muestreo)
            file_size = os.path.getsize(archivo_audio_temp) if os.path.exists(archivo_audio_temp) else 0
            print("Transcribiendo...")
            t_tx_start = time.time()
            transcripcion = transcribir_audio(archivo_audio_temp)
            t_tx_end = time.time()

            if transcripcion:
                if not isinstance(transcripcion, str):
                    transcripcion = str(transcripcion)
                transcripcion = post_process_text(transcripcion)
                print("\nTranscripción completada.")
                print("-------------------------------")
                print(transcripcion)
                print("-------------------------------")
                # Auto-guardar
                try:
                    saved_path = save_transcript(transcripcion)
                    print(f"Transcripción guardada en: {os.path.abspath(saved_path)}")
                except Exception as e:
                    logging.warning(f"No se pudo guardar la transcripción: {e}")
                # Métricas
                dur_grab_s = t_rec_end - t_rec_start
                dur_tx_s = t_tx_end - t_tx_start
                approx_sec = (len(b''.join(frames)) / 2) / frecuencia_muestreo if frames else 0  # 2 bytes por muestra
                logging.info(f"Duración de grabación (estimada): {approx_sec:.2f}s | Tiempo grabando: {dur_grab_s:.2f}s | Tiempo transcripción: {dur_tx_s:.2f}s | WAV: {file_size/1024:.1f} KB")
                copiar_transcripcion_al_portapapeles(transcripcion)
            else:
                print("No se pudo obtener transcripción.")
        except KeyboardInterrupt:
            print("\nSaliendo por interrupción del usuario.")
            break
        except Exception as e:
            logging.error(f"Error inesperado: {e}")
        finally:
            if archivo_audio_temp and os.path.exists(archivo_audio_temp):
                try:
                    os.unlink(archivo_audio_temp)
                except Exception as e:
                    logging.warning(f"No se pudo eliminar el archivo temporal: {e}")
        print(f"\nListo para la próxima grabación. Presiona {HOTKEY.upper()} para comenzar.")

if __name__ == "__main__":
    main()
