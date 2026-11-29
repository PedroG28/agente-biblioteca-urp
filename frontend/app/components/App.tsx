"use client";

import { useEffect, useRef, useState } from "react";
import { type Mensaje, seccionesCitadas, usePalma } from "../lib/palma";
import PanelAgente from "./PanelAgente";
import Portal from "./Portal";
import { Nucleo } from "./RedAgente";

/** Portal de la biblioteca + Palma como chatbot flotante que actúa sobre la página. */
export default function App() {
  const palma = usePalma();
  const [abierto, setAbierto] = useState(false);
  const [foco, setFoco] = useState<{ id: string; n: number } | null>(null);

  // A qué parte del portal llevar al usuario según lo que hizo el agente.
  function verEnPortal(m: Mensaje, cerrarChat = true) {
    const destino = m.materiales?.length ? "catalogo" : [...seccionesCitadas(m)][0];
    if (destino) setFoco({ id: destino, n: Date.now() });
    if (cerrarChat) setAbierto(false);
  }

  // En escritorio el chat no tapa toda la página, así que el portal reacciona solo;
  // en móvil el chat es pantalla completa y se usa "Ver en el portal".
  function alResponder(m: Mensaje) {
    if (window.matchMedia("(min-width: 1024px)").matches) verEnPortal(m, false);
  }

  // La rueda del mouse sobre el chat solo desplaza el chat: nunca arrastra la página de atrás,
  // ni al llegar al final de los mensajes ni sobre la cabecera o el cuadro de texto.
  const chatRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const chat = chatRef.current;
    if (!abierto || !chat) return;
    const alGirar = (e: WheelEvent) => {
      for (let el = e.target as HTMLElement | null; el && el !== chat; el = el.parentElement) {
        const puedeBajar = e.deltaY > 0 && el.scrollTop + el.clientHeight < el.scrollHeight - 1;
        const puedeSubir = e.deltaY < 0 && el.scrollTop > 0;
        if (el.scrollHeight > el.clientHeight && (puedeBajar || puedeSubir)) return; // ese elemento se desplaza
      }
      e.preventDefault();
    };
    chat.addEventListener("wheel", alGirar, { passive: false });
    return () => chat.removeEventListener("wheel", alGirar);
  }, [abierto]);

  async function preguntarDesdePortal(texto: string) {
    setAbierto(true);
    const m = await palma.enviar(texto);
    if (m) alResponder(m);
  }

  return (
    <>
      <Portal metricas={palma.metricas} materiales={palma.ultima?.materiales ?? []}
        secciones={seccionesCitadas(palma.ultima)} foco={foco} onPreguntar={preguntarDesdePortal} ocupado={palma.cargando} />

      {abierto && (
        <section ref={chatRef} role="dialog" aria-label="Chat con Palma, agente de la biblioteca"
          className="aparecer fixed inset-0 z-50 flex flex-col overflow-hidden overscroll-contain bg-papel sm:inset-auto sm:bottom-24 sm:right-5 sm:h-[min(640px,calc(100dvh-8rem))] sm:w-[400px] sm:rounded-3xl sm:border sm:border-borde sm:shadow-[0_24px_60px_-16px_rgb(15_58_37/0.55)]">
          <PanelAgente palma={palma} onCerrar={() => setAbierto(false)} onVerEnPortal={verEnPortal} onRespuesta={alResponder} />
        </section>
      )}

      <button onClick={() => setAbierto((a) => !a)} aria-expanded={abierto}
        aria-label={abierto ? "Cerrar el chat de Palma" : "Abrir el chat de Palma"}
        className={`escenario fixed bottom-5 right-5 z-40 items-center gap-3 rounded-full py-2 pl-2 text-white shadow-[0_12px_30px_-8px_rgb(15_58_37/0.6)] transition hover:scale-[1.03] ${abierto ? "hidden pr-2 sm:flex" : "flex pr-5"}`}>
        <Nucleo pensando={palma.cargando} tam="size-11" sello="size-8" />
        {!abierto && (
          <span className="text-left leading-tight">
            <span className="block text-sm font-semibold">¿Necesitas ayuda?</span>
            <span className="block text-[11px] text-white/75">{palma.cargando ? "Palma está pensando…" : "Pregúntale a Palma"}</span>
          </span>
        )}
      </button>
    </>
  );
}
