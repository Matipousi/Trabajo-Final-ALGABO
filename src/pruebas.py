"""
pruebas.py — Verificación: caso chico a mano, fuerza bruta y planes inválidos.

Ejecutar:  python3 src/pruebas.py
Si todo está bien, imprime "OK" en cada prueba. Si algo falla, se detiene con
un AssertionError que dice qué prueba falló.

Controles (sección 4.3 de la consigna):
  A. Caso chico comprobable a mano: N00 --10-- N05 --6-- N09.
  B. Tabla de Held–Karp contra fuerza bruta: para cada subconjunto de
     pedidos se prueban TODAS sus permutaciones y se compara con viaje[S].
  C. Escenarios completos contra fuerza bruta: la propuesta debe dar el
     mismo óptimo (prioridad, total); la referencia nunca puede superarlo.
  D. Reutilizar la fase 1 entre escenarios da lo mismo que recalcularla.
  E. Planes deliberadamente inválidos: el verificador debe rechazarlos.
"""

import sys
from itertools import permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from datos import cargar_datos, validar_datos
from grafo import construir_instancia, tiempo_viaje_orden, expandir_recorrido
from verificador import verificar_plan
from referencia_greedy import resolver_greedy
from propuesta_hk import resolver_hk, TablaRecorridos

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos" / "originales"


# ---------------------------------------------------------------- A ---------
def caso_chico(limite):
    """Red mínima: N00 --10-- N05 --6-- N09, capacidad 5.
    P03 en N05: 2 cajas, prioridad 8, 4 min.  P06 en N09: 3 cajas, prioridad 13, 5 min."""
    datos = {
        "nodos": {"N00": {"tipo": "deposito"}, "N05": {"tipo": "centro"}, "N09": {"tipo": "centro"}},
        "conexiones": [{"id": "A", "origen": "N00", "destino": "N05", "tiempo": 10},
                       {"id": "B", "origen": "N05", "destino": "N09", "tiempo": 6}],
        "pedidos": {"P03": {"nodo": "N05", "cajas": 2, "prioridad": 8, "servicio": 4},
                    "P06": {"nodo": "N09", "cajas": 3, "prioridad": 13, "servicio": 5}},
    }
    esc = {"id": f"CHICO_{limite}", "deposito": "N00", "capacidad": 5, "limite": limite,
           "pedidos": ["P03", "P06"], "cerradas": set()}
    return datos, esc


def prueba_caso_chico():
    # Cuentas a mano:
    #   Solo P03:  viaje 10+10 = 20, servicio 4,  total 24, prioridad 8
    #   Solo P06:  viaje 16+16 = 32, servicio 5,  total 37, prioridad 13
    #   P03 y P06: viaje 16+16 = 32, servicio 9,  total 41, prioridad 21
    # Ranking de mochilas: {P03,P06} (21) > {P06} (13) > {P03} (8) > {} (0).
    # Límite 40 -> {P03,P06} no entra (41) -> {P06}.  Límite 41 -> ambos.
    # El recorrido con ambos pasa DOS veces por N05 (repite tramo) y descarga una vez.
    esperado = {40: (["P06"], 13, 32, 5, 37), 41: (["P03", "P06"], 21, 32, 9, 41)}
    for limite, (pedidos, prio, viaje, serv, total) in esperado.items():
        datos, esc = caso_chico(limite)
        inst = construir_instancia(datos, esc)
        for resolver in (resolver_hk, resolver_greedy):
            plan = resolver(inst)
            v = verificar_plan(datos, esc, plan["pedidos"], plan["recorrido"])
            assert v["factible"], (resolver.__name__, limite, v["errores"])
            obtenido = (plan["pedidos"], v["prioridad"], v["viaje"], v["servicio"], v["total"])
            assert obtenido == (pedidos, prio, viaje, serv, total), (resolver.__name__, limite, obtenido)
        print(f"OK  caso chico, límite {limite}: {pedidos}, prioridad {prio}, total {total}"
              f" — recorrido {'-'.join(plan['recorrido'])}")


# ---------------------------------------------------------------- B ---------
def prueba_tabla_contra_permutaciones():
    """Para cada subconjunto S, viaje[S] debe ser el mínimo sobre todas las
    permutaciones de S. Se prueba con 8 pedidos (2^8 subconjuntos, 109.600
    permutaciones en total) para que sea rápido."""
    datos = cargar_datos(DATOS)
    esc = dict(datos["escenarios"][0], pedidos=sorted(datos["pedidos"])[:8])
    inst = construir_instancia(datos, esc)
    tabla = TablaRecorridos(inst)
    for S in range(1 << tabla.n):
        elegidos = tabla.elegidos(S)
        minimo = min(tiempo_viaje_orden(inst, list(p)) for p in permutations(elegidos))
        assert tabla.viaje[S] == minimo, (elegidos, tabla.viaje[S], minimo)
        assert tiempo_viaje_orden(inst, tabla.orden(S)) == minimo, elegidos
        assert sorted(tabla.orden(S)) == list(elegidos)
    print(f"OK  Held–Karp = mínimo por permutaciones en los {1 << tabla.n} subconjuntos de 8 pedidos")


# ---------------------------------------------------------------- C ---------
def fuerza_bruta(inst):
    """Prueba recursivamente todas las secuencias de pedidos distintos que
    respetan capacidad y tiempo. Es otro método exacto, escrito aparte, para
    contrastar. Devuelve (prioridad, total) óptimos."""
    mejor = (0, 0)   # (prioridad, -total): plan vacío
    ids = inst["pedidos"]

    def explorar(orden, cajas, prio, serv):
        nonlocal mejor
        total = tiempo_viaje_orden(inst, orden) + serv
        if total > inst["limite"]:
            return   # ni este ni sus extensiones (que tardan más) son factibles
        mejor = max(mejor, (prio, -total))
        for p in ids:
            if p not in orden and cajas + inst["cajas"][p] <= inst["capacidad"]:
                explorar(orden + [p], cajas + inst["cajas"][p],
                         prio + inst["prioridad"][p], serv + inst["servicio"][p])

    explorar([], 0, 0, 0)
    return mejor[0], -mejor[1]


def prueba_fuerza_bruta():
    datos = cargar_datos(DATOS)
    tablas = {}
    for esc in datos["escenarios"]:
        inst = construir_instancia(datos, esc)
        fb = fuerza_bruta(inst)
        p_hk = resolver_hk(inst, tablas)
        p_gr = resolver_greedy(inst)
        v_hk = verificar_plan(datos, esc, p_hk["pedidos"], p_hk["recorrido"])
        v_gr = verificar_plan(datos, esc, p_gr["pedidos"], p_gr["recorrido"])
        assert v_hk["factible"] and v_gr["factible"]
        assert (v_hk["prioridad"], v_hk["total"]) == fb, (esc["id"], fb, v_hk)
        assert (v_gr["prioridad"], -v_gr["total"]) <= (fb[0], -fb[1])
        print(f"OK  fuerza bruta {esc['id']}: óptimo (prioridad, total) = {fb};"
              f" propuesta coincide; referencia = ({v_gr['prioridad']}, {v_gr['total']})")


# ---------------------------------------------------------------- D ---------
def prueba_reutilizar_tabla():
    datos = cargar_datos(DATOS)
    compartidas = {}
    for esc in datos["escenarios"]:
        inst = construir_instancia(datos, esc)
        assert resolver_hk(inst, compartidas)["orden"] == resolver_hk(inst)["orden"], esc["id"]
    assert len(compartidas) == 1, "los escenarios originales comparten red: una sola fase 1"
    print(f"OK  {len(datos['escenarios'])} escenarios resueltos con una única fase 1;"
          " mismo resultado que recalcularla")


# ---------------------------------------------------------------- E ---------
def prueba_planes_invalidos():
    datos = cargar_datos(DATOS)
    esc = {e["id"]: e for e in datos["escenarios"]}
    base, tiempo = esc["E_BASE"], esc["E_TIEMPO"]
    con_cierre = dict(base, id="E_BASE_SIN_C25", cerradas={"C25"})

    casos = [
        ("pasa capacidad (P01+P02+P05+P10 = 21 cajas > 18)", base,
         ["P01", "P02", "P05", "P10"], None),
        ("salto sin conexión N00->N09", base, ["P06"], ["N00", "N09", "N05", "N00"]),
        ("no regresa al depósito", base, ["P03"], ["N00", "N05"]),
        ("pedido cuyo centro no se visita", base, ["P06"], ["N00", "N05", "N00"]),
        ("pedido repetido", base, ["P03", "P03"], ["N00", "N05", "N00"]),
        ("usa una conexión cerrada (C25)", con_cierre, ["P03"], ["N00", "N05", "N00"]),
        ("pasa el límite de tiempo", tiempo, ["P02", "P08", "P10"], None),
    ]
    for nombre, e, pedidos, recorrido in casos:
        if recorrido is None:   # recorrido válido con caminos mínimos
            recorrido = expandir_recorrido(construir_instancia(datos, e), pedidos)
        v = verificar_plan(datos, e, pedidos, recorrido)
        assert not v["factible"], nombre
        if "tiempo" in nombre:   # que falle por la razón correcta
            assert any("Tiempo" in err for err in v["errores"]), v["errores"]
        print(f"OK  rechazado: {nombre} -> {v['errores'][0]}")


if __name__ == "__main__":
    assert validar_datos(cargar_datos(DATOS)) == []
    print("OK  validación de datos sin problemas")
    prueba_caso_chico()
    prueba_tabla_contra_permutaciones()
    prueba_fuerza_bruta()
    prueba_reutilizar_tabla()
    prueba_planes_invalidos()
    print("\nTodas las pruebas pasaron.")
