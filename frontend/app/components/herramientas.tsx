// Las 6 tools del backend (tools.py) con su presentación en la interfaz.
export type Herramienta = {
  id: string;
  nombre: string;
  detalle: string;
  ejemplo: string;
};

export const HERRAMIENTAS: Herramienta[] = [
  {
    id: "buscar_contexto_urp",
    nombre: "Reglamentos",
    detalle: "RAG sobre 6 documentos",
    ejemplo: "¿Cuántos libros puedo llevar a casa y por cuántos días?",
  },
  {
    id: "consultar_disponibilidad_local",
    nombre: "Catálogo URP",
    detalle: "Stock y ubicación en tiempo real",
    ejemplo: "¿Está disponible Hands-On Machine Learning?",
  },
  {
    id: "consultar_open_library",
    nombre: "Open Library",
    detalle: "Metadatos por ISBN o autor",
    ejemplo: "Busca el ISBN 9780134685991 en Open Library y dime si lo tienen",
  },
  {
    id: "calcular_sancion",
    nombre: "Sanciones",
    detalle: "Días de suspensión por retraso",
    ejemplo: "Devolví un libro con 5 días de retraso, ¿qué sanción tengo?",
  },
  {
    id: "recomendar_libros",
    nombre: "Recomendaciones",
    detalle: "Por tema, autor o facultad",
    ejemplo: "Recomiéndame libros de inteligencia artificial",
  },
  {
    id: "enviar_correo_biblioteca",
    nombre: "Avisos",
    detalle: "Correo cuando haya ejemplares",
    ejemplo: "Avísame por correo cuando haya Hands-On Machine Learning",
  },
  {
    id: "reservar",
    nombre: "Reservas",
    detalle: "Libros y espacios por horario",
    ejemplo: "Quiero reservar un módulo de lectura para estudiar",
  },
];

// Tools sin tarjeta propia en la lista (se muestran con el nombre de su grupo).
const ALIAS: Record<string, string> = { ver_horarios_reserva: "Horarios" };
export const nombreHerramienta = (id: string) => ALIAS[id] ?? HERRAMIENTAS.find((h) => h.id === id)?.nombre ?? id;

const TRAZOS: Record<string, string> = {
  buscar_contexto_urp: "M12 6.5C10.5 5 8 4.5 4 4.5v13c4 0 6.5.5 8 2 1.5-1.5 4-2 8-2v-13c-4 0-6.5.5-8 2ZM12 6.5v13",
  consultar_disponibilidad_local:
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3ZM4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  consultar_open_library:
    "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z",
  calcular_sancion: "M6 3h12v18l-3-2-3 2-3-2-3 2V3ZM9 8h6M9 12h6M9 16h3",
  recomendar_libros:
    "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3ZM19 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8Z",
  enviar_correo_biblioteca: "M3.5 6h17v12h-17zM3.5 7l8.5 6 8.5-6",
  enviar: "M5 12h14M13 6l6 6-6 6",
  nuevo: "M12 5v14M5 12h14",
  cerrar: "M6 6l12 12M18 6 6 18",
  borrar: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
  portal: "M4 5h16v14H4zM4 9h16M9 9v10",
  reservar: "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5M8 14h3v3H8z",
  ver_horarios_reserva: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  reloj: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  buscar: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM20 20l-4-4",
  candado: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 14.5v2",
  usuario: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4.5 20c1.2-3.5 4-5 7.5-5s6.3 1.5 7.5 5",
  ojo: "M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12ZM12 14.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  salir: "M14 4h5v16h-5M10 8l-4 4 4 4M6 12h10",
};

export function Icono({ id, className = "size-5" }: { id: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"
      strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={TRAZOS[id] ?? TRAZOS.recomendar_libros} />
    </svg>
  );
}
