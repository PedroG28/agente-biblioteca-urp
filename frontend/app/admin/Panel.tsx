"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Icono, nombreHerramienta } from "../components/herramientas";
import type { Libro, Metricas } from "../lib/palma";
import { ErrorApi, pedirAdmin } from "./api";
import Catalogo from "./Catalogo";
import Reservas from "./Reservas";

type MetricasAdmin = Metricas & { exitosas: number; errores_cuota: number; latencia_promedio_ms: number | null };
type Vista = "resumen" | "reservas" | "catalogo";
type Pedir = <T>(ruta: string, init?: RequestInit) => Promise<T | null>;
type EnvioCorreo = { estado: string; para?: string; detalle?: string };

const VISTAS: { id: Vista; nombre: string; icono: string }[] = [
  { id: "resumen", nombre: "Resumen", icono: "portal" },
  { id: "reservas", nombre: "Reservas", icono: "reservar" },
  { id: "catalogo", nombre: "Catálogo", icono: "consultar_disponibilidad_local" },
];

const segundos = (ms: number | null | undefined) => (ms != null ? `${(ms / 1000).toFixed(1)} s` : "—");

export default function Panel({ token, onSalir }: { token: string; onSalir: () => void }) {
  const [vista, setVista] = useState<Vista>("resumen");
  const [resumen, setResumen] = useState<{ metricas: MetricasAdmin; modelo: string } | null>(null);
  const [libros, setLibros] = useState<Libro[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Toda llamada pasa por aquí: si el token venció, vuelve al login.
  const pedir = useCallback(async <T,>(ruta: string, init?: RequestInit): Promise<T | null> => {
    try {
      return await pedirAdmin<T>(ruta, token, init);
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 401) onSalir();
      else setError(e instanceof Error ? e.message : "Error inesperado");
      return null;
    }
  }, [token, onSalir]);

  const cargar = useCallback(async () => {
    setError(null);
    const [r, l] = await Promise.all([
      pedir<{ metricas: MetricasAdmin; modelo: string }>("/admin/resumen"),
      pedir<Libro[]>("/catalogo"),
    ]);
    if (r) setResumen(r);
    if (l) setLibros(l);
  }, [pedir]);

  // eslint-disable-next-line react-hooks/set-state-in-effect -- carga inicial de datos remotos
  useEffect(() => { cargar(); }, [cargar]);

  return (
    <div className="min-h-dvh bg-papel">
      <header className="escenario text-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-4">
            <Link href="/" title="Ir al portal">
              <Image src="/urp-logo-blanco.png" alt="Universidad Ricardo Palma" width={640} height={208} className="h-8 w-auto" />
            </Link>
            <span className="hidden h-7 w-px bg-white/20 sm:block" aria-hidden="true" />
            <p className="hidden font-display text-2xl leading-none sm:block">Panel administrativo</p>
          </div>
          <div className="flex items-center gap-1">
            <button onClick={cargar} title="Actualizar datos" aria-label="Actualizar datos"
              className="grid size-9 place-items-center rounded-full text-white/80 transition hover:bg-white/10 hover:text-white">
              <Icono id="reloj" className="size-[18px]" />
            </button>
            <button onClick={onSalir}
              className="flex items-center gap-2 rounded-full px-3 py-2 text-sm text-white/85 transition hover:bg-white/10 hover:text-white">
              <Icono id="salir" className="size-[18px]" /> Salir
            </button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-3 sm:px-5" aria-label="Secciones del panel">
          {VISTAS.map((v) => (
            <button key={v.id} onClick={() => setVista(v.id)} aria-current={vista === v.id ? "page" : undefined}
              className={`flex shrink-0 items-center gap-2 rounded-t-xl px-4 py-2.5 text-sm transition ${vista === v.id ? "bg-papel font-medium text-tinta" : "text-white/70 hover:text-white"}`}>
              <Icono id={v.icono} className="size-4" />
              {v.nombre}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        {error && (
          <p role="alert" className="mb-6 flex items-center justify-between gap-3 rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200">
            {error}
            <button onClick={cargar} className="shrink-0 font-medium underline">Reintentar</button>
          </p>
        )}
        {vista === "resumen" && <Resumen datos={resumen} libros={libros} pedir={pedir} />}
        {vista === "reservas" && <Reservas pedir={pedir} />}
        {vista === "catalogo" && <Catalogo libros={libros} pedir={pedir} onActualizado={cargar} />}
      </main>
    </div>
  );
}

/* ---------------- Resumen ---------------- */

function Resumen({ datos, libros, pedir }: { datos: { metricas: MetricasAdmin; modelo: string } | null; libros: Libro[] | null; pedir: Pedir }) {
  if (!datos) return <Cargando />;
  const m = datos.metricas;
  const exito = m.consultas ? Math.round((m.exitosas / m.consultas) * 100) : null;
  const herramientas = Object.entries(m.uso_herramientas);
  const maxUso = Math.max(1, ...herramientas.map(([, n]) => n));
  const canales = Object.entries(m.por_canal);
  const agotados = libros?.filter((l) => l.stock_disponible === 0).length ?? 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-4xl text-tinta">Resumen</h1>
        <p className="mt-1 text-sm text-tenue">Actividad de Palma · modelo <span className="font-mono">{datos.modelo}</span></p>
      </div>

      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile etiqueta="Consultas" valor={m.consultas} nota={`${m.conversaciones} conversaciones`} />
        <Tile etiqueta="Respondidas bien" valor={exito != null ? `${exito}%` : "—"} nota={`${m.errores_cuota} sin cuota de Gemini`} />
        <Tile etiqueta="Respuesta típica" valor={segundos(m.latencia_mediana_ms)} nota={`promedio ${segundos(m.latencia_promedio_ms)}`} />
        <Tile etiqueta="Usaron herramientas" valor={m.con_herramientas} nota={`de ${m.exitosas} exitosas`} />
      </dl>

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Tarjeta titulo="Herramientas más usadas">
          {herramientas.length === 0 ? <Vacio texto="Todavía no hay consultas que usen herramientas." /> : (
            <ul className="space-y-3.5">
              {herramientas.map(([id, n]) => (
                <li key={id}>
                  <p className="flex items-center justify-between gap-3 text-sm">
                    <span className="flex items-center gap-2 text-tinta"><Icono id={id} className="size-4 text-verde" />{nombreHerramienta(id)}</span>
                    <span className="font-mono text-tenue">{n}</span>
                  </p>
                  <span className="mt-1.5 block h-2 overflow-hidden rounded-full bg-borde">
                    <span className="block h-full rounded-full bg-verde-vivo" style={{ width: `${(n / maxUso) * 100}%` }} />
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Tarjeta>

        <div className="space-y-6">
          <Tarjeta titulo="Consultas por canal">
            {canales.length === 0 ? <Vacio texto="Sin datos aún." /> : (
              <ul className="divide-y divide-borde">
                {canales.map(([c, n]) => (
                  <li key={c} className="flex items-center justify-between py-2.5 text-sm">
                    <span className="capitalize text-tinta">{c}</span>
                    <span className="font-mono text-tenue">{n} · {Math.round((n / m.consultas) * 100)}%</span>
                  </li>
                ))}
              </ul>
            )}
          </Tarjeta>
          <Tarjeta titulo="Colección">
            <p className="text-sm text-tinta">
              <span className="font-display text-3xl">{libros?.length ?? "—"}</span> materiales ·{" "}
              <span className={agotados ? "font-medium text-[#b4532a]" : "text-tenue"}>{agotados} sin ejemplares disponibles</span>
            </p>
          </Tarjeta>
          <CorreoPrueba pedir={pedir} />
        </div>
      </div>
    </div>
  );
}

/* ---------------- Correo de prueba ---------------- */

/** Envía a la cuenta del proyecto los dos correos de reserva para comprobar que el envío funciona en producción. */
function CorreoPrueba({ pedir }: { pedir: Pedir }) {
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState<{ ok: boolean; texto: string } | null>(null);

  const enviar = async () => {
    setEnviando(true);
    setResultado(null);
    const r = await pedir<Record<string, EnvioCorreo>>("/admin/correo-prueba", { method: "POST" });
    setEnviando(false);
    if (!r) return; // el error ya se muestra arriba
    const envios = Object.values(r);
    if (envios.every((e) => e.estado === "enviado"))
      setResultado({ ok: true, texto: `Se enviaron los 2 correos (reserva y confirmación) a ${envios[0].para}.` });
    else if (envios.some((e) => e.estado === "simulado_sin_smtp"))
      setResultado({ ok: false, texto: "Correos simulados: faltan las credenciales de Gmail en el backend." });
    else
      setResultado({ ok: false, texto: `No se pudo enviar: ${envios.find((e) => e.detalle)?.detalle ?? "error desconocido"}` });
  };

  return (
    <Tarjeta titulo="Correo de reservas">
      <p className="text-sm text-tenue">Envía a la cuenta del proyecto un ejemplo de los dos correos que reciben los alumnos.</p>
      <button onClick={enviar} disabled={enviando}
        className="mt-4 flex items-center gap-2 rounded-full border border-borde px-3 py-1.5 text-sm text-tinta transition hover:border-verde disabled:opacity-50">
        <Icono id="enviar_correo_biblioteca" className="size-4 text-verde" />
        {enviando ? "Enviando…" : "Enviar correo de prueba"}
      </button>
      {resultado && (
        <p role="status" className={`mt-3 text-sm ${resultado.ok ? "text-verde" : "text-[#b4532a]"}`}>{resultado.texto}</p>
      )}
    </Tarjeta>
  );
}

/* ---------------- Piezas ---------------- */

function Tile({ etiqueta, valor, nota }: { etiqueta: string; valor: string | number; nota: string }) {
  return (
    <div className="rounded-2xl border border-borde bg-superficie p-4 sm:p-5">
      <dt className="text-xs font-medium uppercase tracking-wider text-tenue">{etiqueta}</dt>
      <dd className="mt-2 font-display text-4xl leading-none text-tinta">{valor}</dd>
      <dd className="mt-2 text-xs text-tenue">{nota}</dd>
    </div>
  );
}

function Tarjeta({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <section className="rounded-3xl border border-borde bg-superficie p-5 sm:p-6">
      <h2 className="mb-4 text-sm font-semibold text-tinta">{titulo}</h2>
      {children}
    </section>
  );
}

const Cargando = () => <p className="brillo-texto p-8 text-center text-sm">Cargando…</p>;
const Vacio = ({ texto }: { texto: string }) => <p className="p-6 text-center text-sm text-tenue">{texto}</p>;
