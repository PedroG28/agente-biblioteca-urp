"use client";

import { useState } from "react";
import { type Mensaje, seccionesCitadas, usePalma } from "../lib/palma";
import PanelAgente from "./PanelAgente";
import Portal from "./Portal";
import { Nucleo } from "./RedAgente";

/** Portal de la biblioteca + Palma en un panel lateral que actúa sobre la página. */
export default function App() {
  const palma = usePalma();
  const [panelMovil, setPanelMovil] = useState(false);
  const [foco, setFoco] = useState<{ id: string; n: number } | null>(null);

  // A qué parte del portal llevar al usuario según lo que hizo el agente.
  function verEnPortal(m: Mensaje, cerrarPanel = true) {
    const destino = m.materiales?.length ? "catalogo" : [...seccionesCitadas(m)][0];
    if (destino) setFoco({ id: destino, n: Date.now() });
    if (cerrarPanel) setPanelMovil(false);
  }

  // En escritorio el portal reacciona solo; en móvil el panel cubre la pantalla y se usa "Ver en el portal".
  function alResponder(m: Mensaje) {
    if (window.matchMedia("(min-width: 1024px)").matches) verEnPortal(m, false);
  }

  async function preguntarDesdePortal(texto: string) {
    setPanelMovil(true);
    const m = await palma.enviar(texto);
    if (m) alResponder(m);
  }

  return (
    <div className="lg:flex lg:h-dvh">
      <div className="lg:min-w-0 lg:flex-1 lg:overflow-y-auto">
        <Portal metricas={palma.metricas} materiales={palma.ultima?.materiales ?? []}
          secciones={seccionesCitadas(palma.ultima)} foco={foco} onPreguntar={preguntarDesdePortal} ocupado={palma.cargando} />
      </div>

      <aside aria-label="Palma, agente de la biblioteca"
        className={`${panelMovil ? "fixed inset-0 z-50 flex" : "hidden"} flex-col lg:static lg:z-auto lg:flex lg:h-dvh lg:w-[440px] lg:shrink-0 lg:border-l lg:border-borde`}>
        <PanelAgente palma={palma} onCerrar={() => setPanelMovil(false)} onVerEnPortal={verEnPortal} onRespuesta={alResponder} />
      </aside>

      {!panelMovil && (
        <button onClick={() => setPanelMovil(true)}
          className="escenario fixed bottom-4 right-4 z-40 flex items-center gap-3 rounded-full py-2 pl-2 pr-5 text-white shadow-[0_12px_30px_-8px_rgb(15_58_37/0.6)] lg:hidden">
          <Nucleo pensando={palma.cargando} tam="size-10" sello="size-7" />
          <span className="text-left leading-tight">
            <span className="block font-display text-xl">Palma</span>
            <span className="block text-[11px] text-white/75">{palma.cargando ? "Pensando…" : "Pregúntame algo"}</span>
          </span>
        </button>
      )}
    </div>
  );
}
