# ============================================================
# alertas.py - Sistema de alertas sonoras y visuales escalonadas
# Sistema de Alerta para Conductores
# Institución Educativa Cristo Rey - Arauca, Colombia
# ============================================================

import time
import threading
import numpy as np
import cv2
import config

# Intentar inicializar pygame para el sonido
try:
    import pygame
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    PYGAME_DISPONIBLE = True
except Exception:
    PYGAME_DISPONIBLE = False

# Intentar usar winsound como respaldo en Windows
try:
    import winsound
    WINSOUND_DISPONIBLE = True
except ImportError:
    WINSOUND_DISPONIBLE = False


class GestorAlertas:
    """
    Maneja todas las alertas sonoras y visuales del sistema.

    Niveles de alerta escalonados:
      - "ok"          → sin alerta
      - "advertencia" → pitido suave cada 5s, barra amarilla
      - "alerta"      → pitido moderado cada 3s, barra naranja
      - "critico"     → pitido agudo cada 1.5s, pantalla roja parpadeante
    """

    def __init__(self):
        self._parpadeo_visible  = True
        self._contador_parpadeo = 0
        self._nivel_actual      = "ok"

        # Sonidos precargados para cada nivel
        self._sonidos = {}
        if PYGAME_DISPONIBLE:
            self._sonidos["advertencia"] = self._generar_beep(
                config.FRECUENCIA_BEEP_SUAVE, config.DURACION_BEEP_SUAVE)
            self._sonidos["alerta"] = self._generar_beep(
                config.FRECUENCIA_BEEP_ALERTA, config.DURACION_BEEP_ALERTA)
            self._sonidos["critico"] = self._generar_beep(
                config.FRECUENCIA_BEEP_CRITICO, config.DURACION_BEEP_CRITICO)

        # Control del hilo de sonido de fondo
        self._hilo_sonido   = None
        self._detener_sonido = threading.Event()

    # ----------------------------------------------------------
    # Alertas sonoras
    # ----------------------------------------------------------

    def actualizar_nivel(self, nivel: str):
        """
        Actualiza el nivel de alerta. Si el nivel cambia, reinicia el hilo de sonido
        para que empiece con la frecuencia/intervalo correcto del nuevo nivel.
        Parámetros:
            nivel: "ok" | "advertencia" | "alerta" | "critico"
        """
        if nivel == self._nivel_actual:
            return  # Sin cambio, no hacer nada

        self._nivel_actual = nivel
        self._detener_sonido.set()  # Detener hilo anterior

        if nivel == "ok":
            return  # Sin alerta, no arrancar nuevo hilo

        # Arrancar nuevo hilo con los parámetros del nivel actual
        self._detener_sonido.clear()
        self._hilo_sonido = threading.Thread(
            target=self._bucle_sonido, args=(nivel,), daemon=True
        )
        self._hilo_sonido.start()

    def detener_alerta_sonora(self):
        """Detiene el pitido inmediatamente (llaman cuando el conductor despierta)."""
        self._detener_sonido.set()
        self._nivel_actual = "ok"

    def _bucle_sonido(self, nivel: str):
        """
        Repite el pitido correspondiente al nivel de alerta con el intervalo
        configurado. Corre en hilo de fondo para no bloquear el video.
        """
        intervalos = {
            "advertencia": config.INTERVALO_BEEP_SUAVE,
            "alerta":      config.INTERVALO_BEEP_ALERTA,
            "critico":     config.INTERVALO_BEEP_CRITICO,
        }
        duraciones = {
            "advertencia": config.DURACION_BEEP_SUAVE,
            "alerta":      config.DURACION_BEEP_ALERTA,
            "critico":     config.DURACION_BEEP_CRITICO,
        }
        frecuencias = {
            "advertencia": config.FRECUENCIA_BEEP_SUAVE,
            "alerta":      config.FRECUENCIA_BEEP_ALERTA,
            "critico":     config.FRECUENCIA_BEEP_CRITICO,
        }

        intervalo = intervalos.get(nivel, config.INTERVALO_BEEP_ALERTA)
        duracion   = duraciones.get(nivel, config.DURACION_BEEP_ALERTA)
        frecuencia = frecuencias.get(nivel, config.FRECUENCIA_BEEP_ALERTA)

        while not self._detener_sonido.is_set():
            self._emitir_beep(nivel, frecuencia, duracion)
            self._detener_sonido.wait(timeout=intervalo)

    def _emitir_beep(self, nivel: str, frecuencia: int, duracion: float):
        """Emite un pitido del nivel indicado usando pygame o winsound."""
        if PYGAME_DISPONIBLE and nivel in self._sonidos and self._sonidos[nivel]:
            try:
                self._sonidos[nivel].play()
                time.sleep(duracion)
                return
            except Exception:
                pass

        if WINSOUND_DISPONIBLE:
            try:
                winsound.Beep(frecuencia, int(duracion * 1000))
            except Exception:
                pass

    @staticmethod
    def _generar_beep(frecuencia: int, duracion: float):
        """
        Genera un pitido sinusoidal puro en memoria con numpy.
        No requiere archivos de audio externos.
        """
        tasa = 44100
        t    = np.linspace(0, duracion, int(duracion * tasa), endpoint=False)
        onda = (np.sin(2 * np.pi * frecuencia * t) * 32767).astype(np.int16)
        estereo = np.column_stack([onda, onda])
        try:
            return pygame.sndarray.make_sound(estereo)
        except Exception:
            return None

    # ----------------------------------------------------------
    # Alertas visuales
    # ----------------------------------------------------------

    def dibujar_estado(self, frame, resultado, metricas_sesion: dict):
        """
        Dibuja la interfaz completa sobre el frame:
          - Barra de estado superior (color según nivel)
          - Panel de score de somnolencia
          - Panel de indicadores (EAR, MAR, ángulo, PERCLOS)
          - Panel de estadísticas de sesión
          - Alerta parpadeante si es necesario

        Parámetros:
            frame: imagen BGR de OpenCV
            resultado: dict de DetectorSueno.procesar_frame()
            metricas_sesion: dict de AnalizadorSesion.actualizar()
        """
        if not resultado["rostro_detectado"]:
            self._dibujar_sin_rostro(frame)
        else:
            nivel = metricas_sesion.get("nivel", "ok")
            if nivel == "ok":
                self._dibujar_monitoreo(frame)
            else:
                self._dibujar_alerta_visual(frame, nivel, resultado)

        # Paneles de datos siempre visibles
        if resultado["rostro_detectado"]:
            self._dibujar_score(frame, metricas_sesion)
            self._dibujar_indicadores(frame, resultado, metricas_sesion)
            self._dibujar_estadisticas(frame, metricas_sesion)

        # Instrucción de cierre
        cv2.putText(frame, "Q - salir",
                    (frame.shape[1] - 90, frame.shape[0] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, (160, 160, 160), 1)
        return frame

    def _dibujar_alerta_visual(self, frame, nivel: str, resultado):
        """Dibuja la barra superior y texto de alerta con color y parpadeo según nivel."""
        alto, ancho, _ = frame.shape

        colores = {
            "advertencia": (0, 140, 255),    # Naranja
            "alerta":      (0, 80, 255),     # Naranja-rojo
            "critico":     config.COLOR_ALERTA,  # Rojo
        }
        textos = {
            "advertencia": "ADVERTENCIA - SIGNOS DE CANSANCIO",
            "alerta":      "ALERTA - CONDUCTOR SOMNOLIENTO",
            "critico":     "! CRITICO - CONDUCTOR DORMIDO !",
        }

        color = colores.get(nivel, config.COLOR_ALERTA)
        texto = textos.get(nivel, "ALERTA")

        # Parpadeo solo en nivel crítico
        self._contador_parpadeo += 1
        if self._contador_parpadeo >= 10:
            self._contador_parpadeo = 0
            self._parpadeo_visible  = not self._parpadeo_visible

        mostrar_fondo = (nivel != "critico") or self._parpadeo_visible

        if mostrar_fondo:
            overlay = frame.copy()
            cv2.rectangle(overlay, (0, 0), (ancho, 90), color, -1)
            cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

            (tw, _), _ = cv2.getTextSize(
                texto, cv2.FONT_HERSHEY_DUPLEX,
                config.ESCALA_FUENTE_GRANDE, config.GROSOR_TEXTO_GRANDE)
            x = max(5, (ancho - tw) // 2)
            cv2.putText(frame, texto, (x, 58),
                        cv2.FONT_HERSHEY_DUPLEX,
                        config.ESCALA_FUENTE_GRANDE,
                        config.COLOR_TEXTO,
                        config.GROSOR_TEXTO_GRANDE)

        # Causa de la alerta (siempre visible)
        causas = []
        if resultado["alerta_sueno"]:       causas.append("ojos cerrados")
        if resultado["alerta_bostezo"]:     causas.append("bostezo")
        if resultado["alerta_inclinacion"]: causas.append("cabeza inclinada")
        if causas:
            cv2.putText(frame, "Causa: " + " | ".join(causas),
                        (10, 82),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1)

    def _dibujar_monitoreo(self, frame):
        """Barra verde cuando todo está normal."""
        ancho = frame.shape[1]
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (ancho, 45), (0, 90, 0), -1)
        cv2.addWeighted(overlay, 0.4, frame, 0.6, 0, frame)
        cv2.putText(frame, "MONITOREANDO - CONDUCTOR ACTIVO",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    config.ESCALA_FUENTE_NORMAL, config.COLOR_OK,
                    config.GROSOR_TEXTO_NORMAL)

    def _dibujar_sin_rostro(self, frame):
        """Barra azul cuando no hay rostro detectado."""
        ancho = frame.shape[1]
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (ancho, 45), (130, 60, 0), -1)
        cv2.addWeighted(overlay, 0.4, frame, 0.6, 0, frame)
        cv2.putText(frame, "SIN ROSTRO - Ajuste la camara",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    config.ESCALA_FUENTE_NORMAL, config.COLOR_INFO, 2)

    def _dibujar_score(self, frame, metricas: dict):
        """
        Dibuja la barra del índice de somnolencia (0–100) en la parte superior derecha.
        Verde → amarillo → naranja → rojo según el puntaje.
        """
        alto, ancho, _ = frame.shape
        score  = metricas.get("score", 0)
        nivel  = metricas.get("nivel", "ok")

        # Color degradado según score
        if score < config.SCORE_ADVERTENCIA:
            color_barra = (0, 200, 0)
        elif score < config.SCORE_ALERTA:
            color_barra = (0, 180, 255)
        elif score < config.SCORE_CRITICO:
            color_barra = (0, 80, 255)
        else:
            color_barra = (0, 0, 220)

        # Panel de fondo
        panel_x = ancho - 210
        panel_y = 50
        overlay = frame.copy()
        cv2.rectangle(overlay, (panel_x - 5, panel_y), (ancho - 5, panel_y + 85), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

        cv2.putText(frame, "Somnolencia",
                    (panel_x, panel_y + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.58, (200, 200, 200), 1)

        # Barra de progreso horizontal
        barra_y = panel_y + 28
        barra_w = 190
        barra_h = 18
        cv2.rectangle(frame, (panel_x, barra_y), (panel_x + barra_w, barra_y + barra_h), (60, 60, 60), -1)
        relleno = int(barra_w * (score / 100))
        if relleno > 0:
            cv2.rectangle(frame, (panel_x, barra_y), (panel_x + relleno, barra_y + barra_h), color_barra, -1)
        cv2.rectangle(frame, (panel_x, barra_y), (panel_x + barra_w, barra_y + barra_h), (180, 180, 180), 1)

        # Valor numérico
        cv2.putText(frame, f"{score}/100",
                    (panel_x + barra_w // 2 - 25, barra_y + 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Etiqueta de nivel
        etiquetas = {"ok": "ACTIVO", "advertencia": "CANSANCIO",
                     "alerta": "SOMNOLIENTO", "critico": "DORMIDO"}
        cv2.putText(frame, etiquetas.get(nivel, nivel.upper()),
                    (panel_x + 50, barra_y + 45),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color_barra, 2)

    def _dibujar_indicadores(self, frame, resultado: dict, metricas: dict):
        """Panel inferior izquierdo con EAR, MAR, ángulo y PERCLOS."""
        alto = frame.shape[0]
        ear  = metricas.get("ear_suavizado", resultado.get("ear_crudo", 0))
        mar  = resultado.get("mar", 0)
        ang  = resultado.get("angulo_cabeza", 0)
        perc = metricas.get("perclos", 0)

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, alto - 95), (295, alto), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

        asim = resultado.get("asimetria_giro", 0.0)

        c_ear  = config.COLOR_ALERTA if ear  < config.UMBRAL_EAR_DEFECTO              else config.COLOR_OK
        c_mar  = config.COLOR_ALERTA if mar  > config.UMBRAL_MAR                      else config.COLOR_INFO
        c_ang  = config.COLOR_ALERTA if ang  > config.UMBRAL_INCLINACION_GRADOS       else config.COLOR_INFO
        c_asim = config.COLOR_ALERTA if asim > config.UMBRAL_ASIMETRIA_GIRO           else config.COLOR_INFO
        c_perc = config.COLOR_ALERTA if perc > config.UMBRAL_PERCLOS                  else config.COLOR_INFO

        cv2.putText(frame, f"EAR: {ear:.3f}",
                    (8, alto - 94), cv2.FONT_HERSHEY_SIMPLEX, 0.52, c_ear, 1)
        cv2.putText(frame, f"MAR: {mar:.3f}",
                    (8, alto - 74), cv2.FONT_HERSHEY_SIMPLEX, 0.52, c_mar, 1)
        cv2.putText(frame, f"Inclinacion: {ang:.1f} deg",
                    (8, alto - 54), cv2.FONT_HERSHEY_SIMPLEX, 0.52, c_ang, 1)
        cv2.putText(frame, f"Giro: {asim:.2f}  (max {config.UMBRAL_ASIMETRIA_GIRO:.2f})",
                    (8, alto - 34), cv2.FONT_HERSHEY_SIMPLEX, 0.52, c_asim, 1)
        cv2.putText(frame, f"PERCLOS: {perc*100:.1f}%  (max {config.UMBRAL_PERCLOS*100:.0f}%)",
                    (8, alto - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.52, c_perc, 1)

    def _dibujar_estadisticas(self, frame, metricas: dict):
        """Panel de estadísticas de sesión en la esquina inferior derecha."""
        alto, ancho, _ = frame.shape

        tiempo    = metricas.get("tiempo_sesion", "00:00")
        alertas   = metricas.get("total_alertas_sueno", 0)
        bostezos  = metricas.get("total_bostezos", 0)
        score_max = metricas.get("score_maximo", 0)

        overlay = frame.copy()
        cv2.rectangle(overlay, (ancho - 210, alto - 95), (ancho, alto), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

        cv2.putText(frame, f"Sesion: {tiempo}",
                    (ancho - 200, alto - 74), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (180, 180, 180), 1)
        cv2.putText(frame, f"Alertas sueno: {alertas}",
                    (ancho - 200, alto - 54), cv2.FONT_HERSHEY_SIMPLEX, 0.52,
                    config.COLOR_ALERTA if alertas > 0 else (180, 180, 180), 1)
        cv2.putText(frame, f"Bostezos: {bostezos}",
                    (ancho - 200, alto - 34), cv2.FONT_HERSHEY_SIMPLEX, 0.52, config.COLOR_INFO, 1)
        cv2.putText(frame, f"Score max: {score_max}/100",
                    (ancho - 200, alto - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (180, 180, 180), 1)
