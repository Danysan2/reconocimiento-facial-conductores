# ============================================================
# detector.py - Lógica de detección facial y análisis de sueño
# Sistema de Alerta para Conductores - Versión compatible con Python 3.13
# Institución Educativa Cristo Rey - Arauca, Colombia
# ============================================================

import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from scipy.spatial.distance import euclidean
import config
import cv2


class DetectorSueno:
    """
    Clase principal que inicializa MediaPipe FaceLandmarker (Tasks API)
    y analiza cada frame de video para detectar señales de sueño o cansancio.

    El umbral EAR es dinámico: se pasa desde el Calibrador para que
    el sistema se adapte a cada conductor.
    """

    def __init__(self, umbral_ear: float = config.UMBRAL_EAR_DEFECTO):
        # Umbral personalizado (se actualiza después de la calibración)
        self.umbral_ear = umbral_ear

        # Configurar el Landmarker usando el modelo local
        base_options = python.BaseOptions(model_asset_path='face_landmarker.task')

        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            running_mode=vision.RunningMode.IMAGE
        )

        try:
            self.landmarker = vision.FaceLandmarker.create_from_options(options)
        except Exception as e:
            print(f"[ERROR] No se pudo inicializar MediaPipe: {e}")
            print("Asegúrese de que 'face_landmarker.task' esté en la carpeta del proyecto.")
            raise

        # Contadores de frames consecutivos para cada señal
        self.contador_ojos_cerrados = 0
        self.contador_bostezos      = 0
        self.contador_inclinacion   = 0
        self.contador_giro          = 0

        # Estados con histéresis: una vez activos, requieren bajar más del
        # umbral para desactivarse. Evita el parpadeo on/off del indicador.
        self._inclinacion_activa = False
        self._giro_activo        = False

    def procesar_frame(self, frame, ear_suavizado: float = None):
        """
        Analiza un frame de video y retorna los resultados de detección.

        Parámetros:
            frame: imagen BGR capturada por OpenCV
            ear_suavizado: EAR ya suavizado por AnalizadorSesion (opcional).
                           Si se pasa, se usa para la detección de sueño en
                           lugar del EAR crudo del frame, eliminando ruido.

        Retorna dict con:
            rostro_detectado, ear_crudo, mar, angulo_cabeza,
            alerta_sueno, alerta_bostezo, alerta_inclinacion, frame_anotado
        """
        # Convertir BGR → RGB para MediaPipe
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        resultados = self.landmarker.detect(mp_image)

        # Resultado por defecto cuando no hay rostro
        resultado = {
            "rostro_detectado":   False,
            "ear_crudo":          1.0,
            "mar":                0.0,
            "angulo_cabeza":      0.0,
            "asimetria_giro":     0.0,
            "alerta_sueno":       False,
            "alerta_bostezo":     False,
            "alerta_inclinacion": False,
            "frame_anotado":      frame.copy()
        }

        if not resultados.face_landmarks:
            self._resetear_contadores()
            return resultado

        resultado["rostro_detectado"] = True
        landmarks = resultados.face_landmarks[0]

        alto, ancho, _ = frame.shape
        puntos = self._extraer_puntos(landmarks, ancho, alto)

        # --- EAR crudo (se expone para que sesion.py lo suavice) ---
        ear_izq   = self._calcular_ear(puntos, config.LANDMARKS_OJO_IZQUIERDO)
        ear_der   = self._calcular_ear(puntos, config.LANDMARKS_OJO_DERECHO)
        ear_crudo = (ear_izq + ear_der) / 2.0
        resultado["ear_crudo"] = round(ear_crudo, 3)

        # Para evaluar el sueño, preferimos el EAR suavizado si está disponible
        ear_para_deteccion = ear_suavizado if ear_suavizado is not None else ear_crudo

        # --- MAR (bostezos) ---
        mar = self._calcular_mar(puntos, config.LANDMARKS_BOCA)
        resultado["mar"] = round(mar, 3)

        # --- Ángulo de inclinación lateral (oreja al hombro) ---
        angulo = self._calcular_angulo_cabeza(
            puntos, config.LANDMARK_SIEN_IZQUIERDA, config.LANDMARK_SIEN_DERECHA
        )
        resultado["angulo_cabeza"] = round(angulo, 1)

        # --- Asimetría de giro (mirar a los lados, eje Y) ---
        asimetria = self._calcular_asimetria_giro(puntos)
        resultado["asimetria_giro"] = round(asimetria, 3)

        # --- Evaluar estados con el umbral personalizado ---
        resultado["alerta_sueno"]       = self._evaluar_sueno(ear_para_deteccion)
        resultado["alerta_bostezo"]     = self._evaluar_bostezo(mar)
        alerta_incl = self._evaluar_inclinacion(angulo)
        alerta_giro = self._evaluar_giro(asimetria)
        # La alerta de inclinación agrupa ambas señales de posición de cabeza
        resultado["alerta_inclinacion"] = alerta_incl or alerta_giro

        # --- Dibujar puntos sobre el frame ---
        resultado["frame_anotado"] = self._dibujar_visualizacion(
            frame.copy(), puntos, resultado
        )

        return resultado

    # ----------------------------------------------------------
    # Métodos de cálculo
    # ----------------------------------------------------------

    def _extraer_puntos(self, landmarks, ancho, alto):
        """Convierte landmarks normalizados a coordenadas en píxeles."""
        return {
            idx: (int(lm.x * ancho), int(lm.y * alto))
            for idx, lm in enumerate(landmarks)
        }

    def _calcular_ear(self, puntos, indices):
        """
        Eye Aspect Ratio: mide qué tan abierto está el ojo.
        EAR = (||p2-p6|| + ||p3-p5||) / (2 × ||p1-p4||)
        """
        p1, p2, p3 = puntos[indices[0]], puntos[indices[1]], puntos[indices[2]]
        p4, p5, p6 = puntos[indices[3]], puntos[indices[4]], puntos[indices[5]]

        dist_h = euclidean(p1, p4)
        if dist_h == 0:
            return 1.0
        return (euclidean(p2, p6) + euclidean(p3, p5)) / (2.0 * dist_h)

    def _calcular_mar(self, puntos, indices):
        """Mouth Aspect Ratio: mide la apertura de la boca para detectar bostezos."""
        arriba, abajo  = puntos[indices[0]], puntos[indices[1]]
        izq, der       = puntos[indices[2]], puntos[indices[3]]
        dist_h = euclidean(izq, der)
        if dist_h == 0:
            return 0.0
        return euclidean(arriba, abajo) / dist_h

    def _calcular_angulo_cabeza(self, puntos, idx_izq, idx_der):
        """Calcula el ángulo de inclinación lateral de la cabeza en grados."""
        sien_izq, sien_der = puntos[idx_izq], puntos[idx_der]
        dx = sien_der[0] - sien_izq[0]
        dy = sien_der[1] - sien_izq[1]
        if dx == 0:
            return 90.0
        return abs(np.degrees(np.arctan2(dy, dx)))

    def _calcular_asimetria_giro(self, puntos) -> float:
        """
        Detecta el giro horizontal de la cabeza (eje Y: mirar a los lados).

        Cuando la cabeza gira, la nariz se descentra respecto a las sienes:
          - De frente: nariz centrada → asimetría ≈ 0
          - Girado 45°: nariz muy a un lado → asimetría ≈ 0.4-0.6

        Fórmula:
            dist_izq = distancia horizontal nariz → sien izquierda
            dist_der = distancia horizontal nariz → sien derecha
            asimetría = |dist_izq - dist_der| / (dist_izq + dist_der)
        """
        nariz    = puntos[config.LANDMARK_PUNTA_NARIZ]
        sien_izq = puntos[config.LANDMARK_SIEN_IZQUIERDA]
        sien_der = puntos[config.LANDMARK_SIEN_DERECHA]

        dist_izq = abs(nariz[0] - sien_izq[0])
        dist_der = abs(sien_der[0] - nariz[0])
        total    = dist_izq + dist_der

        if total < 10:   # Cara demasiado pequeña en pantalla, ignorar
            return 0.0
        return abs(dist_izq - dist_der) / total

    # ----------------------------------------------------------
    # Evaluación de estados
    # ----------------------------------------------------------

    def _evaluar_sueno(self, ear):
        """Cuenta frames consecutivos con ojos cerrados usando umbral personalizado."""
        if ear < self.umbral_ear:
            self.contador_ojos_cerrados += 1
        else:
            self.contador_ojos_cerrados = 0
        return self.contador_ojos_cerrados >= config.FRAMES_ALERTA_SUENO

    def _evaluar_bostezo(self, mar):
        if mar > config.UMBRAL_MAR:
            self.contador_bostezos += 1
        else:
            self.contador_bostezos = 0
        return self.contador_bostezos >= config.FRAMES_ALERTA_BOSTEZO

    def _evaluar_inclinacion(self, angulo: float) -> bool:
        """
        Detecta inclinación lateral con histéresis para evitar parpadeo del indicador.
        - Activa cuando el ángulo supera UMBRAL_INCLINACION_GRADOS durante N frames.
        - Solo desactiva cuando el ángulo baja de UMBRAL_INCLINACION_REARME.
        """
        if self._inclinacion_activa:
            # Ya activo: desactivar solo si el ángulo baja del umbral de rearme
            if angulo < config.UMBRAL_INCLINACION_REARME:
                self.contador_inclinacion = 0
                self._inclinacion_activa  = False
        else:
            # Inactivo: acumular frames sobre el umbral alto
            if angulo > config.UMBRAL_INCLINACION_GRADOS:
                self.contador_inclinacion += 1
                if self.contador_inclinacion >= config.FRAMES_ALERTA_INCLINACION:
                    self._inclinacion_activa = True
            else:
                self.contador_inclinacion = 0

        return self._inclinacion_activa

    def _evaluar_giro(self, asimetria: float) -> bool:
        """
        Detecta giro horizontal de la cabeza con histéresis.
        Misma lógica que inclinación: umbral de activación alto, umbral de rearme bajo.
        """
        if self._giro_activo:
            if asimetria < config.UMBRAL_ASIMETRIA_REARME:
                self.contador_giro = 0
                self._giro_activo  = False
        else:
            if asimetria > config.UMBRAL_ASIMETRIA_GIRO:
                self.contador_giro += 1
                if self.contador_giro >= config.FRAMES_ALERTA_GIRO:
                    self._giro_activo = True
            else:
                self.contador_giro = 0

        return self._giro_activo

    def _resetear_contadores(self):
        self.contador_ojos_cerrados = 0
        self.contador_bostezos      = 0
        self.contador_inclinacion   = 0
        self.contador_giro          = 0
        self._inclinacion_activa    = False
        self._giro_activo           = False

    # ----------------------------------------------------------
    # Visualización
    # ----------------------------------------------------------

    def _dibujar_visualizacion(self, frame, puntos, resultado):
        """Dibuja los puntos clave del rostro con colores según el estado."""
        color_ojos  = config.COLOR_ALERTA if resultado["alerta_sueno"]       else config.COLOR_OK
        color_boca  = config.COLOR_ALERTA if resultado["alerta_bostezo"]     else config.COLOR_INFO
        color_sien  = config.COLOR_ALERTA if resultado["alerta_inclinacion"] else config.COLOR_INFO

        for idx in config.LANDMARKS_OJO_IZQUIERDO + config.LANDMARKS_OJO_DERECHO:
            cv2.circle(frame, puntos[idx], 2, color_ojos, -1)

        for idx in config.LANDMARKS_BOCA:
            cv2.circle(frame, puntos[idx], 2, color_boca, -1)

        for idx in [config.LANDMARK_SIEN_IZQUIERDA, config.LANDMARK_SIEN_DERECHA]:
            cv2.circle(frame, puntos[idx], 3, color_sien, -1)

        # Contorno facial tenue para aspecto profesional
        contorno = [10, 338, 297, 332, 284, 251, 389, 356, 454,
                    323, 361, 288, 397, 365, 379, 378, 400, 377,
                    152, 148, 176, 149, 150, 136, 172, 58, 132,
                    93, 234, 127, 162, 21, 54, 103, 67, 109]
        for idx in contorno:
            if idx in puntos:
                cv2.circle(frame, puntos[idx], 1, (120, 120, 120), -1)

        return frame

    def liberar(self):
        """Libera los recursos de MediaPipe."""
        if hasattr(self, 'landmarker'):
            self.landmarker.close()
