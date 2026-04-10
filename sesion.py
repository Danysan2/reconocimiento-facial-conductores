# ============================================================
# sesion.py - Análisis de sesión: PERCLOS, índice de somnolencia y log CSV
# Sistema de Alerta para Conductores
# Institución Educativa Cristo Rey - Arauca, Colombia
# ============================================================

import os
import csv
import time
import datetime
from collections import deque
import config


class AnalizadorSesion:
    """
    Mantiene el historial de la sesión de conducción y calcula:
      - Media móvil del EAR (suavizado para eliminar ruido)
      - PERCLOS: % del tiempo que los ojos estuvieron cerrados (ventana de 60s)
      - Índice de somnolencia compuesto 0–100
      - Estadísticas de la sesión (alertas, bostezos, tiempo)
      - Log CSV de eventos (solo timestamps, sin imágenes)
    """

    def __init__(self, umbral_ear: float):
        self.umbral_ear = umbral_ear          # Umbral personalizado (viene del Calibrador)
        self.inicio_sesion = time.time()

        # --- Suavizado EAR ---
        # deque con tamaño máximo = ventana de suavizado
        self._buffer_ear = deque(maxlen=config.VENTANA_SUAVIZADO_EAR)

        # --- PERCLOS ---
        # Guardamos una muestra (0 o 1) por frame durante la ventana de 60s
        # 1 = ojos cerrados, 0 = ojos abiertos
        max_frames_perclos = config.VENTANA_PERCLOS_SEGUNDOS * config.FPS_OBJETIVO
        self._buffer_perclos = deque(maxlen=int(max_frames_perclos))

        # --- Estadísticas de sesión ---
        self.total_alertas_sueno      = 0
        self.total_alertas_bostezo    = 0
        self.total_alertas_inclinacion = 0
        self.total_bostezos           = 0
        self._bostezo_activo          = False   # Para contar bostezos únicos (no frames)
        self._alerta_sueno_activa     = False   # Ídem para alertas

        # --- Score histórico ---
        self.score_actual   = 0
        self.score_maximo   = 0             # Pico más alto de somnolencia en la sesión

        # --- Log CSV ---
        self._archivo_csv  = None
        self._writer_csv   = None
        if config.GUARDAR_LOG:
            self._inicializar_log()

    # ----------------------------------------------------------
    # Método principal — llamar una vez por frame
    # ----------------------------------------------------------

    def actualizar(self, ear_crudo: float, mar: float,
                   alerta_sueno: bool, alerta_bostezo: bool,
                   alerta_inclinacion: bool) -> dict:
        """
        Procesa las métricas del frame actual y retorna un dict con
        todas las métricas de sesión calculadas.

        Parámetros:
            ear_crudo: EAR sin suavizar del frame actual
            mar: Mouth Aspect Ratio del frame actual
            alerta_sueno: True si hay alerta de sueño activa
            alerta_bostezo: True si hay alerta de bostezo activa
            alerta_inclinacion: True si hay alerta de inclinación activa

        Retorna dict con:
            ear_suavizado, perclos, score, nivel,
            tiempo_sesion, total_alertas_sueno, total_bostezos, score_maximo
        """
        # 1. Suavizar EAR
        ear_suavizado = self._suavizar_ear(ear_crudo)

        # 2. Actualizar PERCLOS
        ojos_cerrados_ahora = 1 if ear_suavizado < self.umbral_ear else 0
        self._buffer_perclos.append(ojos_cerrados_ahora)
        perclos = self._calcular_perclos()

        # 3. Contar eventos únicos (no frames)
        self._contar_eventos(alerta_sueno, alerta_bostezo, alerta_inclinacion, mar)

        # 4. Calcular índice de somnolencia compuesto
        score = self._calcular_score(ear_suavizado, perclos, alerta_inclinacion)
        self.score_actual = score
        self.score_maximo = max(self.score_maximo, score)

        # 5. Determinar nivel de peligro
        nivel = self._nivel_desde_score(score)

        # 6. Escribir en el log CSV
        if config.GUARDAR_LOG and self._writer_csv:
            self._escribir_log(ear_suavizado, perclos, score, nivel,
                               alerta_sueno, alerta_bostezo, alerta_inclinacion)

        return {
            "ear_suavizado":          round(ear_suavizado, 3),
            "perclos":                round(perclos, 3),
            "score":                  score,
            "nivel":                  nivel,           # "ok" | "advertencia" | "alerta" | "critico"
            "tiempo_sesion":          self._tiempo_sesion(),
            "total_alertas_sueno":    self.total_alertas_sueno,
            "total_alertas_bostezo":  self.total_alertas_bostezo,
            "total_bostezos":         self.total_bostezos,
            "score_maximo":           self.score_maximo,
        }

    # ----------------------------------------------------------
    # Suavizado EAR (media móvil)
    # ----------------------------------------------------------

    def _suavizar_ear(self, ear_crudo: float) -> float:
        """
        Agrega la lectura actual al buffer y retorna el promedio
        de los últimos N frames (media móvil). Elimina ruido de
        parpadeos rápidos o detecciones inestables.
        """
        self._buffer_ear.append(ear_crudo)
        return sum(self._buffer_ear) / len(self._buffer_ear)

    # ----------------------------------------------------------
    # PERCLOS
    # ----------------------------------------------------------

    def _calcular_perclos(self) -> float:
        """
        Calcula el porcentaje de frames con ojos cerrados dentro
        de la ventana deslizante (últimos 60 segundos).

        PERCLOS = frames_cerrados / total_frames_ventana

        Valor > 0.15 (15%) indica fatiga severa según estudios
        de accidentología vial.
        """
        if not self._buffer_perclos:
            return 0.0
        return sum(self._buffer_perclos) / len(self._buffer_perclos)

    # ----------------------------------------------------------
    # Índice de somnolencia compuesto
    # ----------------------------------------------------------

    def _calcular_score(self, ear_suavizado: float,
                        perclos: float, inclinacion: bool) -> int:
        """
        Combina múltiples señales en un índice de 0 a 100.

        Componentes:
          - EAR bajo: qué tan cerrados están los ojos AHORA (peso 40%)
          - PERCLOS: historial de ojos cerrados en últimos 60s (peso 35%)
          - Bostezos recientes: fatiga acumulada (peso 15%)
          - Inclinación activa: cabeza cayendo (peso 10%)
        """
        # Componente EAR: normalizado entre 0 (ojo abierto) y 1 (ojo cerrado)
        # Si EAR = umbral → contribución 0; si EAR = 0 → contribución máxima
        ratio_ear = max(0.0, (self.umbral_ear - ear_suavizado) / self.umbral_ear)
        componente_ear = ratio_ear * config.PESO_EAR_BAJO

        # Componente PERCLOS: normalizado (0.15 = peligro máximo → 100%)
        ratio_perclos = min(1.0, perclos / config.UMBRAL_PERCLOS)
        componente_perclos = ratio_perclos * config.PESO_PERCLOS

        # Componente bostezos: más bostezos en la sesión → más cansancio
        # Satura en 5 bostezos (más de 5 da lo mismo al score)
        ratio_bostezos = min(1.0, self.total_bostezos / 5.0)
        componente_bostezos = ratio_bostezos * config.PESO_BOSTEZOS

        # Componente inclinación
        componente_inclinacion = config.PESO_INCLINACION if inclinacion else 0

        score = int(componente_ear + componente_perclos +
                    componente_bostezos + componente_inclinacion)
        return min(100, score)

    def _nivel_desde_score(self, score: int) -> str:
        """Convierte el score numérico en un nivel de peligro."""
        if score >= config.SCORE_CRITICO:
            return "critico"
        elif score >= config.SCORE_ALERTA:
            return "alerta"
        elif score >= config.SCORE_ADVERTENCIA:
            return "advertencia"
        else:
            return "ok"

    # ----------------------------------------------------------
    # Conteo de eventos
    # ----------------------------------------------------------

    def _contar_eventos(self, alerta_sueno, alerta_bostezo, alerta_inclinacion, mar):
        """
        Cuenta eventos únicos (flanco de subida) para evitar contar
        el mismo evento miles de veces porque dura varios frames.
        """
        # Alerta de sueño: contar solo cuando empieza (no mientras dura)
        if alerta_sueno and not self._alerta_sueno_activa:
            self.total_alertas_sueno += 1
        self._alerta_sueno_activa = alerta_sueno

        # Alerta de bostezo: ídem
        if alerta_bostezo and not self._bostezo_activo:
            self.total_alertas_bostezo += 1
            self.total_bostezos += 1
        self._bostezo_activo = alerta_bostezo

        if alerta_inclinacion:
            self.total_alertas_inclinacion += 1

    # ----------------------------------------------------------
    # Tiempo de sesión
    # ----------------------------------------------------------

    def _tiempo_sesion(self) -> str:
        """Retorna el tiempo transcurrido desde el inicio en formato MM:SS."""
        segundos_totales = int(time.time() - self.inicio_sesion)
        minutos = segundos_totales // 60
        segundos = segundos_totales % 60
        return f"{minutos:02d}:{segundos:02d}"

    # ----------------------------------------------------------
    # Log CSV
    # ----------------------------------------------------------

    def _inicializar_log(self):
        """
        Crea la carpeta de logs y abre un archivo CSV con el timestamp
        de inicio de sesión como nombre. Solo guarda métricas, nunca imágenes.
        """
        try:
            os.makedirs(config.CARPETA_LOGS, exist_ok=True)
            nombre_archivo = datetime.datetime.now().strftime("sesion_%Y%m%d_%H%M%S.csv")
            ruta = os.path.join(config.CARPETA_LOGS, nombre_archivo)
            self._archivo_csv = open(ruta, "w", newline="", encoding="utf-8")
            self._writer_csv = csv.writer(self._archivo_csv)
            # Encabezados del CSV
            self._writer_csv.writerow([
                "timestamp", "tiempo_sesion", "ear_suavizado",
                "perclos", "score", "nivel",
                "alerta_sueno", "alerta_bostezo", "alerta_inclinacion"
            ])
            print(f"[LOG] Sesión guardada en: {ruta}")
        except Exception as e:
            print(f"[LOG] No se pudo crear el log: {e}")
            self._writer_csv = None

    def _escribir_log(self, ear, perclos, score, nivel,
                      alerta_sueno, alerta_bostezo, alerta_inclinacion):
        """Escribe una fila por segundo aproximadamente (no por frame, para no llenar el disco)."""
        # Escribir solo si ha pasado al menos 1 segundo desde la última escritura
        ahora = time.time()
        if not hasattr(self, '_ultima_escritura'):
            self._ultima_escritura = 0.0
        if ahora - self._ultima_escritura < 1.0:
            return
        self._ultima_escritura = ahora

        try:
            self._writer_csv.writerow([
                datetime.datetime.now().strftime("%H:%M:%S"),
                self._tiempo_sesion(),
                f"{ear:.3f}",
                f"{perclos:.3f}",
                score,
                nivel,
                int(alerta_sueno),
                int(alerta_bostezo),
                int(alerta_inclinacion),
            ])
            self._archivo_csv.flush()  # Asegurar escritura en disco inmediata
        except Exception:
            pass

    def cerrar(self):
        """Cierra el archivo CSV al terminar la sesión."""
        if self._archivo_csv:
            try:
                self._archivo_csv.close()
                print("[LOG] Archivo de sesión guardado correctamente.")
            except Exception:
                pass
