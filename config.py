# ============================================================
# config.py - Constantes y parámetros de configuración
# Sistema de Alerta para Conductores
# Institución Educativa Cristo Rey - Arauca, Colombia
# Equipo: Any Valeria Speranza, Astrid Linet Carreño, David Santiago Bovelo
# ============================================================

# --- Cámara y ventana ---
INDICE_CAMARA        = 0     # Índice de la cámara web (0 = cámara por defecto)
FPS_OBJETIVO         = 15    # Frames por segundo máximos para no saturar el CPU
RESOLUCION_CAM_ANCHO = 1280  # Resolución de captura (la mayoría de webcams soporta 1280x720)
RESOLUCION_CAM_ALTO  = 720
VENTANA_ANCHO        = 1600  # Tamaño de la ventana en pantalla
VENTANA_ALTO         = 900

# --- Detección de ojos (Eye Aspect Ratio - EAR) ---
# El umbral real se calcula por persona en la calibración.
# Este valor se usa si el conductor salta la calibración.
UMBRAL_EAR_DEFECTO = 0.25

# Suavizado: media móvil sobre los últimos N frames de EAR
VENTANA_SUAVIZADO_EAR = 5

# Frames consecutivos con ojos cerrados antes de activar alerta
# Con 15 FPS → 45 frames ≈ 3 segundos
FRAMES_ALERTA_SUENO = 45

# Landmarks de MediaPipe FaceLandmarker para cada ojo
# Orden: [esquina_ext, arriba_ext, arriba_int, esquina_int, abajo_int, abajo_ext]
LANDMARKS_OJO_IZQUIERDO = [33, 160, 158, 133, 153, 144]
LANDMARKS_OJO_DERECHO   = [362, 385, 387, 263, 373, 380]

# --- Detección de bostezos (Mouth Aspect Ratio - MAR) ---
UMBRAL_MAR = 0.6            # MAR > 0.6 → boca muy abierta (bostezo)
FRAMES_ALERTA_BOSTEZO = 20  # Frames consecutivos para confirmar bostezo

# Landmarks de la boca: [arriba, abajo, izquierda, derecha]
LANDMARKS_BOCA = [13, 14, 78, 308]

# --- Detección de inclinación y giro de cabeza ---
# Inclinación lateral (oreja hacia el hombro)
UMBRAL_INCLINACION_GRADOS   = 20.0   # Ángulo para activar alerta
UMBRAL_INCLINACION_REARME   = 12.0   # Ángulo que debe bajar para DESACTIVAR (histéresis)
FRAMES_ALERTA_INCLINACION   = 30     # Frames consecutivos para confirmar

# Giro horizontal (mirar a los lados, eje Y)
# Mide asimetría: qué tan descentrada está la nariz respecto a las sienes
UMBRAL_ASIMETRIA_GIRO       = 0.38   # 0 = frente, 1 = perfil completo
UMBRAL_ASIMETRIA_REARME     = 0.25   # Umbral más bajo para desactivar
FRAMES_ALERTA_GIRO          = 30     # Frames para confirmar giro

# Landmarks para medir el eje horizontal del rostro
LANDMARK_SIEN_IZQUIERDA = 234
LANDMARK_SIEN_DERECHA   = 454
LANDMARK_PUNTA_NARIZ    = 4          # Punta de la nariz (para detectar giro)

# --- PERCLOS (Percentage of Eye Closure) ---
# Estándar científico: mide qué % del tiempo los ojos estuvieron cerrados
# dentro de una ventana deslizante de N segundos.
VENTANA_PERCLOS_SEGUNDOS = 60   # Ventana de análisis en segundos
UMBRAL_PERCLOS           = 0.15 # 15% del tiempo con ojos cerrados → peligro

# --- Índice de somnolencia compuesto (0–100) ---
# Pesos de cada señal en el puntaje final
PESO_EAR_BAJO   = 40   # Ojos cerrados sostenido (señal más fuerte)
PESO_PERCLOS    = 35   # Porcentaje histórico de ojos cerrados
PESO_BOSTEZOS   = 15   # Bostezos en la sesión
PESO_INCLINACION = 10  # Inclinación de cabeza

# Umbrales del índice de somnolencia
SCORE_ADVERTENCIA = 30  # Amarillo: señales tempranas de cansancio
SCORE_ALERTA      = 60  # Naranja: alerta moderada
SCORE_CRITICO     = 80  # Rojo: alerta crítica

# --- Calibración personal ---
SEGUNDOS_CALIBRACION = 10   # Duración de la calibración al inicio
FACTOR_UMBRAL_EAR    = 0.75 # umbral = EAR_natural * factor (75% del EAR abierto)

# --- Alarma escalonada ---
# La alarma tiene tres niveles que se activan según el índice de somnolencia
FRECUENCIA_BEEP_SUAVE   = 700   # Hz — advertencia temprana
FRECUENCIA_BEEP_ALERTA  = 1000  # Hz — alerta moderada
FRECUENCIA_BEEP_CRITICO = 1500  # Hz — emergencia

DURACION_BEEP_SUAVE   = 0.4  # segundos
DURACION_BEEP_ALERTA  = 0.8
DURACION_BEEP_CRITICO = 1.2

INTERVALO_BEEP_SUAVE   = 5.0  # segundos entre repeticiones
INTERVALO_BEEP_ALERTA  = 3.0
INTERVALO_BEEP_CRITICO = 1.5

# --- Log de sesión CSV ---
GUARDAR_LOG = True                  # Activar/desactivar el log
CARPETA_LOGS = "logs"               # Subcarpeta donde se guardan los CSV

# --- Visualización ---
COLOR_ALERTA    = (0, 0, 255)       # Rojo en BGR
COLOR_ADVERTENCIA = (0, 140, 255)   # Naranja
COLOR_OK        = (0, 255, 0)       # Verde
COLOR_TEXTO     = (255, 255, 255)   # Blanco
COLOR_INFO      = (0, 200, 255)     # Cian/amarillo

ESCALA_FUENTE_GRANDE = 1.5
ESCALA_FUENTE_NORMAL = 0.7
GROSOR_TEXTO_GRANDE  = 3
GROSOR_TEXTO_NORMAL  = 2

NOMBRE_VENTANA = "Sistema de Alerta para Conductores - Cristo Rey"
