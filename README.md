# Dictado a Texto (Windows)

Aplicación sencilla para grabar audio mientras mantienes presionada la tecla Insert, transcribir con Groq Whisper y copiar/pegar el resultado.

## Requisitos
- Windows 10/11
- Python 3.9+
- Micrófono funcional
- Clave de API de Groq

## Instalación
1. Clona o descarga este proyecto.
2. Abre PowerShell en la carpeta del proyecto.
3. Crea un entorno virtual (opcional pero recomendado):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
4. Instala dependencias:
   ```powershell
   pip install -r requirements.txt
   ```
   Nota: En Windows, `pyaudio` puede requerir una rueda precompilada. Si falla, prueba:
   - Descarga la rueda adecuada desde https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio
   - Instala con: `pip install .\ruta\a\PyAudio‑<version>.whl`

## Configuración
Establece tu clave de Groq en la variable de entorno `GROQ_API_KEY`.

- PowerShell (sesión actual):
  ```powershell
  $env:GROQ_API_KEY = "tu_clave_de_groq"
  ```
- Permanentes (opcional): Panel de Control → Sistema → Configuración avanzada del sistema → Variables de entorno.

### Opciones de configuración (Prioridad 2)
Puedes personalizar el comportamiento con variables de entorno o un archivo `config.json` en la raíz del proyecto. Las variables de entorno tienen prioridad sobre el archivo.

- `OPEN_NOTEPAD` (bool): Si `true`, abre Notepad y pega automáticamente. Si `false`, solo copia al portapapeles. Por defecto `true`.
- `HOTKEY` (str): Tecla para grabar mientras se mantenga presionada. Por defecto `insert`.
- `LANGUAGE` (str): Idioma para la transcripción (ej. `es`, `en`, `auto` si el servicio lo soporta). Por defecto `es`.
- `MODEL` (str): Modelo de Groq para transcripción. Por defecto `whisper-large-v3`.
- `RATE` (int): Frecuencia de muestreo en Hz. Por defecto `16000`.
- `CHANNELS` (int): Canales de audio. Por defecto `1` (mono).

Ejemplos en PowerShell:
```powershell
$env:OPEN_NOTEPAD = "false"
$env:HOTKEY = "insert"
$env:LANGUAGE = "es"
$env:MODEL = "whisper-large-v3"
$env:RATE = "16000"
$env:CHANNELS = "1"
```

Ejemplo de `config.json` (opcional):
```json
{
  "OPEN_NOTEPAD": true,
  "HOTKEY": "insert",
  "RATE": 16000,
  "CHANNELS": 1,
  "LANGUAGE": "es",
  "MODEL": "whisper-large-v3"
}
```

## Uso
Ejecuta la app:
```powershell
python app.py
```

### Modo GUI (Prioridad 3)
También puedes usar una interfaz gráfica básica:
```powershell
python gui.py
```
Funciones: Grabar, Detener, Copiar, Guardar .txt, Abrir Notas (si `OPEN_NOTEPAD=true`). La grabación se realiza en segundo plano y la ventana muestra la transcripción y la latencia aproximada de la API.

### Mejoras avanzadas (Prioridad 4)
- **Selección de micrófono**: En la GUI, elige el dispositivo de entrada. Por consola, puedes fijar `DEVICE_INDEX` para seleccionar uno específico.
  - Variable de entorno:
    ```powershell
    $env:DEVICE_INDEX = "3"  # ejemplo
    ```
  - `config.json`:
    ```json
    {
      "DEVICE_INDEX": 3
    }
    ```
- **Post-procesamiento**: Limpieza básica del texto (espacios), capitalización y punto final automático.
- **Auto-guardado**: Cada transcripción se guarda en `transcripts/` con timestamp.
- **Métricas**: Se registran tiempos de grabación y transcripción y tamaño de archivo en el log (nivel INFO).

Flujo:
- Mantén presionada la tecla configurada en `HOTKEY` (por defecto `Insert`) para grabar.
- Suelta `HOTKEY` para detener y transcribir.
- El texto se copia al portapapeles y se pega en Bloc de notas automáticamente.
  - Si `OPEN_NOTEPAD=false`, solo se copia al portapapeles (no se abrirá Notepad).

## Notas
- La app ahora lee la clave desde `GROQ_API_KEY` (no está en el código).
- Los archivos `.wav` temporales se eliminan aunque ocurra un error.
- Si `keyboard` requiere permisos, ejecuta PowerShell como Administrador.
- Lectura de audio más robusta: se evita error por overflow del buffer.
- Logging básico activado (nivel INFO) para ayudar al diagnóstico en consola.
- Auto-guardado: revisa la carpeta `transcripts/`.
- Para crear un ejecutable (opcional):
  - Instala PyInstaller: `pip install pyinstaller`
  - Empaqueta CLI: `pyinstaller --onefile app.py`
  - Empaqueta GUI: `pyinstaller --onefile --noconsole gui.py`
  - Los binarios quedarán en `dist/`.

## Problemas comunes
- Error con `pyaudio`: usa rueda precompilada.
- No se detecta la tecla Insert: ejecutar como Administrador o verificar teclado.
- No se pega en Notepad: Asegura que Notepad tiene foco o repite la acción.

## Próximos pasos sugeridos
- Añadir GUI con historial y hotkey configurable.
