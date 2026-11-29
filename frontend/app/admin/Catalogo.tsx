"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Icono } from "../components/herramientas";
import type { Libro } from "../lib/palma";

type Disponibilidad = "todos" | "disponibles" | "agotados" | "sala";
const FILTROS: { id: Disponibilidad; texto: string }[] = [
  { id: "todos", texto: "Todos" },
  { id: "disponibles", texto: "Con ejemplares" },
  { id: "agotados", texto: "Agotados" },
  { id: "sala", texto: "Solo en sala" },
];
const POR_AREA = 10; // cuántos se ven por grupo antes de "Ver más"

type Tipo = "todos" | Libro["categoria"];
const TIPOS: { id: Tipo; nombre: string; detalle: string; icono: string }[] = [
  { id: "todos", nombre: "Todo", detalle: "La colección completa", icono: "consultar_disponibilidad_local" },
  { id: "libro", nombre: "Libros", detalle: "Préstamo a domicilio o en sala", icono: "buscar_contexto_urp" },
  { id: "tesis", nombre: "Tesis", detalle: "Sustentadas en la URP · solo en sala", icono: "recomendar_libros" },
  { id: "libro_exclusivo", nombre: "Exclusivos URP", detalle: "Colecciones especiales · lectura interna", icono: "candado" },
];
const SELLO: Record<Libro["categoria"], { texto: string; clase: string }> = {
  libro: { texto: "Libro", clase: "bg-tenue/10 text-tenue" },
  tesis: { texto: "Tesis", clase: "bg-[#2f3d5c]/12 text-[#2f3d5c] dark:bg-[#9fb3dd]/15 dark:text-[#b9c8ea]" },
  libro_exclusivo: { texto: "Exclusivo URP", clase: "bg-laton/15 text-[#7a5a22] dark:text-laton-claro" },
};
// Los exclusivos se agrupan por colección (la sala donde están), no por área.
const COLECCION: Record<string, string> = {
  "Rada Jordan": "Colección Rada Jordán", "Miró Quesada": "Colección Miró Quesada",
  "Ugarte Chamorro": "Colección Ugarte Chamorro", "Sala de Colecciones Exclusivas URP": "Fondo Editorial URP",
};

// Las áreas de los 12 registros del notebook usan nombres de facultad; se agrupan con las salas reales.
const AGRUPAR: Record<string, string> = {
  "Ingeniería Informática": "Ingeniería", "Ingeniería Industrial": "Ingeniería", "Ingeniería Civil": "Ingeniería",
  "Arquitectura y Urbanismo": "Arquitectura", "Instituto Ricardo Palma": "Humanidades y Lenguas Modernas",
};
const areaDe = (l: Libro) => AGRUPAR[l.facultad_area] ?? l.facultad_area;
const coleccionDe = (l: Libro) => { const sala = l.ubicacion.split(" · ")[0]; return COLECCION[sala] ?? sala; };
const normalizar = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const cumple = (l: Libro, d: Disponibilidad) =>
  d === "todos" || (d === "disponibles" ? l.stock_disponible > 0 : d === "agotados" ? l.stock_disponible === 0 : l.solo_consulta_sala === 1);

type EstadoCatalogo = { en_curso: boolean; error: string | null; ultima: string | null; cada_horas: number };
type Pedir = <T>(ruta: string, init?: RequestInit) => Promise<T | null>;

const haceCuanto = (iso: string) => {
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return "hace un momento";
  if (min < 60) return `hace ${min} min`;
  if (min < 1440) return `hace ${Math.round(min / 60)} h`;
  const dias = Math.round(min / 1440);
  return `hace ${dias} ${dias === 1 ? "día" : "días"}`;
};

/** Cuándo se importó el catálogo de AbsysNet y botón para volver a importarlo ahora. */
function Actualizacion({ pedir, onActualizado }: { pedir: Pedir; onActualizado: () => void }) {
  const [est, setEst] = useState<EstadoCatalogo | null>(null);
  const consultar = useCallback(() => pedir<EstadoCatalogo>("/admin/catalogo/estado").then((e) => e && setEst(e)), [pedir]);

  useEffect(() => { consultar(); }, [consultar]);

  // Mientras importa, consulta cada 5 s; al terminar recarga el catálogo.
  useEffect(() => {
    if (!est?.en_curso) return;
    const t = setInterval(async () => {
      const e = await pedir<EstadoCatalogo>("/admin/catalogo/estado");
      if (!e) return;
      setEst(e);
      if (!e.en_curso) onActualizado();
    }, 5000);
    return () => clearInterval(t);
  }, [est?.en_curso, pedir, onActualizado]);

  async function actualizar() {
    const e = await pedir<EstadoCatalogo>("/admin/catalogo/actualizar", { method: "POST" });
    if (e) setEst({ ...e, en_curso: true });
  }

  if (!est) return null;
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <p className={est.error ? "text-red-700 dark:text-red-300" : "text-tenue"}>
        {est.en_curso ? <span className="brillo-texto">Actualizando desde el catálogo de la URP… tarda unos minutos</span>
          : est.error ? "La última actualización falló; se mantiene el catálogo anterior."
          : est.ultima ? `Disponibilidad actualizada ${haceCuanto(est.ultima)}${est.cada_horas > 0 ? ` · se renueva cada ${est.cada_horas} h` : ""}`
          : "Aún no se importó el catálogo de la URP."}
      </p>
      <button onClick={actualizar} disabled={est.en_curso}
        className="rounded-full border border-borde px-3 py-1.5 text-tinta transition hover:border-verde disabled:opacity-50">
        Actualizar ahora
      </button>
    </div>
  );
}

export default function Catalogo({ libros, pedir, onActualizado }: { libros: Libro[] | null; pedir: Pedir; onActualizado: () => void }) {
  const [busqueda, setBusqueda] = useState("");
  const [tipo, setTipo] = useState<Tipo>("todos");
  const [area, setArea] = useState("todas");
  const [disp, setDisp] = useState<Disponibilidad>("todos");
  const [abiertas, setAbiertas] = useState<Set<string>>(new Set());

  const grupoDe = useMemo(() => (tipo === "libro_exclusivo" ? coleccionDe : areaDe), [tipo]);
  const delTipo = useMemo(() => (libros ?? []).filter((l) => tipo === "todos" || l.categoria === tipo), [libros, tipo]);
  // Grupos (áreas o colecciones) ordenados del más grande al más chico.
  const areas = useMemo(() => {
    const cuenta = new Map<string, number>();
    for (const l of delTipo) cuenta.set(grupoDe(l), (cuenta.get(grupoDe(l)) ?? 0) + 1);
    return [...cuenta].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [delTipo, grupoDe]);

  if (!libros) return <p className="brillo-texto p-8 text-center text-sm">Cargando catálogo…</p>;

  const q = normalizar(busqueda.trim());
  const visibles = delTipo
    .filter((l) => area === "todas" || grupoDe(l) === area)
    .filter((l) => cumple(l, disp))
    .filter((l) => !q || normalizar(`${l.titulo} ${l.autor} ${l.codigo_urp}`).includes(q));
  const grupos = areas
    .map(([a]) => [a, visibles.filter((l) => grupoDe(l) === a).sort((x, y) => x.titulo.localeCompare(y.titulo))] as const)
    .filter(([, ls]) => ls.length > 0);
  const agotados = libros.filter((l) => l.stock_disponible === 0).length;
  const buscando = q !== "" || disp !== "todos";
  const cuenta = (t: Tipo) => (t === "todos" ? libros.length : libros.filter((l) => l.categoria === t).length);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-tinta">Catálogo</h1>
        <p className="mt-1 text-[15px] text-tenue">
          {libros.length} materiales: {cuenta("libro")} libros, {cuenta("tesis")} tesis y {cuenta("libro_exclusivo")} exclusivos URP ·{" "}
          {agotados === 0 ? "todos tienen ejemplares disponibles" : `${agotados} sin ejemplares disponibles`}
        </p>
        <div className="mt-3"><Actualizacion pedir={pedir} onActualizado={onActualizado} /></div>
      </div>

      {/* Tipo de material */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" role="group" aria-label="Tipo de material">
        {TIPOS.map((t) => (
          <button key={t.id} onClick={() => { setTipo(t.id); setArea("todas"); }} aria-pressed={tipo === t.id}
            className={`flex items-start gap-3 rounded-2xl border p-4 text-left transition duration-300 hover:-translate-y-0.5 ${tipo === t.id ? "border-verde bg-verde text-white shadow-[0_12px_28px_-16px_rgb(15_58_37/0.9)]" : "border-borde bg-superficie hover:border-verde/60"}`}>
            <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${tipo === t.id ? "bg-white/15" : "bg-verde/10 text-verde"}`}>
              <Icono id={t.icono} className="size-5" />
            </span>
            <span className="min-w-0">
              <span className="flex items-baseline gap-2">
                <span className="font-medium">{t.nombre}</span>
                <span className={`font-display text-2xl leading-none ${tipo === t.id ? "text-white" : "text-tinta"}`}>{cuenta(t.id)}</span>
              </span>
              <span className={`mt-0.5 block text-xs leading-snug ${tipo === t.id ? "text-white/80" : "text-tenue"}`}>{t.detalle}</span>
            </span>
          </button>
        ))}
      </div>

      {/* Buscar y filtrar */}
      <div className="space-y-3 rounded-3xl border border-borde bg-superficie p-4 sm:p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <label className="flex flex-1 items-center gap-2 rounded-xl border border-borde bg-papel px-3 focus-within:border-verde">
            <Icono id="buscar" className="size-4 shrink-0 text-tenue" />
            <input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Busca por título, autor o código"
              aria-label="Buscar en el catálogo" className="min-w-0 flex-1 bg-transparent py-2.5 text-sm text-tinta outline-none placeholder:text-tenue" />
          </label>
          <div className="flex flex-wrap gap-1 text-sm" role="group" aria-label="Disponibilidad">
            {FILTROS.map((f) => (
              <button key={f.id} onClick={() => setDisp(f.id)} aria-pressed={disp === f.id}
                className={`rounded-full px-3 py-1.5 transition ${disp === f.id ? "bg-tinta text-papel" : "text-tenue hover:text-tinta"}`}>
                {f.texto}
              </button>
            ))}
          </div>
        </div>
        <div className="-mx-1 flex gap-1.5 overflow-x-auto px-1 pb-1" role="group" aria-label="Área">
          {[["todas", delTipo.length] as const, ...areas].map(([a, n]) => (
            <button key={a} onClick={() => setArea(a)} aria-pressed={area === a}
              className={`shrink-0 rounded-full border px-3 py-1.5 text-sm transition ${area === a ? "border-verde bg-verde text-white" : "border-borde text-tinta hover:border-verde/60"}`}>
              {a === "todas" ? (tipo === "libro_exclusivo" ? "Todas las colecciones" : "Todas las áreas") : a} <span className={`ml-1 font-mono text-xs ${area === a ? "text-white/75" : "text-tenue"}`}>{n}</span>
            </button>
          ))}
        </div>
      </div>

      {grupos.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-borde px-6 py-14 text-center">
          <p className="font-display text-2xl text-tinta">No encontramos nada</p>
          <p className="mt-2 text-sm text-tenue">Prueba con otra palabra o quita los filtros.</p>
        </div>
      ) : (
        grupos.map(([a, ls]) => {
          const completo = buscando || area !== "todas" || abiertas.has(a);
          const mostrar = completo ? ls : ls.slice(0, POR_AREA);
          const conEjemplares = ls.filter((l) => l.stock_disponible > 0).length;
          return (
            <section key={`${tipo}|${area}|${disp}|${a}`} aria-labelledby={`area-${a}`} className="aparecer">
              <div className="mb-3 flex items-baseline justify-between gap-3 border-b border-borde pb-2">
                <h2 id={`area-${a}`} className="font-display text-2xl text-tinta">{a}</h2>
                <p className="text-sm text-tenue">{ls.length} {ls.length === 1 ? "material" : "materiales"} · {conEjemplares} con ejemplares</p>
              </div>
              <ul className="divide-y divide-borde overflow-hidden rounded-2xl border border-borde bg-superficie">
                {mostrar.map((l, i) => <Ficha key={l.codigo_urp} l={l} i={i} />)}
              </ul>
              {ls.length > mostrar.length && (
                <button onClick={() => setAbiertas((s) => new Set(s).add(a))}
                  className="mt-3 text-sm font-medium text-verde underline-offset-4 hover:underline">
                  Ver los {ls.length - mostrar.length} restantes de {a}
                </button>
              )}
            </section>
          );
        })
      )}
    </div>
  );
}

// Icono por tipo de material (reemplaza la portada: muchas no tienen foto).
const ICONO_TIPO: Record<Libro["categoria"], string> = {
  libro: "buscar_contexto_urp", tesis: "recomendar_libros", libro_exclusivo: "candado",
};
const TONO_TIPO: Record<Libro["categoria"], string> = {
  libro: "bg-verde/10 text-verde",
  tesis: "bg-[#2f3d5c]/12 text-[#2f3d5c] dark:bg-[#9fb3dd]/15 dark:text-[#b9c8ea]",
  libro_exclusivo: "bg-laton/15 text-[#7a5a22] dark:text-laton-claro",
};

function Ficha({ l, i }: { l: Libro; i: number }) {
  const agotado = l.stock_disponible === 0;
  return (
    <li className="aparecer group flex items-center gap-3 px-4 py-2.5 transition-colors hover:bg-papel"
      style={{ animationDelay: `${Math.min(i, 12) * 35}ms` }}>
      <span className={`grid size-8 shrink-0 place-items-center rounded-lg transition-transform duration-300 group-hover:scale-110 ${TONO_TIPO[l.categoria]}`}
        title={SELLO[l.categoria].texto}>
        <Icono id={ICONO_TIPO[l.categoria]} className="size-4" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-tinta">{l.titulo}</p>
        <p className="truncate text-xs text-tenue">
          {l.autor} · {l.ubicacion} · <span className="font-mono">{l.codigo_urp}</span>
        </p>
      </div>
      <span className={`hidden shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium sm:inline ${SELLO[l.categoria].clase}`}>
        {SELLO[l.categoria].texto}
      </span>
      <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${agotado ? "bg-red-500/10 text-red-700 dark:text-red-300" : "bg-verde/12 text-verde"}`}>
        {agotado ? "Agotado" : l.stock_disponible === l.stock_total ? `${l.stock_disponible} disp.` : `${l.stock_disponible}/${l.stock_total} disp.`}
      </span>
    </li>
  );
}
