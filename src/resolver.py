"""
resolver.py — Programa principal: resuelve cada escenario con las dos soluciones.

Ejecutar desde la carpeta del proyecto:
    python3 src/resolver.py                      # usa datos/adaptados (dataset final)
    python3 src/resolver.py datos/otra_carpeta   # cualquier carpeta con los 4 CSV

Etapas:
  1. Cargar y validar los datos (si hay problemas, se detiene).
  2. Para cada escenario: resolver con la referencia (greedy) y con la
     propuesta (Held–Karp precalculado + ranking), medir tiempos y verificar
     cada plan con el verificador independiente.
  3. Guardar en resultados/: tabla CSV y planes completos en JSON (pedidos,
     orden, recorrido nodo por nodo y verificación), para recalcular totales.

Medición del tiempo de ejecución: time.perf_counter(), en milisegundos,
mediana de REPETICIONES corridas.
  - Referencia: construir_instancia (Dijkstra) + greedy.
  - Propuesta: se informan por separado
      * fase 1 (Dijkstra + Held–Karp + ranking), que se paga una vez por red;
      * consulta (Dijkstra + recorrer el ranking + reconstruir), por escenario.
OJO: el tiempo del programa es una magnitud distinta de los minutos del plan.
"""

import csv
import json
import platform
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from datos import cargar_datos, validar_datos
from grafo import construir_instancia
from verificador import verificar_plan, es_mejor
from referencia_greedy import resolver_greedy
from propuesta_hk import resolver_hk, clave_red, TablaRecorridos

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "resultados"
REPETICIONES = 5


def cronometrar(funcion):
    """Corre `funcion` REPETICIONES veces; devuelve (último resultado, ms)."""
    tiempos = []
    for _ in range(REPETICIONES):
        t0 = time.perf_counter()
        resultado = funcion()
        tiempos.append((time.perf_counter() - t0) * 1000)
    return resultado, tiempos


def resumen_ms(tiempos):
    return {"ms_mediana": round(statistics.median(tiempos), 3),
            "ms_min": round(min(tiempos), 3), "ms_max": round(max(tiempos), 3)}


def main(carpeta_datos):
    datos = cargar_datos(carpeta_datos)
    problemas = validar_datos(datos)
    if problemas:
        print("Datos con problemas:\n  " + "\n  ".join(problemas))
        sys.exit(1)

    SALIDA.mkdir(exist_ok=True)
    tablas = {}            # fase 1 compartida entre escenarios con la misma red
    tiempo_fase1 = {}      # clave_red -> tiempos (ms)
    filas, planes = [], []

    for esc in datos["escenarios"]:
        # --- Referencia ---------------------------------------------------
        plan_ref, t_ref = cronometrar(
            lambda: resolver_greedy(construir_instancia(datos, esc)))

        # --- Propuesta: fase 1 (solo la primera vez que aparece la red) ----
        inst = construir_instancia(datos, esc)
        clave = clave_red(inst)
        if clave not in tablas:
            tablas[clave], tiempo_fase1[clave] = cronometrar(
                lambda: TablaRecorridos(construir_instancia(datos, esc)))
            fase1_nueva = True
        else:
            fase1_nueva = False
        # --- Propuesta: consulta ------------------------------------------
        plan_hk, t_hk = cronometrar(
            lambda: resolver_hk(construir_instancia(datos, esc), tablas))

        resultados = {}
        for nombre, plan, tiempos in (("referencia", plan_ref, t_ref),
                                      ("propuesta", plan_hk, t_hk)):
            v = verificar_plan(datos, esc, plan["pedidos"], plan["recorrido"])
            resultados[nombre] = v
            fila = {
                "escenario": esc["id"], "metodo": nombre,
                "factible": "sí" if v["factible"] else "no",
                "pedidos_atendidos": " ".join(plan["orden"]),
                "n_atendidos": len(plan["pedidos"]),
                "prioridad": v["prioridad"], "cajas": v["cajas"], "capacidad": esc["capacidad"],
                "viaje_min": v["viaje"], "servicio_min": v["servicio"], "total_min": v["total"],
                "limite_min": esc["limite"],
                **resumen_ms(tiempos),
                "fase1_ms_mediana": "", "mochilas_revisadas": "",
                "recorrido": "-".join(plan["recorrido"]),
            }
            if nombre == "propuesta":
                fila["fase1_ms_mediana"] = (round(statistics.median(tiempo_fase1[clave]), 3)
                                            if fase1_nueva else "reutilizada")
                fila["mochilas_revisadas"] = f"{plan['mochilas_revisadas']}/{plan['mochilas_totales']}"
            filas.append(fila)
            planes.append({"escenario": esc["id"], "metodo": plan["metodo"],
                           "pedidos": plan["pedidos"], "orden": plan["orden"],
                           "recorrido": plan["recorrido"], "verificacion": v})

        ganador = ("propuesta" if es_mejor(resultados["propuesta"], resultados["referencia"])
                   else "referencia" if es_mejor(resultados["referencia"], resultados["propuesta"])
                   else "empate")
        for fila in filas[-2:]:
            fila["ganador"] = ganador

    # --- Guardar --------------------------------------------------------------
    with open(SALIDA / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    with open(SALIDA / "planes.json", "w", encoding="utf-8") as f:
        json.dump(planes, f, ensure_ascii=False, indent=2)
    with open(SALIDA / "entorno.txt", "w", encoding="utf-8") as f:
        f.write(f"Python {platform.python_version()} ({platform.python_implementation()})\n"
                f"Sistema: {platform.platform()}\nProcesador: {platform.machine()}\n"
                f"Datos: {Path(carpeta_datos).resolve().relative_to(RAIZ)}\n"
                f"Medición: time.perf_counter(), ms, mediana de {REPETICIONES} corridas.\n")

    # --- Mostrar --------------------------------------------------------------
    print(f"{'escenario':<12} {'método':<11} {'fact':<4} {'prio':>4} {'cajas':>5} "
          f"{'viaje':>5} {'serv':>4} {'total':>5}  {'ms':>8}  pedidos")
    for r in filas:
        print(f"{r['escenario']:<12} {r['metodo']:<11} {r['factible']:<4} {r['prioridad']:>4} "
              f"{r['cajas']:>5} {r['viaje_min']:>5} {r['servicio_min']:>4} {r['total_min']:>5}  "
              f"{r['ms_mediana']:>8}  {r['pedidos_atendidos']}")
    for clave, t in tiempo_fase1.items():
        print(f"Fase 1 de la propuesta ({len(clave[1])} pedidos): "
              f"mediana {statistics.median(t):.3f} ms (se paga una vez por red)")
    print(f"Resultados en {SALIDA.relative_to(RAIZ)}/")


if __name__ == "__main__":
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "datos" / "adaptados"
    main(carpeta)
