import os
import math
import time
import wave
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pygame
from mutagen import File as leer_metadatos, MutagenError


EXTENSIONES_AUDIO = {".wav", ".mp3", ".ogg", ".flac"}


def formato_tiempo(segundos):
    total = max(0, int(segundos))
    return f"{total // 60:02d}:{total % 60:02d}"


def obtener_duracion(ruta):
    if os.path.splitext(ruta)[1].lower() == ".wav":
        with wave.open(ruta, "rb") as archivo:
            duracion = archivo.getnframes() / archivo.getframerate()
    else:
        datos = leer_metadatos(ruta)
        if datos is None or not hasattr(datos.info, "length"):
            raise ValueError("No se pudo obtener la duración del audio.")
        duracion = float(datos.info.length)

    if not math.isfinite(duracion) or duracion <= 0:
        raise ValueError("El archivo no tiene una duración válida.")
    return duracion


class Reproductor:
    def __init__(self, ventana):
        self.ventana = ventana
        self.rutas_audio = []
        self.ruta_actual = None
        self.estado = "detenido"
        self.duracion_total = 0.0
        self.transcurrido = 0.0
        self.inicio = None

        self.carpeta_visible = tk.StringVar(value="Carpeta: sin seleccionar")
        self.contador = tk.StringVar(value="Archivos disponibles: 0")
        self.seleccion_visible = tk.StringVar(
            value="Selecciona un archivo de la lista."
        )
        self.pista_visible = tk.StringVar(value="Pista activa: ninguna")
        self.estado_visible = tk.StringVar(value="Estado: detenido")
        self.reloj_visible = tk.StringVar(value="00:00 / 00:00")
        self.volumen = tk.DoubleVar(value=50)
        self.volumen_visible = tk.StringVar(value="50 %")

        self.crear_interfaz()
        self.actualizar_botones()
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.tarea = self.ventana.after(100, self.revisar_finalizacion)

    def crear_interfaz(self):
        self.ventana.title("Reproductor musical — Etapa 2")
        self.ventana.geometry("1100x700")
        self.ventana.minsize(900, 620)

        contenedor = ttk.Frame(self.ventana, padding=20)
        contenedor.pack(fill="both", expand=True)

        ttk.Label(
            contenedor,
            text="Nuestro reproductor musical",
            font=("Arial", 24, "bold")
        ).pack(anchor="w", pady=(0, 10))

        ttk.Label(
            contenedor,
            text="Proyecto integrador — Etapa 2",
            font=("Arial", 12)
        ).pack(anchor="w", pady=(0, 20))

        ttk.Button(
            contenedor,
            text="Cargar carpeta",
            command=self.cargar_carpeta
        ).pack(anchor="w")

        ttk.Label(
            contenedor,
            textvariable=self.carpeta_visible,
            wraplength=850
        ).pack(anchor="w", pady=(10, 5))

        ttk.Label(
            contenedor,
            textvariable=self.contador
        ).pack(anchor="w", pady=(0, 10))

        marco_lista = ttk.Frame(contenedor)
        marco_lista.pack(fill="both", expand=True)

        self.tabla = ttk.Treeview(
            marco_lista,
            columns=("titulo", "formato"),
            show="headings",
            selectmode="browse"
        )
        self.tabla.heading("titulo", text="Título / nombre del archivo")
        self.tabla.heading("formato", text="Formato")
        self.tabla.column("titulo", width=700, minwidth=250)
        self.tabla.column(
            "formato", width=100, minwidth=80,
            stretch=False, anchor="center"
        )

        barra = ttk.Scrollbar(
            marco_lista, orient="vertical", command=self.tabla.yview
        )
        self.tabla.configure(yscrollcommand=barra.set)
        self.tabla.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        self.tabla.bind("<<TreeviewSelect>>", self.mostrar_seleccion)

        ttk.Label(
            contenedor,
            textvariable=self.seleccion_visible,
            wraplength=850
        ).pack(anchor="w", pady=(15, 5))

        ttk.Label(
            contenedor,
            textvariable=self.pista_visible,
            wraplength=850
        ).pack(anchor="w", pady=(0, 10))

        self.progreso = ttk.Progressbar(
            contenedor, mode="determinate", maximum=1
        )
        self.progreso.pack(fill="x", pady=(0, 4))

        ttk.Label(
            contenedor,
            textvariable=self.reloj_visible,
            font=("Arial", 12)
        ).pack(anchor="e", pady=(0, 10))

        controles = ttk.Frame(contenedor)
        controles.pack(anchor="w")
        self.botones = {}

        acciones = [
            ("anterior", "Anterior / Retroceder", self.anterior),
            ("reproducir", "Reproducir / Reanudar", self.reproducir),
            ("pausar", "Pausar", self.pausar),
            ("detener", "Detener", self.detener),
            ("siguiente", "Siguiente / Adelantar", self.siguiente)
        ]

        for clave, texto, funcion in acciones:
            boton = ttk.Button(controles, text=texto, command=funcion)
            boton.pack(side="left", padx=(0, 10))
            self.botones[clave] = boton

        marco_volumen = ttk.Frame(contenedor)
        marco_volumen.pack(anchor="w", pady=(12, 0))
        ttk.Label(marco_volumen, text="Volumen:").pack(side="left")
        self.deslizador = ttk.Scale(
            marco_volumen,
            from_=0,
            to=100,
            variable=self.volumen,
            command=self.cambiar_volumen,
            length=240
        )
        self.deslizador.pack(side="left", padx=10)
        ttk.Label(
            marco_volumen, textvariable=self.volumen_visible
        ).pack(side="left")

        ttk.Label(
            contenedor,
            textvariable=self.estado_visible,
            font=("Arial", 12, "bold")
        ).pack(anchor="w", pady=(10, 0))

    def cargar_carpeta(self):
        carpeta = filedialog.askdirectory(
            parent=self.ventana,
            title="Selecciona una carpeta con archivos de audio"
        )
        if not carpeta:
            return

        try:
            with os.scandir(carpeta) as elementos:
                rutas = [
                    elemento.path
                    for elemento in elementos
                    if elemento.is_file()
                    and os.path.splitext(elemento.name)[1].lower()
                    in EXTENSIONES_AUDIO
                ]
            rutas.sort(key=lambda ruta: os.path.basename(ruta).casefold())

        except OSError as error:
            messagebox.showerror(
                "Error al cargar la carpeta",
                f"No se pudo leer la carpeta:\n{error}",
                parent=self.ventana
            )
            return

        self.detener()
        self.tabla.delete(*self.tabla.get_children())
        self.rutas_audio = rutas
        self.ruta_actual = None
        self.duracion_total = 0.0
        self.pista_visible.set("Pista activa: ninguna")
        self.actualizar_tiempo()

        for indice, ruta in enumerate(self.rutas_audio):
            titulo, extension = os.path.splitext(os.path.basename(ruta))
            self.tabla.insert(
                "", "end", iid=str(indice),
                values=(titulo, extension[1:].upper())
            )

        self.carpeta_visible.set(f"Carpeta: {carpeta}")
        self.contador.set(f"Archivos disponibles: {len(rutas)}")
        self.seleccion_visible.set(
            "Selecciona un archivo de la lista."
            if rutas else "La carpeta no contiene archivos de audio compatibles."
        )
        self.actualizar_botones()

    def mostrar_seleccion(self, evento=None):
        seleccion = self.tabla.selection()
        if seleccion:
            ruta = self.rutas_audio[int(seleccion[0])]
            self.seleccion_visible.set(
                f"Archivo seleccionado: {os.path.basename(ruta)}"
            )
        self.actualizar_botones()

    def reproducir(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            return

        ruta = self.rutas_audio[int(seleccion[0])]

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()

            if ruta == self.ruta_actual and self.estado == "pausado":
                pygame.mixer.music.unpause()
                self.inicio = time.monotonic() - self.transcurrido
            elif ruta == self.ruta_actual and self.estado == "reproduciendo":
                return
            else:
                duracion = obtener_duracion(ruta)
                pygame.mixer.music.load(ruta)
                pygame.mixer.music.set_volume(self.volumen.get() / 100)
                pygame.mixer.music.play()
                self.duracion_total = duracion
                self.transcurrido = 0.0
                self.inicio = time.monotonic()

            self.ruta_actual = ruta
            self.pista_visible.set(f"Pista activa: {os.path.basename(ruta)}")
            self.cambiar_estado("reproduciendo")
            self.actualizar_tiempo()

        except (pygame.error, OSError, ValueError, EOFError,
                wave.Error, MutagenError) as error:
            self.detener()
            self.ruta_actual = None
            self.duracion_total = 0.0
            self.pista_visible.set("Pista activa: ninguna")
            self.actualizar_tiempo()
            self.cambiar_estado("error")
            messagebox.showerror(
                "Error de reproducción",
                f"No se pudo reproducir el archivo:\n{error}",
                parent=self.ventana
            )

    def pausar(self):
        if self.estado == "reproduciendo":
            self.transcurrido = self.tiempo_actual()
            pygame.mixer.music.pause()
            self.inicio = None
            self.cambiar_estado("pausado")
            self.actualizar_tiempo()

    def detener(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        self.transcurrido = 0.0
        self.inicio = None
        self.cambiar_estado("detenido")
        self.actualizar_tiempo()

    def cambiar_volumen(self, valor):
        nivel = max(0.0, min(100.0, float(valor)))
        self.volumen_visible.set(f"{round(nivel)} %")
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(nivel / 100)

    def tiempo_actual(self):
        if self.estado == "reproduciendo" and self.inicio is not None:
            return min(
                self.duracion_total,
                max(0.0, time.monotonic() - self.inicio)
            )
        return self.transcurrido

    def actualizar_tiempo(self):
        self.reloj_visible.set(
            f"{formato_tiempo(self.transcurrido)} / "
            f"{formato_tiempo(self.duracion_total)}"
        )
        self.progreso.configure(
            maximum=max(1, self.duracion_total),
            value=self.transcurrido
        )

    def cambiar_estado(self, estado):
        self.estado = estado
        self.estado_visible.set(f"Estado: {estado}")
        self.actualizar_botones()

    def obtener_indice_actual(self):
        if self.ruta_actual in self.rutas_audio:
            return self.rutas_audio.index(self.ruta_actual)

        seleccion = self.tabla.selection()

        if seleccion:
            return int(seleccion[0])

        return None

    def anterior(self):
        self.mover_pista(-1)

    def siguiente(self):
        self.mover_pista(1)

    def mover_pista(self, desplazamiento):
        indice = self.obtener_indice_actual()

        if indice is None:
            return

        nuevo_indice = indice + desplazamiento

        if 0 <= nuevo_indice < len(self.rutas_audio):
            identificador = str(nuevo_indice)

            self.tabla.selection_set(identificador)
            self.tabla.focus(identificador)
            self.tabla.see(identificador)

            self.mostrar_seleccion()
            self.reproducir()

    def actualizar_botones(self):
        indice = self.obtener_indice_actual()

        estados = {
            "reproducir": bool(self.tabla.selection()),
            "pausar": self.estado == "reproduciendo",
            "detener": self.ruta_actual is not None,
            "anterior": indice is not None and indice > 0,
            "siguiente": (
                indice is not None
                and indice < len(self.rutas_audio) - 1
            )
        }

        for clave, habilitado in estados.items():
            self.botones[clave].configure(
                state="normal" if habilitado else "disabled"
            )

    def revisar_finalizacion(self):
        if self.estado == "reproduciendo":
            self.transcurrido = self.tiempo_actual()
            if not pygame.mixer.music.get_busy():
                self.transcurrido = self.duracion_total
                self.inicio = None
                self.cambiar_estado("finalizado")
            self.actualizar_tiempo()
        self.tarea = self.ventana.after(100, self.revisar_finalizacion)

    def cerrar(self):
        self.ventana.after_cancel(self.tarea)
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        self.ventana.destroy()


if __name__ == "__main__":
    ventana = tk.Tk()
    aplicacion = Reproductor(ventana)
    ventana.mainloop()
