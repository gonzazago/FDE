# 05 limite de pasos

- thread_id: `demo-05_limite_de_pasos-c77115`
- modelo: `claude-sonnet-5-5` · máximo de pasos: 2

**Usuario:** Consultá los pedidos 1042, 1043 y 1050 y decime cuál se entrega primero

**Traza de pasos**

```
paso 1: decidir -> consultar_pedido({"pedido_id": 1042}), consultar_pedido({"pedido_id": 1043}), consultar_pedido({"pedido_id": 1050})
consultar_pedido -> {"id": 1042, "estado": "en preparación", "fecha_entrega": "2026-11-10", "total": 185400.0, "cliente_id": 12, "cliente": "Almacén Don Pepe", 
consultar_pedido -> {"id": 1043, "estado": "despachado", "fecha_entrega": "2026-11-06", "total": 92300.0, "cliente_id": 12, "cliente": "Almacén Don Pepe", "enco
consultar_pedido -> {"id": 1050, "estado": "entregado", "fecha_entrega": "2026-10-28", "total": 40150.0, "cliente_id": 27, "cliente": "Kiosco La Esquina", "enco
paso 2: decidir -> responder
responder -> fin
```

**Agente:** Esto es lo que figura en el sistema:

| Pedido | Estado | Entrega | Cliente |
|---|---|---|---|
| 1050 | Entregado | 28/10/2026 | Kiosco La Esquina |
| 1043 | Despachado | 06/11/2026 | Almacén Don Pepe |
| 1042 | En preparación | 10/11/2026 | Almacén Don Pepe |

El primero en la fecha es el **1050** (28/10), pero ese ya se entregó. De los que siguen pendientes, el que se entrega primero es el **1043**, el 06/11. Después viene el 1042, el 10/11.
