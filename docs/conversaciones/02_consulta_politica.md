# 02 consulta politica

- thread_id: `demo-02_consulta_politica-c0facf`
- modelo: `claude-sonnet-5-5` · máximo de pasos: 4

**Usuario:** ¿Cuál es la política de devoluciones?

**Traza de pasos**

```
paso 1: decidir -> buscar_documentos({"consulta": "política de devoluciones"})
buscar_documentos -> {"consulta": "política de devoluciones", "resultados": [{"fuente": "devoluciones", "texto": "Los clientes mayoristas pueden devolver mercade
paso 2: decidir -> responder
responder -> fin
```

**Agente:** Esta es la política de devoluciones:

- **Plazo:** los clientes mayoristas pueden devolver mercadería hasta 10 días corridos después de la entrega.
- **Refrigerados:** no se aceptan devoluciones, salvo que lleguen con la cadena de frío rota.
- **Gestión:** el trámite se hace desde el área comercial. La plata se acredita como nota de crédito en la cuenta del cliente.
