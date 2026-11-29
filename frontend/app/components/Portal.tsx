"use client";

import Image from "next/image";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { type Libro, type Metricas, pedir } from "../lib/palma";
import Estanteria from "./Estanteria";
import { Icono, nombreHerramienta } from "./herramientas";

type Props = {
  metricas: Metricas | null;
  materiales: string[]; // códigos que encontró Palma en su última respuesta
  secciones: Set<string>; // secciones del portal que Palma citó
  foco: { id: string; n: number } | null; // a dónde desplazar la página
  onPreguntar: (texto: string) => void;
  ocupado: boolean;
};

// ---------- Datos (tomados de los documentos RAG: data/rag/*.txt) ----------
type Rango = [number, number]; // minutos desde medianoche
type Espacio = {
  id: string;
  nombre: string;
  foto: string;
  texto: string;
  horario?: { semana: Rango; sabado?: Rango }; // sin horario fijo no se muestra "abierto/cerrado"
  lineas: [string, string][];
};
const h = (hh: number, mm = 0) => hh * 60 + mm;
const ESPACIOS: Espacio[] = [
  {
    id: "piso-1", nombre: "Humanidades", foto: "/fotos/sala-general.jpg",
    texto: "1er piso · Sala de Humanidades, Hemeroteca, Referencia y la colección Rada Jordán y Miró Quesada. Anexo 4167.",
    horario: { semana: [h(8), h(22)], sabado: [h(8), h(17)] },
    lineas: [["Lunes a viernes", "8:00 – 22:00"], ["Sábados", "8:00 – 17:00"]],
  },
  {
    id: "piso-2", nombre: "Tecnología y Tesis", foto: "/fotos/sala-de-tesis.jpg",
    texto: "2do piso · Sala de Tecnología con estantería abierta y Sala de Tesis (solo lectura en sala). Anexo 4236.",
    horario: { semana: [h(8), h(22)], sabado: [h(8), h(17)] },
    lineas: [["Lunes a viernes", "8:00 – 22:00"], ["Sábados", "8:00 – 17:00"]],
  },
  {
    id: "piso-3", nombre: "Ciencias", foto: "/fotos/colecciones.jpg",
    texto: "3er piso · Estantería cerrada: Matemática, Física, Química y Biología, con módulos de lectura y cómputo. Anexo 4294.",
    lineas: [["Turno mañana", "desde 8:00"], ["Turno tarde", "cerrado (sin personal)"]],
  },
];
const ARTICULOS = [
  {
    id: "prestamos", titulo: "Préstamo a domicilio", cifra: "1 a 2 libros · 1 renovación",
    texto: "Se prestan de uno a dos libros por día, por un máximo de 3 días y con una renovación si hay ejemplares disponibles. Las obras literarias se prestan por 7 días. El préstamo es personal: carné URP, carné universitario o DNI.",
    pregunta: "¿Por cuántos días me prestan un libro?",
  },
  {
    id: "multas", titulo: "Sanciones por retraso", cifra: "3 días de suspensión por día",
    texto: "Por cada día de retraso se suspende el préstamo a domicilio durante tres días. No hay multa en dinero, pero si no devuelves el libro a tiempo no podrás matricularte en el siguiente semestre.",
    pregunta: "Devolví un libro con 4 días de retraso, ¿qué sanción tengo?",
  },
  {
    id: "tesis", titulo: "Consulta de tesis", cifra: "Solo en sala",
    texto: "Las tesis de pregrado y posgrado se consultan únicamente en la Sala de Tesis (2do piso). No está permitido fotocopiar ninguna tesis. Las de Medicina están en formato digital en cibertesisURP.",
    pregunta: "¿Qué necesito para consultar una tesis?",
  },
  {
    id: "exclusivos", titulo: "Colecciones especiales", cifra: "Lectura interna",
    texto: "La colección Rada Jordán y Miró Quesada (derecho, literatura, filosofía, física, arte e historia) y la Ugarte Chamorro se leen solo en sala, igual que revistas, obras de referencia y videos.",
    pregunta: "¿Qué colecciones especiales tiene la biblioteca?",
  },
];

// ---------- Hora de Lima: ¿está abierto ahora? ----------
function useAhora() {
  const [ahora, setAhora] = useState<Date | null>(null);
  useEffect(() => {
    const tick = () => setAhora(new Date());
    const t = setTimeout(tick, 0);
    const i = setInterval(tick, 60_000);
    return () => {
      clearTimeout(t);
      clearInterval(i);
    };
  }, []);
  return ahora;
}

function enLima(d: Date) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", { timeZone: "America/Lima", weekday: "short", hour: "numeric", minute: "numeric", hourCycle: "h23" })
      .formatToParts(d).map((x) => [x.type, x.value]),
  );
  const dia = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].indexOf(p.weekday);
  return { dia, minutos: Number(p.hour) * 60 + Number(p.minute) };
}

const hora = (m: number) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;

function estadoEspacio(e: Espacio, ahora: Date | null): { abierto: boolean; texto: string } | null {
  if (!ahora) return null;
  const { dia, minutos } = enLima(ahora);
  if (!e.horario) return null;
  const rango = dia >= 1 && dia <= 5 ? e.horario.semana : dia === 6 ? e.horario.sabado : undefined;
  if (rango && minutos >= rango[0] && minutos < rango[1]) return { abierto: true, texto: `Abierto · cierra ${hora(rango[1])}` };
  if (rango && minutos < rango[0]) return { abierto: false, texto: `Cerrado · abre hoy ${hora(rango[0])}` };
  return { abierto: false, texto: "Cerrado ahora" };
}

// ---------- Portal ----------
export default function Portal({ metricas, materiales, secciones, foco, onPreguntar, ocupado }: Props) {
  const [libros, setLibros] = useState<Libro[] | null>(null);
  const [errorCatalogo, setErrorCatalogo] = useState(false);
  const [pregunta, setPregunta] = useState("");
  const ahora = useAhora();
  const encontrados = useMemo(() => new Set(materiales), [materiales]);

  useEffect(() => {
    pedir<Libro[]>("/catalogo").then(setLibros).catch(() => setErrorCatalogo(true));
  }, []);

  useEffect(() => {
    if (foco) document.getElementById(foco.id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [foco]);

  function preguntar(e: FormEvent) {
    e.preventDefault();
    if (!pregunta.trim()) return;
    onPreguntar(pregunta);
    setPregunta("");
  }

  const general = estadoEspacio(ESPACIOS[0], ahora);
  const masUsada = metricas && Object.keys(metricas.uso_herramientas)[0];

  return (
    <div className="min-h-full bg-papel">
      {/* ---------- Portada ---------- */}
      <header id="inicio" className="relative isolate flex min-h-[92svh] flex-col overflow-hidden text-[#f6efe0]">
        <Image src="/fotos/sala-de-lectura.jpg" alt="Gran sala de lectura con lámparas de bronce y ventanales" fill preload
          sizes="(min-width: 1024px) 70vw, 100vw" className="-z-10 object-cover" />
        <div className="velo-portada absolute inset-0 -z-10" aria-hidden="true" />
        <div className="absolute inset-0 -z-10 bg-black/30 sm:hidden" aria-hidden="true" />

        <nav className="mx-auto flex w-full max-w-6xl items-center justify-between gap-6 px-5 py-5 lg:px-10">
          <a href="#inicio" className="flex items-center gap-3">
            <Image src="/urp-logo-blanco.png" alt="Universidad Ricardo Palma" width={640} height={208} className="h-10 w-auto" preload />
          </a>
          <ul className="hidden items-center gap-7 text-sm text-[#f6efe0]/80 md:flex">
            <li><a href="#espacios" className="transition hover:text-white">Espacios y horarios</a></li>
            <li><a href="#reglamento" className="transition hover:text-white">Reglamento</a></li>
            <li><a href="#catalogo" className="transition hover:text-white">Colección</a></li>
          </ul>
        </nav>

        <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col justify-end px-5 pb-12 lg:px-10 lg:pb-16">
          {general && (
            <p className="mb-6 inline-flex w-fit items-center gap-2 rounded-full border border-white/25 bg-black/25 px-3 py-1.5 text-xs backdrop-blur">
              <span className={`size-2 rounded-full ${general.abierto ? "bg-[#5fd08f] shadow-[0_0_10px_#5fd08f]" : "bg-[#e5a54a]"}`} />
              Biblioteca Central · {general.texto}
            </p>
          )}
          <p className="font-mono text-[11px] uppercase tracking-[0.28em] text-laton-claro [text-shadow:0_1px_10px_rgb(0_0_0/0.9)]">Sistema de Bibliotecas<span className="hidden sm:inline"> · Universidad Ricardo Palma</span></p>
          <h1 className="mt-4 font-display text-[clamp(3.5rem,10vw,8.5rem)] leading-[0.9] tracking-tight [text-shadow:0_2px_30px_rgb(0_0_0/0.45)]">
            Biblioteca <br />
            <em className="text-laton-claro">Central</em>
          </h1>

          <div className="mt-10 grid gap-8 lg:grid-cols-[1.3fr_1fr] lg:items-end">
            <div>
              <p className="max-w-lg text-lg leading-relaxed text-[#f6efe0]/85">
                Un lugar para leer, investigar y preguntar. Desde hoy, con <strong className="font-semibold text-white">Palma</strong>,
                nuestro agente con inteligencia artificial que conoce el reglamento y cada libro de la colección.
              </p>
              <form onSubmit={preguntar} className="mt-6 flex max-w-xl items-center gap-2 rounded-full border border-white/25 bg-white/10 p-1.5 pl-5 backdrop-blur-md transition focus-within:border-laton-claro focus-within:bg-white/15">
                <input value={pregunta} onChange={(e) => setPregunta(e.target.value)} maxLength={2000}
                  placeholder="Pregúntale a Palma: ¿está disponible Deep Learning?" aria-label="Pregunta para Palma"
                  className="min-w-0 flex-1 bg-transparent text-[15px] text-white outline-none placeholder:text-white/55" />
                <button type="submit" disabled={ocupado || !pregunta.trim()}
                  className="flex shrink-0 items-center gap-2 rounded-full bg-laton px-5 py-2.5 text-sm font-semibold text-[#1a1408] transition hover:bg-laton-claro disabled:opacity-60">
                  Preguntar <Icono id="enviar" className="size-4" />
                </button>
              </form>
            </div>

            <dl className="grid grid-cols-3 gap-px overflow-hidden rounded-2xl border border-white/15 bg-white/15 backdrop-blur-md" aria-label="Palma en números">
              <Cifra valor={metricas?.consultas ?? 0} etiqueta="consultas atendidas" />
              <Cifra valor={metricas?.latencia_mediana_ms != null ? `${(metricas.latencia_mediana_ms / 1000).toFixed(1)}s` : "—"} etiqueta="respuesta típica" />
              <Cifra valor={libros?.length ?? "—"} etiqueta="materiales en línea" />
              {masUsada && (
                <p className="col-span-3 bg-black/30 px-4 py-2.5 text-xs text-[#f6efe0]/75">
                  Lo que más le piden: <span className="text-white">{nombreHerramienta(masUsada)}</span>
                  {metricas?.por_canal.telegram ? ` · ${metricas.por_canal.telegram} consultas por Telegram` : ""}
                </p>
              )}
            </dl>
          </div>
        </div>
      </header>

      {/* ---------- Espacios y horarios ---------- */}
      <section id="espacios" className="scroll-mt-4">
        <div className="mx-auto max-w-6xl px-5 py-20 lg:px-10">
          <Encabezado numero="I" etiqueta="Espacios y horarios" titulo="Tres pisos, un mismo silencio"
            citado={secciones.has("espacios")} />
          <ul className="mt-12 grid gap-6 md:grid-cols-3">
            {ESPACIOS.map((e, i) => {
              const est = estadoEspacio(e, ahora);
              return (
                <li key={e.id} className={`group ${i === 1 ? "md:mt-16" : ""}`}>
                  <figure className={`relative aspect-[4/5] overflow-hidden rounded-[28px] ${secciones.has("espacios") ? "foto-citada" : ""}`}>
                    <Image src={e.foto} alt={e.nombre} fill sizes="(min-width: 768px) 30vw, 100vw"
                      className="object-cover transition duration-700 group-hover:scale-[1.04]" />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/10 to-transparent" aria-hidden="true" />
                    {est && (
                      <span className="absolute left-4 top-4 flex items-center gap-1.5 rounded-full bg-black/45 px-2.5 py-1 text-[11px] text-white backdrop-blur">
                        <span className={`size-1.5 rounded-full ${est.abierto ? "bg-[#5fd08f]" : "bg-[#e5a54a]"}`} />
                        {est.texto}
                      </span>
                    )}
                    <figcaption className="absolute inset-x-0 bottom-0 p-5 text-[#f6efe0]">
                      <h3 className="font-display text-3xl leading-none">{e.nombre}</h3>
                      <dl className="mt-3 space-y-0.5 text-sm">
                        {e.lineas.map(([d, hr]) => (
                          <div key={d} className="flex justify-between gap-3 border-t border-white/15 pt-1">
                            <dt className="text-white/70">{d}</dt>
                            <dd className="font-mono text-[13px]">{hr}</dd>
                          </div>
                        ))}
                      </dl>
                    </figcaption>
                  </figure>
                  <p className="mt-4 px-1 text-sm leading-relaxed text-tenue">{e.texto}</p>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      {/* ---------- Reglamento ---------- */}
      <section id="reglamento" className="scroll-mt-4 border-y border-borde bg-superficie">
        <div className="mx-auto grid max-w-6xl gap-12 px-5 py-20 lg:grid-cols-[0.85fr_1.15fr] lg:px-10">
          <div className="lg:self-start">
            <Encabezado numero="II" etiqueta="Reglamento" titulo="Las reglas de la casa" />
            <p className="mt-5 max-w-sm leading-relaxed text-tenue">
              Lo esencial del Reglamento del Sistema de Bibliotecas. Palma conoce el texto completo: pregúntale por
              cualquier caso particular.
            </p>
            <figure className="relative mt-8 hidden aspect-[4/3] overflow-hidden rounded-[28px] lg:block">
              <Image src="/fotos/rotonda.jpg" alt="Sala de lectura circular con estanterías" fill sizes="30vw" className="object-cover" />
            </figure>
          </div>

          <ol className="divide-y divide-borde border-y border-borde">
            {ARTICULOS.map((a, i) => {
              const citado = secciones.has(a.id);
              return (
                <li key={a.id} id={a.id} className={`articulo relative scroll-mt-8 py-8 pl-0 transition-colors sm:grid sm:grid-cols-[5.5rem_1fr] sm:gap-6 ${citado ? "articulo-citado" : ""}`}>
                  <p className="font-display text-6xl leading-none text-laton" aria-hidden="true">{String(i + 1).padStart(2, "0")}</p>
                  <div className="mt-3 sm:mt-0">
                    <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-tenue">
                      Art. {String(i + 1).padStart(2, "0")}
                      {citado && <span className="ml-2 rounded-full bg-verde-vivo px-2 py-0.5 text-[10px] tracking-wider text-white">Palma citó este artículo</span>}
                    </p>
                    <h3 className="mt-1 font-display text-3xl text-tinta">{a.titulo}</h3>
                    <p className="mt-1 font-display text-xl italic text-verde">{a.cifra}</p>
                    <p className="mt-3 max-w-prose leading-relaxed text-tinta/80">{a.texto}</p>
                    <button onClick={() => onPreguntar(a.pregunta)} disabled={ocupado}
                      className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-verde underline-offset-4 hover:underline disabled:opacity-50">
                      {a.pregunta} <Icono id="enviar" className="size-3.5" />
                    </button>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      {/* ---------- Colección ---------- */}
      <Estanteria libros={libros} error={errorCatalogo} encontrados={encontrados} onPreguntar={onPreguntar} ocupado={ocupado} />

      {/* ---------- Pie ---------- */}
      <footer className="bg-[#0b1f15] text-[#efe6d2]/70">
        <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 text-sm sm:grid-cols-[1.2fr_1fr_1fr] lg:px-10">
          <div>
            <Image src="/urp-logo-blanco.png" alt="Universidad Ricardo Palma" width={640} height={208} className="h-11 w-auto" />
            <p className="mt-4 max-w-xs leading-relaxed">Biblioteca Central · Pabellón A, pisos 1 a 3 · Av. Benavides 5440, Santiago de Surco, Lima, Perú.</p>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-laton">Contacto</p>
            <p className="mt-3">Central: (01) 708-0000 · anexo 4226</p>
            <p>biblioteca@urp.edu.pe</p>
            <p className="mt-2">Externos y egresados: miércoles 9:00 – 20:00</p>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-laton">Sobre este sitio</p>
            <p className="mt-3 leading-relaxed">
              Proyecto académico del curso Redes Neuronales Artificiales. No es el sitio oficial de la URP.
            </p>
          </div>
        </div>
        <p className="mx-auto max-w-6xl border-t border-white/10 px-5 py-5 text-xs text-[#efe6d2]/45 lg:px-10">
          Fotografías ilustrativas (Unsplash): Zoshua Colah, Lilian Do Khac, Árpád Czapp y Nejc Soklič. Portadas: Open Library.
        </p>
      </footer>
    </div>
  );
}

function Encabezado({ numero, etiqueta, titulo, citado = false }: { numero: string; etiqueta: string; titulo: string; citado?: boolean }) {
  return (
    <div>
      <p className="flex flex-wrap items-center gap-3 font-mono text-[11px] uppercase tracking-[0.24em] text-verde">
        {numero} · {etiqueta}
        {citado && <span className="rounded-full bg-verde-vivo px-2.5 py-0.5 text-[10px] tracking-wider text-white">Palma consultó esto</span>}
      </p>
      <h2 className="mt-3 font-display text-5xl leading-[0.95] text-tinta sm:text-6xl">{titulo}</h2>
    </div>
  );
}

function Cifra({ valor, etiqueta }: { valor: number | string; etiqueta: string }) {
  return (
    <div className="bg-black/30 px-4 py-4">
      <dd className="font-display text-4xl leading-none text-white">{valor}</dd>
      <dt className="mt-1.5 text-[11px] leading-tight text-[#f6efe0]/65">{etiqueta}</dt>
    </div>
  );
}
