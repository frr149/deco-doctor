# Spike: reverse-engineer Deco M4R local API endpoints

- **Qué compruebo:** qué expone el panel web local del Deco M4R (lectura) para:
  control parental (perfiles/pausa/horarios cruzando `owner_id`), firmware vs
  último disponible, señal por nodo/backhaul, y config de seguridad
  (WPS/UPnP/gestión remota/port-forwarding/DNS).
- **Por qué:** decide qué checks de deco-doctor son construibles de verdad y
  cuáles quedan fuera de alcance; evita implementar contra endpoints que no existen.
- **Esto NO es producto.** Código desechable; al cerrar muere.

Abierto: 2026-12-06
