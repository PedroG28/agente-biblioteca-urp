"use client";

import Image from "next/image";
import { useMemo, useState } from "react";
import type { Libro } from "../lib/palma";

const CATEGORIAS = [
  { id: "todos", nombre: "Toda la colección" },
  { id: "libro", nombre: "Libros" },
  { id: "libro_exclusivo", nombre: "Exclusivos URP" },
  { id: "tesis", nombre: "Tesis" },
];

// Tonos de tela para portadas generadas, según la facultad.
const TELAS = ["#5b2a2a", "#2f3d5c", "#4a3b22", "#2d4a3e", "#55334f", "#3b4a2a"];
const tela = (texto: string) => TELAS[[...texto].reduce((a, c) => a + c.charCodeAt(0), 0) % TELAS.length];
// ISBN de los registros originales que en Open Library corresponden a otro libro (portada equivocada).
const ISBN_SIN_PORTADA = new Set(["9788425228667"]);
const POR_TANDA = 20; // la estantería muestra de 20 en 20 (hay cientos de materiales)
const normalizar = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// Sello de la portada de un exclusivo: la colección especial donde está (los del notebook son del Fondo Editorial).
const coleccion = (l: Libro) => {
  const sala = l.ubicacion.toUpperCase();
  if (sala.includes("RADA")) return "Colección Rada Jordán";
  if (sala.includes("QUESADA")) return "Colección Miró Quesada";
  if (sala.includes("UGARTE")) return "Colección Ugarte Chamorro";
  return "Fondo Editorial URP";
};

/** Portada real (Open Library) o, si no existe, una portada diseñada según el tipo de material. */
export function Portada({ libro: l }: { libro: Libro }) {
  const [sinPortada, setSinPortada] = useState(!l.isbn || ISBN_SIN_PORTADA.has(l.isbn));

  if (!sinPortada)
    return (
      <Image src={`https://covers.openlibrary.org/b/isbn/${l.isbn}-M.jpg?default=false`} alt={`Portada de ${l.titulo}`}
        fill unoptimized sizes="180px" className="object-cover" onError={() => setSinPortada(true)}
        onLoad={(e) => e.currentTarget.naturalWidth < 10 && setSinPortada(true)} />
    );

  if (l.categoria === "tesis")
    return (
      <div className="tela flex h-full flex-col items-center justify-between bg-[#1b2230] p-3 text-center text-[#d4b57a]">
        <p className="text-[8px] uppercase tracking-[0.18em]">Universidad Ricardo Palma</p>
        <div>
          <p className="font-display text-lg italic">Tesis</p>
          <p className="mt-1 line-clamp-4 text-[10px] leading-snug">{l.titulo}</p>
        </div>
        <p className="text-[9px]">{l.autor}</p>
      </div>
    );

  if (l.categoria === "libro_exclusivo")
    return (
      <div className="tela flex h-full flex-col items-center justify-between bg-[#1d5a3a] p-3 text-center text-[#e2c98f]">
        <div className="absolute inset-1.5 rounded-[2px] border border-[#e2c98f]/50" aria-hidden="true" />
        <Image src="/urp-sello-blanco.png" alt="" width={150} height={148} className="mt-1 size-9 opacity-80" />
        <p className="font-display text-[15px] leading-tight">{l.titulo}</p>
        <p className="text-[8px] uppercase tracking-[0.16em]">{coleccion(l)}</p>
      </div>
    );

  return (
    <div className="tela flex h-full flex-col justify-between p-3 text-[#f1e6cf]" style={{ background: tela(l.facultad_area) }}>
      <p className="font-display text-base leading-tight">{l.titulo}</p>
      <p className="text-[9px] uppercase tracking-wider opacity-80">{l.autor}</p>
    </div>
  );
}

type Props = {
  libros: Libro[] | null;
  error: boolean;
  encontrados: Set<string>;
  onPreguntar: (texto: string) => void;
  ocupado: boolean;
};

export default function Estanteria({ libros, error, encontrados, onPreguntar, ocupado }: Props) {
  const [categoria, setCategoria] = useState("todos");
  const [busqueda, setBusqueda] = useState("");
  const [soloPalma, setSoloPalma] = useState(true);
  const [cuantos, setCuantos] = useState(POR_TANDA);
  const filtrarPalma = soloPalma && encontrados.size > 0;

  const visibles = useMemo(() => {
    const q = normalizar(busqueda.trim());
    return (libros ?? [])
      .filter((l) => !filtrarPalma || encontrados.has(l.codigo_urp))
      .filter((l) => categoria === "todos" || l.categoria === categoria)
      .filter((l) => !q || normalizar(`${l.titulo} ${l.autor} ${l.facultad_area} ${l.codigo_urp}`).includes(q))
      .sort((a, b) => Number(encontrados.has(b.codigo_urp)) - Number(encontrados.has(a.codigo_urp)));
  }, [libros, categoria, busqueda, encontrados, filtrarPalma]);

  return (
    <section id="catalogo" className="estanteria scroll-mt-4 text-[#efe6d2]">
      <div className="mx-auto max-w-6xl px-5 py-20 lg:px-10">
        <div className="grid gap-8 lg:grid-cols-[1fr_auto] lg:items-end">
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.24em] text-laton">III · La colección</p>
            <h2 className="mt-3 font-display text-5xl leading-none sm:text-6xl">La estantería</h2>
            <p className="mt-4 max-w-xl text-[#efe6d2]/70">
              {libros
                ? `${libros.length} materiales con su stock en tiempo real. Toca un libro y Palma te dice si puedes llevártelo.`
                : error ? "No se pudo cargar el catálogo. Verifica que el backend esté en ejecución." : "Abriendo la estantería…"}
            </p>
          </div>
          <label className="flex items-center gap-2 border-b border-[#efe6d2]/30 pb-2 focus-within:border-laton">
            <span className="sr-only">Buscar en la estantería</span>
            <input value={busqueda} onChange={(e) => { setBusqueda(e.target.value); setCuantos(POR_TANDA); }} placeholder="Buscar título o autor…"
              className="w-60 bg-transparent font-display text-xl text-[#efe6d2] outline-none placeholder:text-[#efe6d2]/40" />
          </label>
        </div>

        <div className="mt-10 flex gap-x-6 overflow-x-auto whitespace-nowrap border-b border-[#efe6d2]/15" role="group" aria-label="Filtrar por tipo de material">
          {CATEGORIAS.map((c) => (
            <button key={c.id} onClick={() => { setCategoria(c.id); setCuantos(POR_TANDA); }} aria-pressed={categoria === c.id}
              className={`-mb-px border-b-2 pb-3 text-sm transition ${categoria === c.id ? "border-laton text-[#efe6d2]" : "border-transparent text-[#efe6d2]/55 hover:text-[#efe6d2]"}`}>
              {c.nombre}
              {libros && <span className="ml-1.5 font-mono text-[11px] opacity-60">{c.id === "todos" ? libros.length : libros.filter((l) => l.categoria === c.id).length}</span>}
            </button>
          ))}
        </div>

        {encontrados.size > 0 && (
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 rounded-full border border-laton/50 bg-laton/10 py-2 pl-2 pr-5">
            <p className="flex items-center gap-3 text-sm">
              <span className="nucleo grid size-8 place-items-center rounded-full">
                <Image src="/urp-sello-blanco.png" alt="" width={150} height={148} className="size-6" />
              </span>
              Palma sacó <strong className="font-semibold text-laton">{encontrados.size} {encontrados.size === 1 ? "material" : "materiales"}</strong> de la estantería para ti
            </p>
            <button onClick={() => setSoloPalma((v) => !v)} className="text-sm text-laton hover:underline">
              {soloPalma ? "Ver toda la colección" : "Ver solo lo que encontró Palma"}
            </button>
          </div>
        )}

        <ul className="mt-10 grid grid-cols-2 gap-y-14 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
          {visibles.slice(0, cuantos).map((l) => {
            const destacado = encontrados.has(l.codigo_urp);
            return (
              <li key={l.codigo_urp} className="repisa group relative px-3 sm:px-4">
                <button onClick={() => onPreguntar(`¿Está disponible "${l.titulo}" (${l.codigo_urp})? ¿Dónde lo encuentro?`)}
                  disabled={ocupado} className="block w-full text-left disabled:cursor-wait"
                  aria-label={`${l.titulo}, de ${l.autor}. ${l.disponible ? `${l.stock_disponible} disponibles` : "Agotado"}. Preguntar a Palma`}>
                  {destacado && (
                    <span className="absolute -top-6 left-1/2 z-10 -translate-x-1/2 whitespace-nowrap rounded-full bg-laton px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#1a1408]">
                      Palma lo encontró
                    </span>
                  )}
                  <span className={`libro relative block aspect-[2/3] overflow-hidden rounded-[3px] bg-[#2a2a24] ${destacado ? "libro-destacado" : ""}`}>
                    <Portada libro={l} />
                  </span>
                  <span className="tabla relative -mx-3 block h-3 sm:-mx-4" aria-hidden="true" />
                  <span className="relative mt-4 block">
                    <span className="line-clamp-2 font-display text-lg leading-tight">{l.titulo}</span>
                    <span className="mt-1 block truncate text-xs text-[#efe6d2]/60">{l.autor}</span>
                    <span className={`mt-2 flex items-center gap-1.5 text-[11px] ${l.disponible ? "text-[#9ad9b1]" : "text-[#e5b877]"}`}>
                      <span className={`size-1.5 rounded-full ${l.disponible ? "bg-[#5fd08f]" : "bg-[#e5a54a]"}`} />
                      {l.disponible ? `${l.stock_disponible} de ${l.stock_total} ${l.stock_disponible === 1 ? "disponible" : "disponibles"}` : "Agotado por ahora"}
                      {l.solo_consulta_sala === 1 && <span className="text-[#efe6d2]/45">· en sala</span>}
                    </span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        {visibles.length > cuantos && (
          <div className="mt-14 text-center">
            <button onClick={() => setCuantos((n) => n + POR_TANDA)}
              className="rounded-full border border-laton/60 px-6 py-2.5 text-sm text-laton transition hover:bg-laton/10">
              Mostrar más · quedan {visibles.length - cuantos}
            </button>
          </div>
        )}
        {libros && visibles.length === 0 && <p className="mt-10 text-[#efe6d2]/60">No hay materiales con ese filtro.</p>}
      </div>
    </section>
  );
}
