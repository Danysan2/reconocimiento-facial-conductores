# Sistema de Alerta para Conductores

**Institución Educativa Técnica Cristo Rey — Arauca, Colombia**
Proyecto SENA 2024

**Equipo:**
- Any Valeria Speranza Ramírez
- Astrid Linet Carreño Parales
- David Santiago Bovelo Jaramillo

---

## Requisitos del sistema

- Windows 10 u 11 (64 bits)
- Python **3.10, 3.11 o 3.12** instalado
- Cámara web (integrada o USB)
- Parlante o audífonos
- Archivo **`face_landmarker.task`** en la carpeta del proyecto (ver Paso 3)

> **Nota:** Python 3.13 **no** es compatible con MediaPipe todavía. Si lo tienes, instala la versión 3.11.

---

## Instalación

### Paso 1 — Verificar Python

Abrir el símbolo del sistema (`cmd`) y ejecutar:

```
python --version
```

Debe mostrar `Python 3.10.x`, `3.11.x` o `3.12.x`.

Si no está instalado o tiene la versión 3.13, descargar Python 3.11 desde:
`https://www.python.org/downloads/release/python-3119/`

Durante la instalación marcar la opción **"Add Python to PATH"**.

---

### Paso 2 — Instalar las librerías

En el símbolo del sistema, ir a la carpeta del proyecto:

```
cd ruta\de\la\carpeta\reconocimiento-facial
```

Luego ejecutar:

```
pip install -r requirements.txt
```

Esto descarga e instala automáticamente: OpenCV, MediaPipe, NumPy, Pygame y SciPy.
Puede tardar varios minutos la primera vez.

---

### Paso 3 — Descargar el modelo de IA

El sistema usa un modelo de inteligencia artificial de Google llamado
`face_landmarker.task`. Este archivo **no está incluido** por su tamaño.

Descargarlo desde:
```
https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
```

Colocar el archivo descargado **directamente en la carpeta del proyecto**
(en la misma carpeta donde está `main.py`).

---

### Paso 4 — Ejecutar el programa

```
python main.py
```

---

## Estructura de la carpeta

```
reconocimiento-facial/
│
├── main.py               ← Ejecutar este archivo
├── detector.py           ← Detección facial (EAR, MAR, inclinación)
├── alertas.py            ← Alertas sonoras y visuales
├── calibrador.py         ← Calibración personal del EAR
├── sesion.py             ← PERCLOS, score e índice de somnolencia
├── config.py             ← Parámetros configurables
├── face_landmarker.task  ← Modelo de IA (descargar manualmente)
├── requirements.txt      ← Lista de librerías
├── logs/                 ← Logs CSV de cada sesión (se crean automáticamente)
│
├── documentacion_tecnica.txt     ← Guía completa del sistema
└── implementacion_colombia.txt   ← Mejoras futuras e impacto social
```

---

## Uso rápido

| Acción | Cómo |
|--------|------|
| Iniciar el sistema | `python main.py` |
| Saltar calibración | Presionar Q durante los 10 segundos |
| Cerrar el programa | Presionar **Q** en cualquier momento |
| Ver logs de sesión | Carpeta `logs/` → archivos `.csv` |
| Cambiar cámara | Editar `INDICE_CAMARA` en `config.py` |
| Desactivar log CSV | Cambiar `GUARDAR_LOG = False` en `config.py` |

---

## Solución de problemas

**"No se pudo abrir la cámara"**
→ Cerrar Teams, Zoom u otras apps que usen la cámara.
→ Si tiene varias cámaras, cambiar `INDICE_CAMARA = 1` en `config.py`.

**"No se pudo inicializar MediaPipe"**
→ Verificar que `face_landmarker.task` esté en la carpeta del proyecto.
→ Verificar que la versión de Python sea 3.10, 3.11 o 3.12 (no 3.13).

**No suena el pitido**
→ Subir el volumen del computador.
→ Si pygame falla, el sistema usa automáticamente el pitido de Windows.

**La alerta se activa sin tener sueño**
→ Mejorar la iluminación del ambiente.
→ Aumentar `UMBRAL_EAR_DEFECTO` de `0.25` a `0.22` en `config.py`.

**La ventana se ve pequeña**
→ Cambiar `VENTANA_ANCHO` y `VENTANA_ALTO` en `config.py`.
→ También se puede redimensionar la ventana con el ratón.
