# Trabajo final ALGABO: libros que tienen que llegar

## Qué hace
Compara dos estrategias para decidir qué pedidos atender, en qué orden y por qué tramos viajar
(sección 4.2 de la consigna):

- **Referencia: greedy de inserción.** Agrega de a un pedido el de mejor `prioridad / minutos extra`,
  en la posición más barata del recorrido, sin volver atrás. Es rápida y siempre factible, pero no garantiza el óptimo.
- **Propuesta: Held–Karp precalculado + ranking de mochilas.** Tiene dos fases:
  1. **Fase 1, una vez por red.** Held–Karp sobre todos los subconjuntos de pedidos. Guarda el viaje mínimo
     de cada subconjunto (depósito → centros → depósito) y arma un ranking de todos los subconjuntos,
     ordenados por prioridad decreciente y luego por tiempo total creciente.
  2. **Fase 2, por escenario.** Devuelve la primera mochila del ranking que cumple capacidad y límite de tiempo.
     Da el óptimo.

Las dos usan Dijkstra para calcular los caminos mínimos entre el depósito y los centros con pedido.
Los cruces se usan para viajar, pero no son paradas.

## Requisitos
- Python 3.10 o superior (probado con Python 3.12.4 en macOS).
- Sin dependencias externas: solo la biblioteca estándar (`csv`, `heapq`, `array`, `itertools`, `json`,
  `time`, `statistics`, `platform`).

## Cómo ejecutar (desde esta carpeta)
```bash
python3 src/pruebas.py
```
Corre los controles: caso chico a mano, Held–Karp contra permutaciones, ambos métodos contra fuerza bruta,
reutilización de la fase 1 y planes inválidos. Tarda menos de 2 s.
```bash
python3 src/resolver.py [carpeta_de_datos]
```
Resuelve todos los escenarios de la carpeta (por defecto `datos/adaptados`, el dataset final) con las dos soluciones,
verifica cada plan y escribe los resultados en `resultados/`.

Todas las rutas son relativas a la carpeta del proyecto.

## Archivos
| Ruta | Contenido |
|---|---|
| `datos/originales/` | Datos sintéticos de la cátedra sin modificar (CSV, LEEME.md, generar_datos.py) |
| `datos/adaptados/` | Dataset final: original + barrio nuevo (N16–N21, P11–P16) + escenarios E_CIERRE, E_AMPLIADO y E_AMPLIADO_BASE. Ver `CAMBIOS.md` |
| `src/preparar_datos.py` | Genera `datos/adaptados/` a partir de `datos/originales/` |
| `src/datos.py` | Carga y validación de los CSV. Acepta las columnas opcionales `pedidos_incluidos` y `conexiones_cerradas` en `escenarios.csv` |
| `src/grafo.py` | Lista de adyacencia, Dijkstra (heapq, entradas obsoletas), reconstrucción y expansión de recorridos |
| `src/verificador.py` | Verificador independiente (recalcula todo desde `conexiones.csv`) y criterio de comparación |
| `src/referencia_greedy.py` | Solución de referencia (greedy de inserción) |
| `src/propuesta_hk.py` | Solución propuesta (Held–Karp precalculado + ranking de mochilas) |
| `src/resolver.py` | Programa principal: resuelve, mide, verifica y guarda |
| `src/pruebas.py` | Controles de verificación |
| `resultados/resultados.csv` | Por escenario y método: factibilidad, pedidos, prioridad, cajas, viaje/servicio/total, ms, recorrido |
| `resultados/planes.json` | Planes completos: pedidos, orden, recorrido nodo por nodo y verificación |
| `resultados/entorno.txt` | Versión de Python, sistema y procedimiento de medición |

## Medición de tiempos
`time.perf_counter()`, en milisegundos, mediana de 5 corridas.
- **Referencia:** Dijkstra + greedy.
- **Propuesta:** la fase 1 (Dijkstra + Held–Karp + ranking) se informa aparte, porque se paga una vez por red.
  Por escenario se mide solo la consulta (Dijkstra + recorrer el ranking + reconstruir el recorrido).

Los milisegundos del programa cambian según la máquina. Los planes y los minutos del plan no cambian.

## Reproducibilidad
Los dos métodos son deterministas, con desempates explícitos: con los mismos datos siempre dan el mismo plan.
No se usa aleatoriedad.

## Atribución
Los datos originales son de la cátedra ALGABO 2026 y son sintéticos. Solo se usa la biblioteca estándar de Python.
