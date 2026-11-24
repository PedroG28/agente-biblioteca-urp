"use client";

import Image from "next/image";
import type { EstadoAgente } from "../lib/palma";
import { HERRAMIENTAS, Icono } from "./herramientas";

type Props = { estado: EstadoAgente; usadas: string[]; resaltada?: string | null };

export function textoEstado(estado: EstadoAgente, usadas: string[]) {
  if (estado === "pensando") return "Analizando tu consulta…";
  if (estado === "respondio") {
    const n = new Set(usadas).size;
    return n === 0 ? "Respondió sin usar herramientas" : `Usó ${n} herramienta${n > 1 ? "s" : ""}`;
  }
  return "Listo para ayudarte";
}

export function Nucleo({ pensando, tam = "size-9", sello = "size-6" }: { pensando: boolean; tam?: string; sello?: string }) {
  return (
    <span className={`nucleo relative grid shrink-0 place-items-center rounded-full ${tam} ${pensando ? "nucleo-pensando" : ""}`}>
      <span className="anillo absolute inset-[-5px] rounded-full" aria-hidden="true" />
      <Image src="/urp-sello-blanco.png" alt="" width={150} height={148} className={sello} />
    </span>
  );
}

/** Red radial: el sello URP al centro y las 6 herramientas alrededor. */
export function RedRadial({ estado, usadas, resaltada, tam = 300 }: Props & { tam?: number }) {
  const activas = [...new Set(usadas)];
  const pensando = estado === "pensando";
  const centro = tam / 2;
  const radio = tam * 0.39;
  const pos = (i: number) => {
    const a = ((-90 + i * 60) * Math.PI) / 180;
    return { x: centro + radio * Math.cos(a), y: centro + radio * Math.sin(a) };
  };

  return (
    <div className="relative" style={{ width: tam, height: tam }}>
      <svg width={tam} height={tam} className="absolute inset-0" aria-hidden="true">
        <circle cx={centro} cy={centro} r={radio} className="fill-none stroke-white/10" strokeDasharray="2 6" />
        {HERRAMIENTAS.map((h, i) => {
          const p = pos(i);
          const on = estado === "respondio" && activas.includes(h.id);
          return (
            <line key={h.id} x1={centro} y1={centro} x2={p.x} y2={p.y} style={{ animationDelay: `${i * 90}ms` }}
              className={`conexion ${on ? "conexion-activa" : ""} ${pensando ? "conexion-pensando" : ""}`} />
          );
        })}
      </svg>
      <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
        <Nucleo pensando={pensando} tam="size-28" sello="size-[88px]" />
      </div>
      {HERRAMIENTAS.map((h, i) => {
        const p = pos(i);
        const on = estado === "respondio" && activas.includes(h.id);
        const foco = resaltada === h.id;
        return (
          <div key={h.id} className="absolute flex w-28 -translate-x-1/2 -translate-y-1/2 flex-col items-center gap-1.5"
            style={{ left: p.x, top: p.y }}>
            <span
              className={`nodo grid size-12 place-items-center rounded-full ${on ? "nodo-activo" : ""} ${foco ? "nodo-foco" : ""} ${pensando ? "nodo-pensando" : ""}`}
              style={{ transitionDelay: on ? `${activas.indexOf(h.id) * 140}ms` : "0ms", animationDelay: `${i * 160}ms` }}>
              <Icono id={h.id} />
            </span>
            <span className={`text-[11px] font-medium tracking-wide transition-colors ${on || foco ? "text-white" : "text-white/55"}`}>
              {h.nombre}
            </span>
          </div>
        );
      })}
    </div>
  );
}

/** Versión compacta: las 6 herramientas en fila (durante la conversación). */
export function RedFila({ estado, usadas }: Props) {
  const activas = new Set(usadas);
  const pensando = estado === "pensando";
  return (
    <ul className="flex items-center gap-1.5" aria-label="Herramientas del agente">
      {HERRAMIENTAS.map((h, i) => {
        const on = estado === "respondio" && activas.has(h.id);
        return (
          <li key={h.id} title={h.nombre}
            className={`nodo grid size-8 place-items-center rounded-full ${on ? "nodo-activo" : ""} ${pensando ? "nodo-pensando" : ""}`}
            style={{ animationDelay: `${i * 160}ms` }}>
            <Icono id={h.id} className="size-4" />
            <span className="sr-only">{h.nombre}{on ? " (usada)" : ""}</span>
          </li>
        );
      })}
    </ul>
  );
}
