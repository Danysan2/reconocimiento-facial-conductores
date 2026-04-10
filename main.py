# ============================================================
# main.py - Punto de entrada del Sistema de Alerta para Conductores
# Institución Educativa Cristo Rey - Arauca, Colombia
# Equipo: Any Valeria Speranza, Astrid Linet Carreño, David Santiago Bovelo
# Proyecto SENA - Formación Técnica en Sistemas
# ============================================================
#
# Uso:
#   python main.py
#
# Requisitos previos:
#   pip install -r requirements.txt
#   Descargar face_landmarker.task y colocarlo en esta carpeta.
#
# El programa abre la cámara, calibra el umbral para el conductor
# y luego monitorea en tiempo real. Presione Q para cerrar.
# ============================================================

import sys
import time
import numpy as np
import cv2

import config
from detector   import DetectorSueno
from alertas    import GestorAlertas
from calibrador import Calibrador
from sesion     import AnalizadorSesion


def inicializar_ventana():
    """Crea la ventana redimensionable y la fija a 1600x900."""
    cv2.namedWindow(config.NOMBRE_VENTANA, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(config.NOMBRE_VENTANA, config.VENTANA_ANCHO, config.VENTANA_ALTO)


def inicializar_camara():
    """Abre la cámara web y configura resolución y FPS."""
    camara = cv2.VideoCapture(config.INDICE_CAMARA)
    if not camara.isOpened():
        print("[ERROR] No se pudo abrir la cámara.")
        print("  → Verifique que la cámara esté conectada y no esté en uso.")
        return None
    camara.set(cv2.CAP_PROP_FRAME_WIDTH,  config.RESOLUCION_CAM_ANCHO)
    camara.set(cv2.CAP_PROP_FRAME_HEIGHT, config.RESOLUCION_CAM_ALTO)
    camara.set(cv2.CAP_PROP_FPS,          config.FPS_OBJETIVO)
    print("[OK] Cámara inicializada correctamente.")
    return camara


def mostrar_bienvenida():
    """
    Muestra la pantalla de presentación del instituto y del proyecto.
    El usuario debe presionar cualquier tecla para continuar.
    """
    img = np.zeros((config.VENTANA_ALTO, config.VENTANA_ANCHO, 3), dtype="uint8")

    # Fondo azul oscuro degradado simulado con rectángulos
    for i in range(0, config.VENTANA_ALTO, 4):
        intensidad = int(20 + (i / config.VENTANA_ALTO) * 30)
        cv2.rectangle(img, (0, i), (config.VENTANA_ANCHO, i + 4),
                      (intensidad, intensidad // 2, intensidad * 2), -1)

    # Línea superior decorativa
    cv2.line(img, (60, 110), (config.VENTANA_ANCHO - 60, 110), (0, 200, 255), 3)
    cv2.line(img, (60, 115), (config.VENTANA_ANCHO - 60, 115), (0, 100, 160), 1)

    # Nombre del instituto
    cv2.putText(img, "INSTITUCION EDUCATIVA TECNICA",
                (config.VENTANA_ANCHO // 2 - 480, 80),
                cv2.FONT_HERSHEY_DUPLEX, 1.5, (0, 220, 255), 3)
    cv2.putText(img, "CRISTO REY",
                (config.VENTANA_ANCHO // 2 - 145, 160),
                cv2.FONT_HERSHEY_DUPLEX, 2.2, (0, 220, 255), 4)
    cv2.putText(img, "Arauca, Colombia",
                (config.VENTANA_ANCHO // 2 - 155, 210),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (150, 200, 255), 2)

    # Línea separadora
    cv2.line(img, (200, 250), (config.VENTANA_ANCHO - 200, 250), (0, 180, 100), 2)

    # Título del proyecto
    cv2.putText(img, "Sistema de Alerta para Conductores",
                (config.VENTANA_ANCHO // 2 - 430, 320),
                cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2)
    cv2.putText(img, "Prevencion de accidentes por sueno al volante",
                (config.VENTANA_ANCHO // 2 - 430, 375),
                cv2.FONT_HERSHEY_SIMPLEX, 0.95, (180, 180, 180), 2)

    # Línea separadora
    cv2.line(img, (200, 410), (config.VENTANA_ANCHO - 200, 410), (60, 60, 60), 1)

    # Formación SENA
    cv2.putText(img, "Formacion SENA - Proyecto 2026",
                (config.VENTANA_ANCHO // 2 - 340, 455),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 200, 120), 2)

    # Integrantes
    cv2.putText(img, "Integrantes:",
                (config.VENTANA_ANCHO // 2 - 90, 510),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 1)
    integrantes = [
        "Any Valeria Speranza Ramirez",
        "Astrid Linet Carreno Parales",
        "David Santiago Bovelo Jaramillo",
    ]
    for i, nombre in enumerate(integrantes):
        cv2.putText(img, nombre,
                    (config.VENTANA_ANCHO // 2 - 220, 548 + i * 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75, (220, 220, 220), 1)

    # Línea inferior decorativa
    cv2.line(img, (60, 700), (config.VENTANA_ANCHO - 60, 700), (0, 200, 255), 2)

    # Aviso de calibración
    cv2.putText(img, "A continuacion se realizara la calibracion de ojos (10 segundos).",
                (config.VENTANA_ANCHO // 2 - 470, 750),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 255, 180), 2)
    cv2.putText(img, "Presione cualquier tecla para comenzar...",
                (config.VENTANA_ANCHO // 2 - 310, 800),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 100), 2)

    cv2.imshow(config.NOMBRE_VENTANA, img)
    cv2.waitKey(0)   # Esperar cualquier tecla


def fase_calibracion(camara, detector, calibrador):
    """
    Fase de calibración: muestra la cámara con la pantalla de calibración
    durante SEGUNDOS_CALIBRACION segundos, recopila muestras de EAR y
    calcula el umbral personalizado del conductor.

    Retorna True si completó correctamente, False si el usuario presionó Q.
    """
    print("\n--- FASE DE CALIBRACIÓN ---")
    print(f"Mantenga los ojos abiertos mirando la cámara durante {config.SEGUNDOS_CALIBRACION} segundos.")

    tiempo_inicio   = time.time()
    total_segundos  = config.SEGUNDOS_CALIBRACION

    while True:
        tiempo_transcurrido = time.time() - tiempo_inicio
        tiempo_restante     = total_segundos - tiempo_transcurrido

        if tiempo_restante <= 0:
            break

        ok, frame = camara.read()
        if not ok or frame is None:
            continue
        frame = cv2.flip(frame, 1)

        # Analizar el frame para obtener EAR (sin umbral personalizado aún)
        resultado = detector.procesar_frame(frame)
        if resultado["rostro_detectado"]:
            calibrador.agregar_muestra(resultado["ear_crudo"])

        # Superponer pantalla de calibración sobre el frame con landmarks
        frame_visual = calibrador.dibujar_pantalla_calibracion(
            resultado["frame_anotado"], tiempo_restante, total_segundos
        )
        cv2.imshow(config.NOMBRE_VENTANA, frame_visual)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord('q') or tecla == ord('Q') or tecla == 27:
            return False

    # Calcular el umbral personalizado
    calibrador.finalizar()

    # Mostrar resultado de calibración durante 2 segundos
    ok, frame = camara.read()
    if ok and frame is not None:
        frame = cv2.flip(frame, 1)
        frame_resultado = calibrador.dibujar_resultado(frame)
        cv2.imshow(config.NOMBRE_VENTANA, frame_resultado)
        cv2.waitKey(2000)

    return True


def calcular_pausa_fps(tiempo_inicio_frame):
    """Calcula el tiempo de espera para mantener el FPS objetivo."""
    tiempo_objetivo  = 1.0 / config.FPS_OBJETIVO
    transcurrido     = time.time() - tiempo_inicio_frame
    return max(1, int((tiempo_objetivo - transcurrido) * 1000))


def mostrar_resumen_sesion(analizador: AnalizadorSesion):
    """Imprime el resumen de la sesión en consola al cerrar el programa."""
    print("\n" + "=" * 60)
    print("  RESUMEN DE SESIÓN")
    print("=" * 60)
    print(f"  Duración total:         {analizador._tiempo_sesion()}")
    print(f"  Alertas de sueño:       {analizador.total_alertas_sueno}")
    print(f"  Alertas de bostezo:     {analizador.total_alertas_bostezo}")
    print(f"  Alertas de inclinación: {analizador.total_alertas_inclinacion}")
    print(f"  Bostezos únicos:        {analizador.total_bostezos}")
    print(f"  Score máximo:           {analizador.score_maximo}/100")
    print("=" * 60)


def ejecutar_sistema():
    """Bucle principal del sistema de monitoreo."""
    print("=" * 60)
    print("  SISTEMA DE ALERTA PARA CONDUCTORES")
    print("  I.E. Cristo Rey - Arauca, Colombia")
    print("  Proyecto SENA - 2026")
    print("=" * 60)
    print("Inicializando componentes...")

    # Inicializar ventana y mostrar pantalla de bienvenida
    inicializar_ventana()
    mostrar_bienvenida()

    # Inicializar cámara
    camara = inicializar_camara()
    if camara is None:
        sys.exit(1)

    # Inicializar detector (umbral por defecto hasta que calibre)
    detector   = DetectorSueno(umbral_ear=config.UMBRAL_EAR_DEFECTO)
    calibrador = Calibrador()
    alertas    = GestorAlertas()

    print("[OK] Detector facial inicializado.")
    print("[OK] Sistema de alertas listo.")

    # ---- FASE 1: Calibración personal ----
    calibracion_ok = fase_calibracion(camara, detector, calibrador)
    if not calibracion_ok:
        print("\nCalibración cancelada. Cerrando sistema.")
        camara.release()
        cv2.destroyAllWindows()
        sys.exit(0)

    # Aplicar el umbral personalizado al detector
    detector.umbral_ear = calibrador.umbral_ear
    print(f"[OK] Umbral EAR personalizado aplicado: {calibrador.umbral_ear:.3f}")

    # ---- FASE 2: Monitoreo con análisis de sesión ----
    analizador = AnalizadorSesion(umbral_ear=calibrador.umbral_ear)

    print()
    print("Monitoreo activo. Presione Q para salir.")
    print("-" * 60)

    while True:
        tiempo_inicio = time.time()

        ok, frame = camara.read()
        if not ok or frame is None:
            time.sleep(0.05)
            continue

        frame = cv2.flip(frame, 1)

        # 1. Analizar frame con el EAR crudo (sin suavizar aún)
        resultado = detector.procesar_frame(frame)

        # 2. Si hay rostro, actualizar el analizador de sesión
        #    (suaviza el EAR, calcula PERCLOS e índice de somnolencia)
        if resultado["rostro_detectado"]:
            metricas = analizador.actualizar(
                ear_crudo          = resultado["ear_crudo"],
                mar                = resultado["mar"],
                alerta_sueno       = resultado["alerta_sueno"],
                alerta_bostezo     = resultado["alerta_bostezo"],
                alerta_inclinacion = resultado["alerta_inclinacion"],
            )

            # 3. Volver a evaluar la alerta de sueño con el EAR YA suavizado
            #    para reducir falsas alarmas por parpadeos rápidos
            resultado_refinado = detector.procesar_frame(
                frame, ear_suavizado=metricas["ear_suavizado"]
            )
            # Conservar el frame ya anotado del primer procesado
            resultado_refinado["frame_anotado"] = resultado["frame_anotado"]
        else:
            # Sin rostro: métricas vacías
            metricas = {
                "ear_suavizado": 1.0, "perclos": 0.0, "score": 0,
                "nivel": "ok", "tiempo_sesion": analizador._tiempo_sesion(),
                "total_alertas_sueno": analizador.total_alertas_sueno,
                "total_alertas_bostezo": analizador.total_alertas_bostezo,
                "total_bostezos": analizador.total_bostezos,
                "score_maximo": analizador.score_maximo,
            }
            resultado_refinado = resultado

        # 4. Actualizar nivel de alerta sonora (escalonada)
        nivel = metricas.get("nivel", "ok")
        hay_alerta = (
            resultado_refinado["alerta_sueno"] or
            resultado_refinado["alerta_bostezo"] or
            resultado_refinado["alerta_inclinacion"]
        )
        if hay_alerta:
            # Si hay detección física (ej: solo inclinación) pero el score
            # compuesto aún no supera el umbral de "advertencia", garantizar
            # al menos nivel "advertencia" para que el pitido sí suene.
            nivel_sonido = nivel if nivel != "ok" else "advertencia"
            alertas.actualizar_nivel(nivel_sonido)
        else:
            alertas.detener_alerta_sonora()

        # 5. Dibujar toda la interfaz sobre el frame
        frame_final = alertas.dibujar_estado(
            resultado_refinado["frame_anotado"], resultado_refinado, metricas
        )
        cv2.imshow(config.NOMBRE_VENTANA, frame_final)

        # 6. Log en consola solo en cambios de nivel (evita spam)
        if nivel != "ok" and resultado_refinado["rostro_detectado"]:
            ear_s = metricas.get("ear_suavizado", 0)
            perc  = metricas.get("perclos", 0)
            score = metricas.get("score", 0)
            print(f"[{nivel.upper():12s}] score={score:3d}  EAR={ear_s:.3f}  PERCLOS={perc*100:.1f}%")

        # 7. Esperar para mantener FPS objetivo
        pausa_ms = calcular_pausa_fps(tiempo_inicio)
        tecla = cv2.waitKey(pausa_ms) & 0xFF
        if tecla == ord('q') or tecla == ord('Q') or tecla == 27:
            print("\nCerrando el sistema...")
            break

    # --- Limpieza al salir ---
    alertas.detener_alerta_sonora()
    mostrar_resumen_sesion(analizador)
    analizador.cerrar()
    detector.liberar()
    camara.release()
    cv2.destroyAllWindows()
    print("[OK] Sistema cerrado correctamente.")


if __name__ == "__main__":
    ejecutar_sistema()
