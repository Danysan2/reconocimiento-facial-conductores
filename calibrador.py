# ============================================================
# calibrador.py - Calibración personal del EAR por conductor
# Sistema de Alerta para Conductores
# Institución Educativa Cristo Rey - Arauca, Colombia
# ============================================================

import time
import numpy as np
import cv2
import config


class Calibrador:
    """
    Mide el EAR natural del conductor durante unos segundos con los ojos abiertos,
    y calcula un umbral personalizado. Esto evita falsas alarmas en personas
    con ojos pequeños o grandes, y hace el sistema funcionar para cualquiera.
    """

    def __init__(self):
        self.umbral_ear      = config.UMBRAL_EAR_DEFECTO  # Valor inicial de respaldo
        self.ear_base        = None                        # EAR promedio con ojos abiertos
        self.calibrado       = False
        self._muestras_ear   = []

    @property
    def listo(self):
        return self.calibrado

    def agregar_muestra(self, ear):
        """
        Recibe una lectura de EAR durante la fase de calibración.
        Solo acepta muestras donde los ojos claramente están abiertos
        (filtra parpadeos que podrían sesgar el promedio).
        """
        if ear > 0.20:  # Ignorar frames donde el conductor parpadeó
            self._muestras_ear.append(ear)

    def finalizar(self):
        """
        Calcula el umbral personalizado a partir de las muestras recopiladas.
        Si no hay suficientes muestras, usa el umbral por defecto.
        """
        if len(self._muestras_ear) < 10:
            print("[CALIBRACIÓN] Pocas muestras — usando umbral por defecto.")
            self.calibrado = True
            return

        self.ear_base    = float(np.mean(self._muestras_ear))
        self.umbral_ear  = round(self.ear_base * config.FACTOR_UMBRAL_EAR, 3)
        self.calibrado   = True

        print(f"[CALIBRACIÓN] EAR base: {self.ear_base:.3f}")
        print(f"[CALIBRACIÓN] Umbral personalizado: {self.umbral_ear:.3f}  "
              f"(= {self.ear_base:.3f} × {config.FACTOR_UMBRAL_EAR})")

    # ----------------------------------------------------------
    # Pantalla de calibración — dibuja el proceso en el frame
    # ----------------------------------------------------------

    def dibujar_pantalla_calibracion(self, frame, tiempo_restante, total_segundos):
        """
        Superpone la interfaz de calibración sobre el frame de la cámara.

        Parámetros:
            frame: imagen BGR de OpenCV (se modifica en sitio)
            tiempo_restante: segundos que quedan de calibración
            total_segundos: duración total de la calibración
        """
        alto, ancho, _ = frame.shape
        progreso = 1.0 - (tiempo_restante / total_segundos)

        # Oscurecer el frame para que el texto sea legible
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (ancho, alto), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.45, frame, 0.55, 0, frame)

        # --- Título ---
        cv2.putText(frame, "CALIBRACION PERSONAL",
                    (ancho // 2 - 230, 80),
                    cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 220, 255), 2)

        # --- Instrucciones ---
        cv2.putText(frame, "Mire directo a la camara con los ojos bien abiertos",
                    (ancho // 2 - 300, 130),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (220, 220, 220), 1)

        cv2.putText(frame, "No parpadee mientras pueda",
                    (ancho // 2 - 170, 160),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (180, 180, 180), 1)

        # --- Barra de progreso ---
        margen   = 80
        barra_y  = alto // 2 + 20
        alto_barra = 28
        ancho_barra = ancho - margen * 2

        # Fondo de la barra
        cv2.rectangle(frame,
                      (margen, barra_y),
                      (margen + ancho_barra, barra_y + alto_barra),
                      (60, 60, 60), -1)

        # Relleno proporcional al progreso
        relleno = int(ancho_barra * progreso)
        if relleno > 0:
            cv2.rectangle(frame,
                          (margen, barra_y),
                          (margen + relleno, barra_y + alto_barra),
                          (0, 200, 100), -1)

        # Borde de la barra
        cv2.rectangle(frame,
                      (margen, barra_y),
                      (margen + ancho_barra, barra_y + alto_barra),
                      (200, 200, 200), 2)

        # Porcentaje dentro de la barra
        pct_texto = f"{int(progreso * 100)}%"
        cv2.putText(frame, pct_texto,
                    (ancho // 2 - 20, barra_y + 21),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # --- Contador de tiempo ---
        cv2.putText(frame, f"{tiempo_restante:.1f} segundos restantes",
                    (ancho // 2 - 130, barra_y + 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 220, 255), 2)

        # --- Muestras recopiladas ---
        cv2.putText(frame, f"Muestras: {len(self._muestras_ear)}",
                    (ancho // 2 - 60, barra_y + 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (150, 255, 150), 1)

        return frame

    def dibujar_resultado(self, frame):
        """
        Muestra brevemente el resultado de la calibración antes de iniciar el monitoreo.
        """
        alto, ancho, _ = frame.shape

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (ancho, alto), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

        cv2.putText(frame, "Calibracion completada!",
                    (ancho // 2 - 210, alto // 2 - 60),
                    cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 255, 100), 2)

        if self.ear_base is not None:
            cv2.putText(frame, f"EAR base: {self.ear_base:.3f}",
                        (ancho // 2 - 120, alto // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (220, 220, 220), 2)
            cv2.putText(frame, f"Umbral personalizado: {self.umbral_ear:.3f}",
                        (ancho // 2 - 180, alto // 2 + 45),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 220, 255), 2)
        else:
            cv2.putText(frame, f"Umbral por defecto: {self.umbral_ear:.3f}",
                        (ancho // 2 - 175, alto // 2 + 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 200, 255), 2)

        cv2.putText(frame, "Iniciando monitoreo...",
                    (ancho // 2 - 155, alto // 2 + 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (150, 255, 150), 2)

        return frame
