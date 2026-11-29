"""
propuesta_hk.py — PROPUESTA: Held–Karp precalculado + ranking de mochilas.

Idea general (dos fases):

  FASE 1 — PRECÁLCULO (una vez por red y conjunto de pedidos).
    Los recorridos no dependen de la capacidad ni del límite de tiempo del
    escenario: solo de la red y de dónde están los pedidos. Por eso se corre
    Held–Karp UNA vez sobre TODOS los subconjuntos de pedidos y se guarda,
    para cada subconjunto S:
        viaje[S] = minutos mínimos para salir del depósito, pasar por los
                   centros de S (en el mejor orden) y volver al depósito.
    Junto con viaje[S] se guardan cajas[S], servicio[S], prioridad[S] y los
    punteros necesarios para reconstruir el orden.

    Además se arma un RANKING de todos los subconjuntos ("mochilas"):
    ordenados por prioridad decreciente y, ante empate, por tiempo total
    (viaje + servicio) creciente. Es la "lista decreciente de mejores mochilas"
    de la mochila 0/1, pero completa: incluye todas las opciones.

  FASE 2 — CONSULTA (por escenario).
    Se recorre el ranking desde el principio y se devuelve la PRIMERA mochila
    que cumple   cajas[S] <= capacidad   y   viaje[S] + servicio[S] <= límite.
    Como el ranking ya está en el orden del criterio de la consigna (más
    prioridad, luego menos tiempo total), la primera que cumple es la óptima.
    El conjunto vacío (prioridad 0, tiempo 0) siempre cumple, así que la
    consulta siempre termina.

Tabla de Held–Karp (en lenguaje llano):
  costo[S][j] = minutos mínimos de VIAJE para salir del depósito, visitar
                exactamente los centros de S y estar parado en j (último de S).
  S se guarda como un número binario ("máscara"): el bit i vale 1 si el
  pedido i está en S. Ej. con 3 pedidos, 0b101 = {pedido 0, pedido 2}.
  Base:  costo[{k}][k] = dist(depósito, k)
  Paso:  costo[S + k][k] = min_j  costo[S][j] + dist(j, k)    (k fuera de S)
  Cierre: viaje[S] = min_j  costo[S][j] + dist(j, depósito)

Por qué basta con visitar SOLO los centros elegidos: dist son caminos
mínimos de Dijkstra sobre la red completa, así que cumplen la desigualdad
triangular. Pasar por un centro (o cruce) extra sin atenderlo ya está
incluido dentro de esos caminos, y desviarse a otro lado nunca acorta.
Repetir nodos y tramos también está permitido: si el mejor camino entre dos
centros vuelve por donde vino, Dijkstra lo devuelve así.

Garantía: el plan es ÓPTIMO para el escenario (máxima prioridad; ante
empate, mínimo tiempo total).
Limitación: memoria y tiempo de la fase 1 crecen como 2^n * n y 2^n * n^2
(n = cantidad de pedidos). Si la red cambia (un tramo cerrado), las
distancias cambian y la fase 1 se tiene que rehacer para esa red.
"""

from array import array

from grafo import expandir_recorrido

INF = 2**31 - 1   # "infinito" que entra en un entero de 32 bits
MAX_PEDIDOS = 20  # 2^20 * 20 = 21 millones de celdas (~100 MB): límite práctico


class TablaRecorridos:
    """Resultado de la FASE 1 para una red y un conjunto de pedidos.

    Se guarda en arreglos planos (módulo `array`) indexados por máscara,
    en lugar de diccionarios: ocupan mucha menos memoria (4 bytes por
    entero, 1 byte por puntero) y se acceden en O(1)."""

    def __init__(self, inst):
        ids = inst["pedidos"]
        n = len(ids)
        if n > MAX_PEDIDOS:
            raise ValueError(f"{n} pedidos: 2^{n} subconjuntos superan el límite práctico de {MAX_PEDIDOS}")
        dep = inst["deposito"]
        nodo = [inst["nodo"][p] for p in ids]
        D = inst["dist"]
        d = [[D[nodo[i]][nodo[k]] for k in range(n)] for i in range(n)]
        ida = [D[dep][nodo[k]] for k in range(n)]
        vuelta = [D[nodo[k]][dep] for k in range(n)]

        total_mascaras = 1 << n
        self.ids = ids
        self.n = n

        # --- Held–Karp: costo[S*n + j] y previo[S*n + j] -----------------
        # previo = índice del pedido anterior a j; -1 = venía del depósito.
        costo = array("i", [INF]) * (total_mascaras * n)
        previo = array("b", [-1]) * (total_mascaras * n)
        for k in range(n):
            costo[(1 << k) * n + k] = ida[k]

        # Se recorren las máscaras en orden creciente: S | bit(k) > S, así
        # que cuando se procesa S todos sus subconjuntos ya están resueltos.
        for S in range(1, total_mascaras):
            base = S * n
            fuera = [k for k in range(n) if not S >> k & 1]
            for j in range(n):
                if not S >> j & 1:
                    continue
                c = costo[base + j]
                if c == INF:
                    continue
                dj = d[j]
                for k in fuera:
                    idx = (S | 1 << k) * n + k
                    nuevo = c + dj[k]
                    # Mejora estricta: ante empate queda el j de índice menor
                    # (se prueba primero), así el resultado es reproducible.
                    if nuevo < costo[idx]:
                        costo[idx] = nuevo
                        previo[idx] = j

        # --- Cierre del ciclo y acumulados de cada mochila ----------------
        self.viaje = array("i", [0]) * total_mascaras
        self.ultimo = array("b", [-1]) * total_mascaras
        self.cajas = array("i", [0]) * total_mascaras
        self.servicio = array("i", [0]) * total_mascaras
        self.prioridad = array("i", [0]) * total_mascaras
        cajas = [inst["cajas"][p] for p in ids]
        serv = [inst["servicio"][p] for p in ids]
        prio = [inst["prioridad"][p] for p in ids]
        for S in range(1, total_mascaras):
            # Acumulados por "bit más bajo": S = resto + {i}. Cada máscara se
            # calcula en O(1) a partir de una más chica ya calculada.
            i = (S & -S).bit_length() - 1
            resto = S & (S - 1)
            self.cajas[S] = self.cajas[resto] + cajas[i]
            self.servicio[S] = self.servicio[resto] + serv[i]
            self.prioridad[S] = self.prioridad[resto] + prio[i]
            base = S * n
            mejor, j_fin = INF, -1
            for j in range(n):
                if S >> j & 1 and costo[base + j] + vuelta[j] < mejor:
                    mejor, j_fin = costo[base + j] + vuelta[j], j
            self.viaje[S] = mejor
            self.ultimo[S] = j_fin

        self.previo = previo
        self._costo = costo   # se conserva solo para pruebas

        # --- Ranking de mochilas -----------------------------------------
        # Orden del criterio de la consigna: mayor prioridad, menor tiempo
        # total. Último desempate: la lista de ids menor (reproducible).
        self.ranking = array("i", sorted(
            range(total_mascaras),
            key=lambda S: (-self.prioridad[S], self.viaje[S] + self.servicio[S],
                           self.elegidos(S))))

    def elegidos(self, S):
        """Ids de los pedidos de la máscara S, en orden."""
        return tuple(self.ids[i] for i in range(self.n) if S >> i & 1)

    def total(self, S):
        return self.viaje[S] + self.servicio[S]

    def consultar(self, capacidad, limite):
        """FASE 2: primera mochila del ranking que cumple las dos restricciones.
        Devuelve (máscara, posición en el ranking)."""
        for posicion, S in enumerate(self.ranking):
            if self.cajas[S] <= capacidad and self.viaje[S] + self.servicio[S] <= limite:
                return S, posicion
        raise AssertionError("inalcanzable: el conjunto vacío siempre cumple")

    def orden(self, S):
        """Reconstruye el mejor orden de visita de S siguiendo los punteros."""
        n = self.n
        orden_idx = []
        j = self.ultimo[S]
        while j != -1:
            orden_idx.append(j)
            anterior = self.previo[S * n + j]
            S ^= 1 << j
            j = anterior
        return [self.ids[i] for i in reversed(orden_idx)]


def clave_red(inst):
    """Identifica la red y los pedidos para los que vale una TablaRecorridos.
    Dos escenarios con la misma clave comparten la fase 1 (solo cambian
    capacidad y límite). Si se cierra un tramo, la clave cambia."""
    return (inst["deposito"], tuple(inst["pedidos"]), inst["cerradas"])


def resolver_hk(inst, tablas=None):
    """Resuelve un escenario. `tablas` es un diccionario {clave_red: tabla}
    que se reutiliza entre escenarios; si no se pasa, se calcula la fase 1."""
    if tablas is None:
        tablas = {}
    clave = clave_red(inst)
    if clave not in tablas:
        tablas[clave] = TablaRecorridos(inst)
    tabla = tablas[clave]

    S, posicion = tabla.consultar(inst["capacidad"], inst["limite"])
    orden = tabla.orden(S)
    return {
        "metodo": "Propuesta: Held–Karp precalculado + ranking de mochilas",
        "pedidos": sorted(orden),
        "orden": orden,
        "recorrido": expandir_recorrido(inst, orden),
        "mochilas_revisadas": posicion + 1,
        "mochilas_totales": len(tabla.ranking),
    }
