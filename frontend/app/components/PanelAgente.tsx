"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { type Mensaje, type Palma, seccionesCitadas } from "../lib/palma";
import { HERRAMIENTAS, Icono, nombreHerramienta } from "./herramientas";
import { Nucleo, RedFila, RedRadial, textoEstado } from "./RedAgente";

type Props = {
  palma: Palma;
  onCerrar?: () => void; // solo en móvil (panel a pantalla completa)
  onVerEnPortal: (m: Mensaje) => void;
  onRespuesta?: (m: Mensaje) => void;
};

const nombreFuente = (f: string) =>
  f === "catalogo_urp.db"
    ? "Catálogo interno URP"
    : f.replace(/_urp\.txt$|\.txt$/, "").replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

const fechaRelativa = (iso: string) => {
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return "ahora";
  if (min < 60) return `hace ${min} min`;
  if (min < 1440) return `hace ${Math.round(min / 60)} h`;
  return new Date(iso).toLocaleDateString("es-PE", { day: "numeric", month: "short" });
};

export default function PanelAgente({ palma, onCerrar, onVerEnPortal, onRespuesta }: Props) {
  const { mensajes, cargando, conexion, estado, ultima, sesiones, sesionId } = palma;
  const [vista, setVista] = useState<"chat" | "historial">("chat");
  const [texto, setTexto] = useState("");
  const finRef = useRef<HTMLDivElement>(null);
  const campoRef = useRef<HTMLTextAreaElement>(null);
  const usadas = ultima?.tools ?? [];

  useEffect(() => {
    if (mensajes.length) finRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [mensajes, cargando]);

  async function enviar(pregunta: string) {
    if (!pregunta.trim() || cargando) return;
    setTexto("");
    setVista("chat");
    const m = await palma.enviar(pregunta);
    if (m) onRespuesta?.(m);
    campoRef.current?.focus();
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    enviar(texto);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      enviar(texto);
    }
  }

  return (
    <div className="flex h-full flex-col bg-papel">
      {/* Identidad del agente */}
      <header className="escenario shrink-0 text-white">
        <div className="flex items-center justify-between gap-3 px-5 pt-4">
          <div className="flex items-center gap-3">
            <Nucleo pensando={estado === "pensando"} tam="size-11" sello="size-8" />
            <div>
              <p className="font-display text-3xl leading-none">Palma</p>
              <p className="mt-1 flex items-center gap-1.5 text-xs text-white/75" aria-live="polite">
                <span className={`size-1.5 rounded-full ${estado === "pensando" ? "animate-pulse bg-brillo" : estado === "respondio" ? "bg-brillo" : conexion.estado === "sin_conexion" ? "bg-red-400" : "bg-white/50"}`} />
                {conexion.estado === "sin_conexion" && estado === "listo" ? "Sin conexión con el servidor" : textoEstado(estado, usadas)}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button onClick={() => { palma.nueva(); setVista("chat"); campoRef.current?.focus(); }}
              disabled={cargando || mensajes.length === 0} title="Nueva conversación" aria-label="Nueva conversación"
              className="grid size-9 place-items-center rounded-full text-white/80 transition hover:bg-white/10 hover:text-white disabled:opacity-35">
              <Icono id="nuevo" className="size-[18px]" />
            </button>
            {onCerrar && (
              <button onClick={onCerrar} aria-label="Cerrar panel de Palma"
                className="grid size-9 place-items-center rounded-full text-white/80 transition hover:bg-white/10 hover:text-white lg:hidden">
                <Icono id="cerrar" className="size-[18px]" />
              </button>
            )}
          </div>
        </div>

        {mensajes.length === 0 && vista === "chat" ? (
          <div className="flex justify-center py-2">
            <RedRadial estado={estado} usadas={usadas} tam={280} />
          </div>
        ) : (
          <div className="px-5 pt-4">
            <RedFila estado={estado} usadas={usadas} />
          </div>
        )}

        <nav className="mt-3 flex gap-1 px-4" aria-label="Vistas del panel">
          {(["chat", "historial"] as const).map((v) => (
            <button key={v} onClick={() => setVista(v)} aria-current={vista === v ? "page" : undefined}
              className={`rounded-t-xl px-4 py-2 text-sm transition ${vista === v ? "bg-papel font-medium text-tinta" : "text-white/70 hover:text-white"}`}>
              {v === "chat" ? "Conversación" : `Historial${sesiones.length ? ` · ${sesiones.length}` : ""}`}
            </button>
          ))}
        </nav>
      </header>

      <main className="min-h-0 flex-1 overflow-y-auto" aria-live="polite">
        {vista === "historial" ? (
          <Historial palma={palma} sesionId={sesionId} onAbrir={(id) => { palma.abrir(id); setVista("chat"); }} />
        ) : mensajes.length === 0 ? (
          <Sugerencias onElegir={enviar} deshabilitado={cargando} />
        ) : (
          <ol className="space-y-6 px-5 py-5">
            {mensajes.map((m, i) => (
              <li key={i} className="aparecer">
                {m.rol === "usuario" ? <MensajeUsuario texto={m.texto} /> : <MensajeAgente m={m} onVerEnPortal={onVerEnPortal} />}
              </li>
            ))}
            {cargando && (
              <li className="aparecer flex items-center gap-3">
                <Nucleo pensando />
                <div>
                  <p className="text-sm font-medium text-tinta">Palma está pensando</p>
                  <p className="brillo-texto text-xs">Eligiendo herramientas y consultando fuentes…</p>
                </div>
              </li>
            )}
            <div ref={finRef} />
          </ol>
        )}
      </main>

      <form onSubmit={onSubmit} className="shrink-0 border-t border-borde p-3">
        <div className="flex items-end gap-2 rounded-2xl border border-borde bg-superficie p-1.5 pl-4 transition focus-within:border-verde">
          <textarea ref={campoRef} value={texto} onChange={(e) => setTexto(e.target.value)} onKeyDown={onKeyDown}
            rows={1} maxLength={2000} placeholder="Pregúntale a Palma…" aria-label="Escribe tu pregunta"
            className="field-sizing-content max-h-32 min-h-10 flex-1 resize-none bg-transparent py-2 text-[15px] text-tinta outline-none placeholder:text-tenue" />
          <button type="submit" disabled={cargando || !texto.trim()} aria-label="Enviar"
            className="grid size-10 shrink-0 place-items-center rounded-xl bg-verde text-white transition hover:bg-verde-vivo disabled:bg-borde disabled:text-tenue">
            <Icono id="enviar" className="size-[18px]" />
          </button>
        </div>
        <p className="mt-1.5 text-center text-[10.5px] text-tenue">
          Palma puede equivocarse: confirma lo importante en la biblioteca.
        </p>
      </form>
    </div>
  );
}

function Sugerencias({ onElegir, deshabilitado }: { onElegir: (p: string) => void; deshabilitado: boolean }) {
  return (
    <div className="px-5 py-5">
      <p className="text-sm text-tenue">
        Soy el agente de la Biblioteca Central. Consulto reglamentos, reviso el catálogo, calculo multas y gestiono
        reservas. Prueba con:
      </p>
      <ul className="mt-4 space-y-2">
        {HERRAMIENTAS.map((h) => (
          <li key={h.id}>
            <button onClick={() => onElegir(h.ejemplo)} disabled={deshabilitado}
              className="group flex w-full items-start gap-3 rounded-xl border border-borde bg-superficie p-3 text-left transition hover:border-verde disabled:opacity-50">
              <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-verde/10 text-verde transition group-hover:bg-verde group-hover:text-white">
                <Icono id={h.id} className="size-4" />
              </span>
              <span className="min-w-0">
                <span className="block text-xs font-semibold text-tinta">{h.nombre}</span>
                <span className="block text-[13px] leading-snug text-tinta/80">{h.ejemplo}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Historial({ palma, sesionId, onAbrir }: { palma: Palma; sesionId: string | null; onAbrir: (id: string) => void }) {
  if (palma.sesiones.length === 0)
    return <p className="px-5 py-8 text-center text-sm text-tenue">Aún no tienes conversaciones guardadas.</p>;
  return (
    <ul className="space-y-1 p-3">
      {palma.sesiones.map((s) => (
        <li key={s.id} className={`group flex items-center gap-2 rounded-xl pr-1 transition ${s.id === sesionId ? "bg-verde/10" : "hover:bg-superficie"}`}>
          <button onClick={() => onAbrir(s.id)} className="min-w-0 flex-1 px-3 py-2.5 text-left">
            <span className="block truncate text-sm text-tinta">{s.titulo}</span>
            <span className="block text-xs text-tenue">
              {fechaRelativa(s.actualizada)} · {s.turnos} {s.turnos === 1 ? "pregunta" : "preguntas"}
            </span>
          </button>
          <button onClick={() => palma.borrar(s.id)} aria-label={`Eliminar conversación: ${s.titulo}`}
            className="grid size-8 shrink-0 place-items-center rounded-lg text-tenue opacity-0 transition hover:bg-red-500/10 hover:text-red-600 focus:opacity-100 group-hover:opacity-100">
            <Icono id="borrar" className="size-4" />
          </button>
        </li>
      ))}
    </ul>
  );
}

function MensajeUsuario({ texto }: { texto: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[88%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-verde-900 px-4 py-2.5 text-[15px] text-white">
        {texto}
      </p>
    </div>
  );
}

function MensajeAgente({ m, onVerEnPortal }: { m: Mensaje; onVerEnPortal: (m: Mensaje) => void }) {
  const tools = [...new Set(m.tools ?? [])];
  const rag = (m.fuentes ?? []).filter((f) => f.similitud !== undefined);
  const otras = (m.fuentes ?? []).filter((f) => f.similitud === undefined);
  const enPortal = (m.materiales?.length ?? 0) > 0 || seccionesCitadas(m).size > 0;

  return (
    <div>
      <p className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[11px] text-tenue">
        <span className="font-semibold text-tinta">Palma</span>
        {tools.map((t, i) => (
          <span key={t} className="flex items-center gap-1.5">
            <span aria-hidden="true" className="text-tenue/60">{i === 0 ? "·" : "→"}</span>
            <span className="flex items-center gap-1 rounded-full bg-verde/10 px-2 py-0.5 font-mono text-verde">
              <Icono id={t} className="size-3" />
              {nombreHerramienta(t)}
            </span>
          </span>
        ))}
        {m.latencia_ms != null && <span className="font-mono">· {(m.latencia_ms / 1000).toFixed(1)} s</span>}
      </p>

      <div className={`markdown mt-1.5 text-[15px] leading-relaxed ${m.error ? "rounded-xl border border-red-300 bg-red-50 p-3 text-red-900 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200" : "text-tinta"}`}>
        <ReactMarkdown>{m.texto}</ReactMarkdown>
      </div>

      {(enPortal || rag.length + otras.length > 0) && (
        <div className="mt-3 flex flex-wrap items-start gap-2">
          {enPortal && (
            <button onClick={() => onVerEnPortal(m)}
              className="flex items-center gap-1.5 rounded-full bg-verde px-3 py-1 text-xs font-medium text-white transition hover:bg-verde-vivo">
              <Icono id="portal" className="size-3.5" />
              Ver en el portal
            </button>
          )}
          {rag.length + otras.length > 0 && (
            <details className="group min-w-0 flex-1 basis-full rounded-xl border border-borde bg-superficie">
              <summary className="flex cursor-pointer list-none items-center justify-between px-3 py-2 text-xs text-tenue">
                <span><span className="font-semibold text-tinta">Fuentes</span> · {rag.length + otras.length}</span>
                <span className="transition group-open:rotate-180" aria-hidden="true">⌄</span>
              </summary>
              <ul className="space-y-2.5 border-t border-borde px-3 py-2.5">
                {rag.map((f, j) => (
                  <li key={j} className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 text-xs">
                    <span className="truncate text-tinta">
                      {nombreFuente(f.fuente)} <span className="font-mono text-tenue">· {f.seccion?.replace(/_/g, " ").toLowerCase()}</span>
                    </span>
                    <span className="font-mono text-verde" title="Similitud semántica (coseno)">{Math.round(f.similitud! * 100)}%</span>
                    <span className="col-span-2 h-1 overflow-hidden rounded-full bg-borde">
                      <span className="block h-full rounded-full bg-verde-vivo" style={{ width: `${Math.round(f.similitud! * 100)}%` }} />
                    </span>
                  </li>
                ))}
                {otras.map((f, j) => (
                  <li key={`o${j}`} className="text-xs text-tinta">
                    {nombreFuente(f.fuente)}
                    {f.seccion && <span className="font-mono text-tenue"> · {f.seccion.replace(/_/g, " ").toLowerCase()}</span>}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </div>
  );
}
