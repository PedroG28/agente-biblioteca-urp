"use client";

import { useCallback, useEffect, useState } from "react";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type Fuente = { fuente: string; seccion?: string; similitud?: number; bm25?: number };
export type Mensaje = {
  rol: "usuario" | "agente";
  texto: string;
  tools?: string[];
  fuentes?: Fuente[];
  materiales?: string[];
  latencia_ms?: number | null;
  error?: boolean;
};
export type Libro = {
  codigo_urp: string;
  isbn: string | null;
  titulo: string;
  autor: string;
  facultad_area: string;
  categoria: "libro" | "libro_exclusivo" | "tesis";
  ubicacion: string;
  stock_total: number;
  stock_disponible: number;
  solo_consulta_sala: number;
  disponible: boolean;
};
export type Metricas = {
  consultas: number;
  conversaciones: number;
  con_herramientas: number;
  latencia_mediana_ms: number | null;
  uso_herramientas: Record<string, number>;
  por_canal: Record<string, number>;
};
export type Conexion = { estado: "verificando" | "en_linea" | "sin_conexion"; modelo?: string };
export type EstadoAgente = "listo" | "pensando" | "respondio";

export async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API_URL}${ruta}`, init);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

const JSON_POST = (cuerpo: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
});

/** Estado del agente: conversación activa y métricas.
 *  La conversación vive solo en memoria: no hay historial ni login de usuario, así que al recargar
 *  o cerrar la página empieza una nueva y nadie más puede leerla desde el navegador. */
export function usePalma() {
  const [sesionId, setSesionId] = useState<string | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [cargando, setCargando] = useState(false);
  const [conexion, setConexion] = useState<Conexion>({ estado: "verificando" });
  const [metricas, setMetricas] = useState<Metricas | null>(null);

  const refrescar = useCallback(() => {
    pedir<Metricas>("/metricas").then(setMetricas).catch(() => {});
  }, []);

  // Al abrir la página: estado del servidor y métricas.
  useEffect(() => {
    refrescar();
    pedir<{ modelo: string }>("/health")
      .then((d) => setConexion({ estado: "en_linea", modelo: d.modelo }))
      .catch(() => setConexion({ estado: "sin_conexion" }));
  }, [refrescar]);

  const nueva = useCallback(() => {
    setSesionId(null);
    setMensajes([]);
  }, []);

  const enviar = useCallback(
    async (texto: string): Promise<Mensaje | null> => {
      texto = texto.trim();
      if (!texto || cargando) return null;
      let id = sesionId;
      if (!id) {
        id = crypto.randomUUID();
        setSesionId(id);
      }
      setMensajes((m) => [...m, { rol: "usuario", texto }]);
      setCargando(true);
      try {
        const d = await pedir<{
          respuesta: string;
          tools_usadas: string[];
          fuentes: Fuente[];
          materiales: string[];
          latencia_ms: number;
        }>("/chat", JSON_POST({ session_id: id, mensaje: texto }));
        const nuevo: Mensaje = {
          rol: "agente",
          texto: d.respuesta,
          tools: d.tools_usadas,
          fuentes: d.fuentes,
          materiales: d.materiales,
          latencia_ms: d.latencia_ms,
        };
        setMensajes((m) => [...m, nuevo]);
        setConexion((c) => ({ ...c, estado: "en_linea" }));
        refrescar();
        return nuevo;
      } catch (e) {
        setConexion((c) => ({ ...c, estado: "sin_conexion" }));
        setMensajes((m) => [
          ...m,
          {
            rol: "agente",
            error: true,
            texto: `No pude conectarme con el servidor del agente (${e instanceof Error ? e.message : "error"}). Verifica que el backend esté en ejecución e inténtalo de nuevo.`,
          },
        ]);
        return null;
      } finally {
        setCargando(false);
      }
    },
    [cargando, sesionId, refrescar],
  );

  const ultima = [...mensajes].reverse().find((m) => m.rol === "agente" && !m.error);
  const estado: EstadoAgente = cargando ? "pensando" : ultima ? "respondio" : "listo";

  return { mensajes, cargando, conexion, metricas, ultima, estado, enviar, nueva };
}

export type Palma = ReturnType<typeof usePalma>;

/** Secciones del portal que corresponden a cada sección de los documentos RAG. */
const SECCION_PORTAL: [RegExp, string][] = [
  [/HORARIOS|SALAS/, "espacios"],
  [/MULTA|SUSPENSION|DEUDAS|PERDIDA/, "multas"],
  [/TESIS|REPOSITORIO|CITAS/, "tesis"],
  [/EXCLUSIVOS/, "exclusivos"],
  [/PRESTAMO/, "prestamos"],
];

/** Secciones citadas, de la fuente más similar a la menos (la primera es a donde se lleva al usuario). */
export function seccionesCitadas(m?: Mensaje): Set<string> {
  const ids = new Set<string>();
  const fuentes = [...(m?.fuentes ?? [])].sort((a, b) => (b.similitud ?? 1) - (a.similitud ?? 1));
  for (const f of fuentes) {
    const hit = SECCION_PORTAL.find(([re]) => re.test(f.seccion ?? ""));
    if (hit) ids.add(hit[1]);
  }
  return ids;
}
