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
    ejemplo: "¿Cuántos libros puedo llevar a casa si soy de pregrado?",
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
    id: "calcular_multa",
    nombre: "Multas",
    detalle: "Monto y días de suspensión",
    ejemplo: "Devolví 2 libros con 5 días de retraso, ¿cuánto pago?",
  },
  {
    id: "recomendar_libros",
    nombre: "Recomendaciones",
    detalle: "Por tema, autor o facultad",
    ejemplo: "Recomiéndame libros de inteligencia artificial",
  },
  {
    id: "enviar_correo_biblioteca",
    nombre: "Reservas",
    detalle: "Correo con tu confirmación",
    ejemplo: "Quiero reservar Hands-On Machine Learning, envíalo a biblioteca.urp@ejemplo.edu",
  },
];

export const nombreHerramienta = (id: string) => HERRAMIENTAS.find((h) => h.id === id)?.nombre ?? id;

const TRAZOS: Record<string, string> = {
  buscar_contexto_urp: "M12 6.5C10.5 5 8 4.5 4 4.5v13c4 0 6.5.5 8 2 1.5-1.5 4-2 8-2v-13c-4 0-6.5.5-8 2ZM12 6.5v13",
  consultar_disponibilidad_local:
    "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3ZM4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  consultar_open_library:
    "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z",
  calcular_multa: "M6 3h12v18l-3-2-3 2-3-2-3 2V3ZM9 8h6M9 12h6M9 16h3",
  recomendar_libros:
    "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3ZM19 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8Z",
  enviar_correo_biblioteca: "M3.5 6h17v12h-17zM3.5 7l8.5 6 8.5-6",
  enviar: "M5 12h14M13 6l6 6-6 6",
  nuevo: "M12 5v14M5 12h14",
  cerrar: "M6 6l12 12M18 6 6 18",
  borrar: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
  portal: "M4 5h16v14H4zM4 9h16M9 9v10",
  reloj: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 7v5l3 2",
  buscar: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM20 20l-4-4",
};

export function Icono({ id, className = "size-5" }: { id: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"
      strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={TRAZOS[id] ?? TRAZOS.recomendar_libros} />
    </svg>
  );
}
