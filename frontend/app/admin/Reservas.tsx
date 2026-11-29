"use client";

import { useCallback, useEffect, useState } from "react";
import { Icono } from "../components/herramientas";

type Estado = "pendiente" | "confirmada" | "atendida" | "cancelada";
export type Reserva = {
  id: number; codigo: string; tipo: "libro" | "espacio"; recurso: string; recurso_nombre: string;
  fecha: string; hora: number; correo: string; codigo_alumno: string; nombre: string; estado: Estado; creada: string;
  aviso?: { estado: "enviado" | "simulado_sin_smtp" | "error_envio"; para: string; detalle?: string };
};
type Espacio = { id: string; nombre: string; cupos: number; solo_manana: boolean };
type Semana = {
  desde: string; hasta: string; horario: Record<string, [number, number]>; fin_turno_manana: number;
  espacios: Espacio[]; reservas: Reserva[];
};
type Pedir = <T>(ruta: string, init?: RequestInit) => Promise<T | null>;
type Filtro = "activas" | "pendiente" | "todas";

const DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
const ETIQUETA: Record<Estado, { texto: string; clase: string }> = {
  pendiente: { texto: "Por confirmar", clase: "bg-laton/15 text-[#7a5a22] dark:text-laton-claro" },
  confirmada: { texto: "Confirmada", clase: "bg-verde/12 text-verde" },
  atendida: { texto: "Ya vino", clase: "bg-tenue/12 text-tenue" },
  cancelada: { texto: "Cancelada", clase: "bg-red-500/10 text-red-700 dark:text-red-300" },
};
const FRANJAS = [
  { nombre: "Mañana", desde: 0, hasta: 12 },
  { nombre: "Tarde", desde: 12, hasta: 18 },
  { nombre: "Noche", desde: 18, hasta: 24 },
];

// Fechas como texto AAAA-MM-DD en hora de Lima; la aritmética se hace en UTC para no depender del huso del navegador.
const hoyLima = () => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Lima" }).format(new Date());
const aFecha = (f: string) => new Date(`${f}T00:00:00Z`);
const sumarDias = (f: string, n: number) => {
  const d = aFecha(f);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
const diaSemana = (f: string) => (aFecha(f).getUTCDay() + 6) % 7; // 0 = lunes
const lunesDe = (f: string) => sumarDias(f, -diaSemana(f));
const fmt = (f: string, o: Intl.DateTimeFormatOptions) => aFecha(f).toLocaleDateString("es-PE", { ...o, timeZone: "UTC" });
const hh = (h: number) => `${h}:00`;
const mayuscula = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

/** Día con que abre la agenda: hoy, o el lunes siguiente si la semana ya terminó (domingo o sábado tras el cierre). */
function primerDia(): string {
  const hoy = hoyLima();
  const hora = Number(new Intl.DateTimeFormat("en-US", { timeZone: "America/Lima", hour: "numeric", hourCycle: "h23" }).format(new Date()));
  const d = diaSemana(hoy);
  if (d === 6) return sumarDias(hoy, 1);
  if (d === 5 && hora >= 17) return sumarDias(hoy, 2);
  return hoy;
}

export default function Reservas({ pedir }: { pedir: Pedir }) {
  const hoy = hoyLima();
  const [dia, setDia] = useState(primerDia);
  const [desde, setDesde] = useState(() => lunesDe(primerDia()));
  const [semana, setSemana] = useState<Semana | null>(null);
  const [filtro, setFiltro] = useState<Filtro>("activas");
  const [aviso, setAviso] = useState<{ texto: string; error: boolean } | null>(null);
  const [vista, setVista] = useState<"semana" | "dia">("semana");

  function abrirDia(f: string) {
    setDia(f);
    setVista("dia");
  }

  const cargar = useCallback(async () => {
    const s = await pedir<Semana>(`/admin/reservas?desde=${desde}&dias=6`);
    if (s) setSemana(s);
  }, [pedir, desde]);

  // eslint-disable-next-line react-hooks/set-state-in-effect -- carga de datos remotos al cambiar de semana
  useEffect(() => { cargar(); }, [cargar]);

  function irASemana(lunes: string) {
    setDesde(lunes);
    setDia(lunes === lunesDe(primerDia()) ? primerDia() : lunes);
  }

  async function cambiar(r: Reserva, estado: Estado) {
    if (estado === "cancelada" && !confirm(`¿Cancelar la reserva de ${r.codigo_alumno} a las ${hh(r.hora)}? El lugar quedará libre para otra persona.`)) return;
    const nueva = await pedir<Reserva>(`/admin/reservas/${r.id}`, { method: "PATCH", body: JSON.stringify({ estado }) });
    if (!nueva) return;
    setSemana((s) => s && { ...s, reservas: s.reservas.map((x) => (x.id === nueva.id ? nueva : x)) });
    if (nueva.aviso) {
      const para = nueva.aviso.para ?? nueva.correo;
      setAviso(nueva.aviso.estado === "enviado" ? { texto: `Le enviamos un correo a ${para} con su confirmación.`, error: false }
        : nueva.aviso.estado === "simulado_sin_smtp" ? { texto: `Reserva confirmada. El correo a ${para} quedó simulado: falta configurar SMTP en el servidor.`, error: false }
        : { texto: `Reserva confirmada, pero no se pudo enviar el correo a ${para}.`, error: true });
    }
  }

  if (!semana) return <p className="brillo-texto p-8 text-center text-sm">Cargando reservas…</p>;

  const todas = semana.reservas;
  const porConfirmar = todas.filter((r) => r.estado === "pendiente");
  const noCanceladas = todas.filter((r) => r.estado !== "cancelada"); // mismo criterio que los días
  const delDia = todas
    .filter((r) => r.fecha === dia)
    .filter((r) => filtro === "todas" || (filtro === "pendiente" ? r.estado === "pendiente" : r.estado !== "cancelada"));
  const horario = semana.horario[String(diaSemana(dia))];
  const fechas = DIAS.map((_, i) => sumarDias(semana.desde, i));
  const esPasado = (f: string) => f < hoy;

  return (
    <div className="space-y-8">
      {aviso && (
        <p role="status" className={`aparecer flex items-center justify-between gap-3 rounded-2xl px-4 py-3 text-sm ${aviso.error ? "bg-red-500/10 text-red-800 dark:text-red-200" : "bg-verde/10 text-verde"}`}>
          <span className="flex items-center gap-2"><Icono id="enviar_correo_biblioteca" className="size-4 shrink-0" />{aviso.texto}</span>
          <button onClick={() => setAviso(null)} aria-label="Cerrar aviso" className="shrink-0 opacity-70 hover:opacity-100">
            <Icono id="cerrar" className="size-4" />
          </button>
        </p>
      )}
      {/* Saludo y resumen */}
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="font-display text-4xl text-tinta">Reservas</h1>
          <p className="mt-1 max-w-xl text-[15px] text-tenue">
            {porConfirmar.length === 0
              ? "Todo al día: no hay reservas esperando tu confirmación esta semana."
              : `Tienes ${porConfirmar.length} ${porConfirmar.length === 1 ? "reserva esperando" : "reservas esperando"} tu confirmación esta semana.`}
          </p>
        </div>
        <div className="flex items-center gap-1 rounded-full border border-borde bg-superficie p-1 text-sm">
          <button onClick={() => irASemana(sumarDias(desde, -7))} aria-label="Semana anterior"
            className="grid size-8 place-items-center rounded-full text-tinta transition hover:bg-papel">‹</button>
          <button onClick={() => irASemana(lunesDe(primerDia()))}
            className={`rounded-full px-3 py-1 transition ${desde === lunesDe(primerDia()) ? "bg-verde text-white" : "text-tinta hover:bg-papel"}`}>
            {lunesDe(primerDia()) === lunesDe(hoy) ? "Esta semana" : "Próxima semana"}
          </button>
          <button onClick={() => irASemana(sumarDias(desde, 7))} aria-label="Semana siguiente"
            className="grid size-8 place-items-center rounded-full text-tinta transition hover:bg-papel">›</button>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Resumen etiqueta="Por confirmar" valor={porConfirmar.length} activo={filtro === "pendiente"} acento
          onClick={() => setFiltro(filtro === "pendiente" ? "activas" : "pendiente")} />
        <Resumen etiqueta="Confirmadas" valor={todas.filter((r) => r.estado === "confirmada").length} />
        <Resumen etiqueta="En total esta semana" valor={noCanceladas.length} />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex rounded-full border border-borde bg-superficie p-1 text-sm" role="group" aria-label="Vista">
          {([["semana", "Semana"], ["dia", "Día"]] as const).map(([id, texto]) => (
            <button key={id} onClick={() => setVista(id)} aria-pressed={vista === id}
              className={`rounded-full px-4 py-1.5 transition ${vista === id ? "bg-tinta text-papel" : "text-tenue hover:text-tinta"}`}>
              {texto}
            </button>
          ))}
        </div>
        <div className="flex gap-1 text-sm" role="group" aria-label="Qué reservas mostrar">
          {([["activas", "Vigentes"], ["pendiente", "Por confirmar"], ["todas", "Todas"]] as const).map(([id, texto]) => (
            <button key={id} onClick={() => setFiltro(id)} aria-pressed={filtro === id}
              className={`rounded-full px-3 py-1.5 transition ${filtro === id ? "bg-verde/12 font-medium text-verde" : "text-tenue hover:text-tinta"}`}>
              {texto}
            </button>
          ))}
        </div>
      </div>

      {vista === "semana" ? (
        <Calendario semana={semana} fechas={fechas} hoy={hoy} filtro={filtro} onAbrirDia={abrirDia} />
      ) : (<>
      {/* Días de la semana */}
      <div className="-mx-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
        <ol className="grid min-w-[560px] grid-cols-6 gap-2" aria-label={`Semana del ${fmt(semana.desde, { day: "numeric", month: "long" })}`}>
          {fechas.map((f, i) => {
            const delD = todas.filter((r) => r.fecha === f && r.estado !== "cancelada");
            const pend = delD.some((r) => r.estado === "pendiente");
            const elegido = f === dia;
            return (
              <li key={f}>
                <button onClick={() => setDia(f)} aria-pressed={elegido}
                  className={`relative w-full rounded-2xl border px-3 py-3 text-left transition ${elegido ? "border-verde bg-verde text-white shadow-[0_10px_24px_-14px_rgb(15_58_37/0.9)]" : "border-borde bg-superficie hover:border-verde/60"} ${esPasado(f) && !elegido ? "opacity-55" : ""}`}>
                  <span className={`block text-xs ${elegido ? "text-white/80" : "text-tenue"}`}>{DIAS[i].slice(0, 3)}{f === hoy ? " · hoy" : ""}</span>
                  <span className="mt-0.5 block font-display text-3xl leading-none">{fmt(f, { day: "numeric" })}</span>
                  <span className={`mt-2 block text-xs ${elegido ? "text-white/85" : delD.length ? "text-tinta" : "text-tenue"}`}>
                    {delD.length === 0 ? "Libre" : `${delD.length} ${delD.length === 1 ? "reserva" : "reservas"}`}
                  </span>
                  {pend && <span className="absolute right-3 top-3 size-2 rounded-full bg-laton" title="Hay reservas por confirmar" />}
                </button>
              </li>
            );
          })}
        </ol>
      </div>

      {/* Agenda del día */}
      <section className="rounded-3xl border border-borde bg-superficie">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-borde px-5 py-4 sm:px-6">
          <div>
            <h2 className="font-display text-2xl text-tinta">{mayuscula(fmt(dia, { weekday: "long", day: "numeric", month: "long" }))}</h2>
            <p className="mt-0.5 flex items-center gap-1.5 text-sm text-tenue">
              <Icono id="reloj" className="size-4" />
              {horario ? `La biblioteca atiende de ${hh(horario[0])} a ${hh(horario[1])}` : "La biblioteca está cerrada"}
              {horario && <span className="hidden sm:inline">· Sala de Ciencias solo en la mañana</span>}
            </p>
          </div>
          <button onClick={() => setVista("semana")} className="text-sm text-verde underline-offset-4 hover:underline">
            Ver la semana completa
          </button>
        </header>

        {delDia.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <p className="font-display text-2xl text-tinta">{filtro === "pendiente" ? "Nada por confirmar" : "Día libre"}</p>
            <p className="mx-auto mt-2 max-w-sm text-sm text-tenue">
              Cuando un alumno reserve un libro o un espacio con Palma, aparecerá aquí para que lo confirmes.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-borde">
            {FRANJAS.map((fr) => {
              const aqui = delDia.filter((r) => r.hora >= fr.desde && r.hora < fr.hasta);
              if (!aqui.length) return null;
              return (
                <div key={fr.nombre} className="px-5 py-5 sm:px-6">
                  <p className="mb-3 font-mono text-[11px] uppercase tracking-[0.2em] text-tenue">{fr.nombre}</p>
                  <ul className="space-y-3">
                    {aqui.map((r) => <Tarjeta key={r.id} r={r} onCambiar={cambiar} />)}
                  </ul>
                </div>
              );
            })}
          </div>
        )}
      </section>
      </>)}
    </div>
  );
}

const corto = (r: Reserva) =>
  r.tipo === "libro" ? r.recurso_nombre : (r.recurso_nombre.split(" · ")[1] ?? r.recurso_nombre).replace(/\s*\(.*\)$/, "");
const BARRA: Record<Estado, string> = {
  pendiente: "border-l-laton bg-laton/20", confirmada: "border-l-verde bg-verde/15",
  atendida: "border-l-tenue/60 bg-tenue/12", cancelada: "border-l-red-500/60 bg-red-500/8 line-through opacity-70",
};

/** Vista de la semana: columnas por día y filas por hora, sobre el horario oficial de la biblioteca. */
function Calendario({ semana, fechas, hoy, filtro, onAbrirDia }: {
  semana: Semana; fechas: string[]; hoy: string; filtro: Filtro; onAbrirDia: (f: string) => void;
}) {
  const rangos = Object.values(semana.horario);
  const desdeH = Math.min(...rangos.map(([a]) => a));
  const hastaH = Math.max(...rangos.map(([, c]) => c));
  const horas = Array.from({ length: hastaH - desdeH }, (_, i) => desdeH + i);
  const ahoraH = Number(new Intl.DateTimeFormat("en-US", { timeZone: "America/Lima", hour: "numeric", hourCycle: "h23" }).format(new Date()));
  const visibles = semana.reservas.filter((r) => filtro === "todas" || (filtro === "pendiente" ? r.estado === "pendiente" : r.estado !== "cancelada"));

  return (
    <section className="overflow-hidden rounded-3xl border border-borde bg-superficie">
      <div className="overflow-x-auto">
        <div className="grid min-w-[760px] grid-cols-[4rem_repeat(6,minmax(0,1fr))]">
          {/* Cabecera: un botón por día */}
          <div className="border-b border-borde" />
          {fechas.map((f, i) => {
            const n = visibles.filter((r) => r.fecha === f).length;
            return (
              <button key={f} onClick={() => onAbrirDia(f)}
                className={`border-b border-l border-borde px-3 py-3 text-left transition hover:bg-verde/5 ${f < hoy ? "opacity-55" : ""}`}>
                <span className="flex items-center gap-1.5 text-xs text-tenue">
                  {DIAS[i]}
                  {f === hoy && <span className="rounded-full bg-verde px-1.5 py-px text-[10px] font-medium text-white">hoy</span>}
                </span>
                <span className="mt-0.5 flex items-baseline justify-between gap-2">
                  <span className={`font-display text-2xl leading-none ${f === hoy ? "text-verde" : "text-tinta"}`}>{fmt(f, { day: "numeric" })}</span>
                  <span className="text-[11px] text-tenue">{n ? `${n} ${n === 1 ? "reserva" : "reservas"}` : "libre"}</span>
                </span>
              </button>
            );
          })}

          {/* Una fila por hora */}
          {horas.map((h) => (
            <div key={h} className="contents">
              <div className="border-t border-borde/70 pr-2 pt-1.5 text-right font-mono text-[11px] text-tenue">{hh(h)}</div>
              {fechas.map((f, i) => {
                const rango = semana.horario[String(i)];
                const abierto = rango && h >= rango[0] && h < rango[1];
                const pasado = f < hoy || (f === hoy && h <= ahoraH);
                const aqui = visibles.filter((r) => r.fecha === f && r.hora === h);
                return (
                  <div key={f} className={`relative min-h-12 border-l border-t border-borde/70 p-1 ${abierto ? (pasado ? "bg-papel/50" : "") : "bg-papel"}`}>
                    {!abierto && rango && h === rango[1] && <span className="absolute inset-x-0 top-1.5 text-center text-[10px] text-tenue">Cerrado</span>}
                    <div className="space-y-1">
                      {aqui.slice(0, 2).map((r) => (
                        <button key={r.id} onClick={() => onAbrirDia(f)} title={`${hh(r.hora)} · ${r.recurso_nombre} · ${ETIQUETA[r.estado].texto}`}
                          className={`aparecer block w-full rounded-md border-l-[3px] px-1.5 py-1 text-left text-[11px] leading-tight text-tinta transition hover:brightness-95 ${BARRA[r.estado]}`}>
                          <span className="block truncate font-medium">{corto(r)}</span>
                          <span className="block truncate text-tenue">{ETIQUETA[r.estado].texto}</span>
                        </button>
                      ))}
                      {aqui.length > 2 && (
                        <button onClick={() => onAbrirDia(f)} className="w-full text-left text-[11px] text-verde hover:underline">+{aqui.length - 2} más</button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-borde px-5 py-3 text-xs text-tenue">
        <span>Toca una reserva o un día para ver los datos del alumno y confirmar.</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-laton" />Por confirmar</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-verde" />Confirmada</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-tenue/50" />Ya vino</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm border border-borde bg-papel" />Cerrado</span>
      </p>
    </section>
  );
}

function Tarjeta({ r, onCambiar }: { r: Reserva; onCambiar: (r: Reserva, e: Estado) => void }) {
  const [que, donde] = r.tipo === "libro" ? [r.recurso_nombre, "Libro para recoger en el mostrador"] : r.recurso_nombre.split(" · ");
  const et = ETIQUETA[r.estado];
  return (
    <li className={`flex flex-col gap-4 rounded-2xl border border-borde bg-papel p-4 sm:flex-row sm:items-center ${r.estado === "cancelada" ? "opacity-60" : ""}`}>
      <div className="flex items-center gap-4 sm:w-28 sm:shrink-0 sm:flex-col sm:items-start sm:gap-0">
        <p className="font-display text-3xl leading-none text-tinta">{hh(r.hora)}</p>
        <p className="text-xs text-tenue sm:mt-1">hasta las {hh(r.hora + 1)}</p>
      </div>

      <div className="flex min-w-0 flex-1 items-start gap-3">
        <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${r.tipo === "libro" ? "bg-laton/15 text-laton" : "bg-verde/10 text-verde"}`}>
          <Icono id={r.tipo === "libro" ? "buscar_contexto_urp" : "reservar"} className="size-5" />
        </span>
        <div className="min-w-0">
          <p className="truncate font-medium text-tinta">{que}</p>
          <p className="truncate text-sm text-tenue">{donde ?? ""}</p>
          <p className="mt-1.5 truncate text-sm text-tinta/80">
            Alumno <span className="font-mono">{r.codigo_alumno}</span> · {r.correo}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 sm:justify-end">
        <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${et.clase}`}>{et.texto}</span>
        {r.estado === "pendiente" && <Boton principal onClick={() => onCambiar(r, "confirmada")}>Confirmar</Boton>}
        {r.estado === "confirmada" && <Boton principal onClick={() => onCambiar(r, "atendida")}>Ya vino</Boton>}
        {(r.estado === "pendiente" || r.estado === "confirmada") && <Boton onClick={() => onCambiar(r, "cancelada")}>Cancelar</Boton>}
        {r.estado === "cancelada" && <Boton onClick={() => onCambiar(r, "pendiente")}>Reactivar</Boton>}
        {r.estado === "atendida" && <Boton onClick={() => onCambiar(r, "confirmada")}>Deshacer</Boton>}
      </div>
    </li>
  );
}

function Boton({ principal = false, onClick, children }: { principal?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick}
      className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition ${principal ? "bg-verde text-white hover:bg-verde-vivo" : "text-tenue hover:bg-red-500/10 hover:text-red-700 dark:hover:text-red-300"}`}>
      {children}
    </button>
  );
}

function Resumen({ etiqueta, valor, acento = false, activo = false, onClick }: {
  etiqueta: string; valor: number; acento?: boolean; activo?: boolean; onClick?: () => void;
}) {
  const contenido = (
    <>
      <p className="text-xs text-tenue">{etiqueta}</p>
      <p className={`mt-1 font-display text-3xl leading-none sm:text-4xl ${acento && valor > 0 ? "text-laton" : "text-tinta"}`}>{valor}</p>
    </>
  );
  const clase = `rounded-2xl border p-4 text-left transition ${activo ? "border-laton bg-laton/10" : "border-borde bg-superficie"}`;
  return onClick ? (
    <button onClick={onClick} aria-pressed={activo} className={`${clase} hover:border-laton/60`}>{contenido}</button>
  ) : (
    <div className={clase}>{contenido}</div>
  );
}
