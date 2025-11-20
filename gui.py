import os
import threading
import queue
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime

# Importar funciones del núcleo
from app import (
    grabar_audio_gui,
    guardar_audio,
    transcribir_audio,
    copiar_transcripcion_al_portapapeles,
    list_microphones,
    post_process_text,
    save_transcript,
    RATE,
    CHANNELS,
    HOTKEY,
    OPEN_NOTEPAD,
)

EVENT_TRANSCRIPTION_READY = "TRANSCRIPTION_READY"
EVENT_STATUS = "STATUS"
EVENT_ERROR = "ERROR"

class DictadoGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Dictado a Texto")
        self.root.geometry("720x520")

        self.event_q = queue.Queue()
        self.record_thread = None
        self.stop_event = None
        self.current_audio_path = None
        self.current_transcript = ""

        self._build_ui()
        self._poll_events()

    def _build_ui(self):
        # Estado
        top = ttk.Frame(self.root)
        top.pack(fill=tk.X, padx=10, pady=8)

        self.status_var = tk.StringVar(value="Listo")
        ttk.Label(top, textvariable=self.status_var).pack(side=tk.LEFT)
        ttk.Label(top, text=f" | Hotkey: {HOTKEY.upper()}").pack(side=tk.LEFT)

        # Selector de micrófono
        mic_frame = ttk.Frame(self.root)
        mic_frame.pack(fill=tk.X, padx=10, pady=(0,6))
        ttk.Label(mic_frame, text="Micrófono:").pack(side=tk.LEFT)
        self.mics = list_microphones() or []
        mic_names = [f"[{m['index']}] {m['name']}" for m in self.mics]
        self.mic_var = tk.StringVar(value=mic_names[0] if mic_names else "(predeterminado)")
        self.mic_combo = ttk.Combobox(mic_frame, textvariable=self.mic_var, values=mic_names, state="readonly")
        self.mic_combo.pack(side=tk.LEFT, padx=(6,0), fill=tk.X, expand=True)

        # Botones principales
        controls = ttk.Frame(self.root)
        controls.pack(fill=tk.X, padx=10, pady=6)

        self.btn_record = ttk.Button(controls, text="Grabar", command=self.on_record)
        self.btn_record.pack(side=tk.LEFT)

        self.btn_stop = ttk.Button(controls, text="Detener", command=self.on_stop, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=(8, 0))

        self.btn_copy = ttk.Button(controls, text="Copiar", command=self.on_copy, state=tk.DISABLED)
        self.btn_copy.pack(side=tk.LEFT, padx=(20, 0))

        self.btn_save = ttk.Button(controls, text="Guardar .txt", command=self.on_save, state=tk.DISABLED)
        self.btn_save.pack(side=tk.LEFT, padx=(8, 0))

        self.btn_notes = ttk.Button(controls, text="Abrir Notas", command=self.on_notes, state=tk.NORMAL if OPEN_NOTEPAD else tk.DISABLED)
        self.btn_notes.pack(side=tk.LEFT, padx=(8, 0))

        # Área de texto
        text_frame = ttk.Frame(self.root)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        self.text = tk.Text(text_frame, wrap=tk.WORD, height=18)
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        yscroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.text.yview)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.configure(yscrollcommand=yscroll.set)

        # Pie
        bottom = ttk.Frame(self.root)
        bottom.pack(fill=tk.X, padx=10, pady=6)
        self.latency_var = tk.StringVar(value="")
        ttk.Label(bottom, textvariable=self.latency_var).pack(side=tk.LEFT)
        self.saved_var = tk.StringVar(value="")
        ttk.Label(bottom, textvariable=self.saved_var).pack(side=tk.LEFT, padx=(10,0))

    def set_status(self, msg):
        self.status_var.set(msg)

    def _poll_events(self):
        try:
            while True:
                event, payload = self.event_q.get_nowait()
                if event == EVENT_STATUS:
                    self.set_status(payload)
                elif event == EVENT_TRANSCRIPTION_READY:
                    transcript, latency_ms = payload
                    self.current_transcript = transcript or ""
                    self.text.delete("1.0", tk.END)
                    self.text.insert(tk.END, self.current_transcript)
                    self.btn_copy.config(state=tk.NORMAL if self.current_transcript else tk.DISABLED)
                    self.btn_save.config(state=tk.NORMAL if self.current_transcript else tk.DISABLED)
                    self.latency_var.set(f"Latencia transcripción: {latency_ms:.0f} ms")
                    self.set_status("Listo")
                    # Reset audio path
                    self.current_audio_path = None
                elif event == EVENT_ERROR:
                    messagebox.showerror("Error", payload)
                    self.set_status("Error")
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._poll_events)

    def on_record(self):
        if self.record_thread and self.record_thread.is_alive():
            return
        self.stop_event = threading.Event()
        self.record_thread = threading.Thread(target=self._record_and_transcribe, daemon=True)
        self.record_thread.start()
        self.btn_record.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.set_status("Grabando…")
        self.latency_var.set("")

    def on_stop(self):
        if self.stop_event:
            self.stop_event.set()
        self.btn_stop.config(state=tk.DISABLED)
        self.set_status("Deteniendo…")

    def on_copy(self):
        text = self.text.get("1.0", tk.END).strip()
        if not text:
            return
        try:
            copiar_transcripcion_al_portapapeles(text)
        except Exception as e:
            messagebox.showwarning("Copiar", f"Copiado al portapapeles, pero no se pudo abrir/pegar en Notepad: {e}")

    def on_notes(self):
        # Reutiliza on_copy que ya abre Notepad si está habilitado
        self.on_copy()

    def on_save(self):
        text = self.text.get("1.0", tk.END).strip()
        if not text:
            return
        os.makedirs("transcripts", exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_path = os.path.join("transcripts", f"transcript_{ts}.txt")
        path = filedialog.asksaveasfilename(
            title="Guardar transcripción",
            defaultextension=".txt",
            filetypes=[("Texto", "*.txt")],
            initialfile=os.path.basename(default_path),
            initialdir=os.path.abspath("transcripts"),
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                messagebox.showinfo("Guardar", f"Guardado en:\n{path}")
            except Exception as e:
                messagebox.showerror("Guardar", f"No se pudo guardar el archivo: {e}")

    def _record_and_transcribe(self):
        try:
            t0 = time.time()
            # Grabar hasta que el usuario presione Detener
            # Obtener índice de micrófono seleccionado (si alguno)
            device_index = None
            try:
                sel = self.mic_var.get()
                if sel and sel.startswith("["):
                    device_index = int(sel.split("]")[0][1:])
            except Exception:
                device_index = None

            frames, rate = grabar_audio_gui(self.stop_event, rate=RATE, canales=CHANNELS, device_index=device_index)

            # Guardar a WAV temporal
            audio_path = guardar_audio(frames, rate)
            self.current_audio_path = audio_path

            # Cambiar estado y transcribir
            self.event_q.put((EVENT_STATUS, "Transcribiendo…"))
            t1 = time.time()
            transcript = transcribir_audio(audio_path)
            t2 = time.time()

            # Calcular latencia (desde fin de grabación hasta obtención de texto)
            latency_ms = (t2 - t1) * 1000.0

            # Post-procesamiento
            if transcript:
                transcript = post_process_text(transcript)

            # Auto-guardar
            saved_path = None
            if transcript:
                try:
                    saved_path = save_transcript(transcript)
                except Exception:
                    saved_path = None

            # Encolar resultado
            self.event_q.put((EVENT_TRANSCRIPTION_READY, (transcript, latency_ms)))
            if saved_path:
                self.saved_var.set(f"Guardado: {os.path.abspath(saved_path)}")
            else:
                self.saved_var.set("")
        except Exception as e:
            self.event_q.put((EVENT_ERROR, str(e)))
        finally:
            # Limpiar archivo temporal si existe
            try:
                if self.current_audio_path and os.path.exists(self.current_audio_path):
                    os.unlink(self.current_audio_path)
            except Exception:
                pass
            # Restaurar botones
            self.root.after(0, lambda: self.btn_record.config(state=tk.NORMAL))
            self.root.after(0, lambda: self.btn_stop.config(state=tk.DISABLED))
            # Asegurar estado listo si no se estableció otro
            self.event_q.put((EVENT_STATUS, "Listo"))


def main():
    root = tk.Tk()
    # Estilo nativo
    try:
        style = ttk.Style()
        style.theme_use(style.theme_use())
    except Exception:
        pass
    app = DictadoGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
