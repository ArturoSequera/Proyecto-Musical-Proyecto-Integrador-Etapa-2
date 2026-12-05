import math
import sys
import wave
from array import array
from pathlib import Path


carpeta = Path(__file__).resolve().parent / "audios_prueba"
carpeta.mkdir(exist_ok=True)

frecuencia_muestreo = 22050

configuraciones = [
    ("01_prueba_A.wav", 12, 261.63),
    ("02_prueba_B.wav", 16, 329.63),
    ("03_prueba_C.wav", 20, 392.00)
]

for nombre, duracion, tono in configuraciones:
    muestras = array("h")
    cantidad = duracion * frecuencia_muestreo

    for indice in range(cantidad):
        tiempo = indice / frecuencia_muestreo

        envolvente = min(
            1.0,
            tiempo / 0.03,
            (duracion - tiempo) / 0.05
        )

        valor = (
            0.12
            * envolvente
            * math.sin(2 * math.pi * tono * tiempo)
        )

        muestras.append(round(valor * 32767))

    if sys.byteorder == "big":
        muestras.byteswap()

    ruta = carpeta / nombre

    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(frecuencia_muestreo)
        archivo.writeframes(muestras.tobytes())

    print(f"Creado: {nombre} — {duracion} segundos")

print(f"\nCarpeta de audios: {carpeta}")