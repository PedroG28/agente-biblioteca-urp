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
export type SesionResumen = { id: string; canal: string; titulo: string; actualizada: string; turnos: number };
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

type MensajeGuardado = Omit<Mensaje, "error"> & { estado: string };

// localStorage puede fallar (modo privado, almacenamiento bloqueado): la app sigue funcionando sin él.
const leer = (k: string) => {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
};
const escribir = (k: string, v: string | null) => {
  try {
    if (v === null) localStorage.removeItem(k);
    else localStorage.setItem(k, v);
  } catch {}
};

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

/** Estado del agente: conversación activa, historial guardado y métricas. */
export function usePalma() {
  const [cliente, setCliente] = useState<string | null>(null);
  const [sesionId, setSesionId] = useState<string | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const [cargando, setCargando] = useState(false);
  const [conexion, setConexion] = useState<Conexion>({ estado: "verificando" });
  const [sesiones, setSesiones] = useState<SesionResumen[]>([]);
  const [metricas, setMetricas] = useState<Metricas | null>(null);

  const refrescar = useCallback((c: string | null) => {
    if (c)
      pedir<SesionResumen[]>(`/sesiones?cliente=${encodeURIComponent(c)}`).then(setSesiones).catch(() => {});
    pedir<Metricas>("/metricas").then(setMetricas).catch(() => {});
  }, []);

  const cargarSesion = useCallback(async (id: string) => {
    try {
      const d = await pedir<{ mensajes: MensajeGuardado[] }>(`/sesiones/${encodeURIComponent(id)}`);
      setMensajes(d.mensajes.map(({ estado, ...m }) => ({ ...m, error: m.rol === "agente" && estado !== "ok" })));
    } catch {
      setMensajes([]);
    }
  }, []);

  // Al abrir la página: id anónimo del navegador, última conversación y estado del servidor.
  useEffect(() => {
    let c = leer("palma-cliente");
    if (!c) {
      c = crypto.randomUUID();
      escribir("palma-cliente", c);
    }
    const ultima = leer("palma-sesion");
    Promise.resolve().then(() => {
      setCliente(c);
      if (ultima) {
        setSesionId(ultima);
        cargarSesion(ultima);
      }
      refrescar(c);
    });
    pedir<{ modelo: string }>("/health")
      .then((d) => setConexion({ estado: "en_linea", modelo: d.modelo }))
      .catch(() => setConexion({ estado: "sin_conexion" }));
  }, [cargarSesion, refrescar]);

  const abrir = useCallback(
    (id: string) => {
      setSesionId(id);
      escribir("palma-sesion", id);
      cargarSesion(id);
    },
    [cargarSesion],
  );

  const nueva = useCallback(() => {
    setSesionId(null);
    escribir("palma-sesion", null);
    setMensajes([]);
  }, []);

  const borrar = useCallback(
    async (id: string) => {
      await fetch(`${API_URL}/sesiones/${encodeURIComponent(id)}`, { method: "DELETE" }).catch(() => {});
      if (id === sesionId) nueva();
      refrescar(cliente);
    },
    [sesionId, cliente, nueva, refrescar],
  );

  const enviar = useCallback(
    async (texto: string): Promise<Mensaje | null> => {
      texto = texto.trim();
      if (!texto || cargando) return null;
      let id = sesionId;
      if (!id) {
        id = crypto.randomUUID();
        setSesionId(id);
        escribir("palma-sesion", id);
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
        }>("/chat", JSON_POST({ session_id: id, mensaje: texto, cliente }));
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
        refrescar(cliente);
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
    [cargando, sesionId, cliente, refrescar],
  );

  const ultima = [...mensajes].reverse().find((m) => m.rol === "agente" && !m.error);
  const estado: EstadoAgente = cargando ? "pensando" : ultima ? "respondio" : "listo";

  return { sesionId, mensajes, cargando, conexion, sesiones, metricas, ultima, estado, enviar, nueva, abrir, borrar };
}

export type Palma = ReturnType<typeof usePalma>;

/** Secciones del portal que corresponden a cada sección de los documentos RAG. */
const SECCION_PORTAL: [RegExp, string][] = [
  [/HORARIOS|FAQ_HORARIOS/, "espacios"],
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
