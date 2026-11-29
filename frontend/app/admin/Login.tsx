"use client";

import Image from "next/image";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { Icono } from "../components/herramientas";
import { Nucleo } from "../components/RedAgente";
import { ErrorApi, pedirAdmin } from "./api";

export default function Login({ onEntrar }: { onEntrar: (token: string) => void }) {
  const [usuario, setUsuario] = useState("");
  const [clave, setClave] = useState("");
  const [verClave, setVerClave] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setError(null);
    try {
      const r = await pedirAdmin<{ token: string }>("/admin/login", null, {
        method: "POST",
        body: JSON.stringify({ usuario: usuario.trim(), clave }),
      });
      onEntrar(r.token);
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : "No se pudo iniciar sesión");
      setClave("");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="relative isolate grid min-h-dvh lg:grid-cols-[1.15fr_1fr]">
      {/* Lado editorial: foto de la biblioteca */}
      <section className="absolute inset-0 -z-10 overflow-hidden text-[#f6efe0] lg:relative lg:z-auto lg:flex lg:flex-col lg:justify-between lg:p-12">
        <Image src="/fotos/rotonda.jpg" alt="" fill preload sizes="(min-width: 1024px) 55vw, 100vw" className="-z-10 object-cover" />
        <div className="velo-portada absolute inset-0 -z-10" aria-hidden="true" />
        <div className="absolute inset-0 -z-10 bg-verde-900/60 lg:hidden" aria-hidden="true" />

        <Link href="/" className="hidden w-fit lg:block">
          <Image src="/urp-logo-blanco.png" alt="Universidad Ricardo Palma" width={640} height={208} className="h-10 w-auto" />
        </Link>
        <div className="hidden lg:block">
          <p className="font-mono text-[11px] uppercase tracking-[0.28em] text-laton-claro">Sistema de Bibliotecas · Acceso interno</p>
          <h1 className="mt-4 font-display text-[clamp(3.5rem,6vw,6rem)] leading-[0.92] tracking-tight [text-shadow:0_2px_30px_rgb(0_0_0/0.45)]">
            Detrás de <br />
            <em className="text-laton-claro">Palma</em>
          </h1>
          <p className="mt-6 max-w-md text-lg leading-relaxed text-[#f6efe0]/85">
            Revisa lo que preguntan los estudiantes, cómo responde el agente y el estado de la colección.
          </p>
        </div>
      </section>

      {/* Formulario */}
      <section className="flex items-center justify-center px-4 py-10 lg:bg-papel">
        <div className="aparecer w-full max-w-sm rounded-[28px] border border-white/15 bg-papel/95 p-7 shadow-[0_30px_80px_-20px_rgb(0_0_0/0.6)] backdrop-blur-xl sm:p-9 lg:border-borde lg:bg-superficie lg:shadow-[0_30px_70px_-30px_rgb(15_58_37/0.45)]">
          <div className="flex items-center gap-3">
            <Nucleo pensando={enviando} tam="size-12" sello="size-9" />
            <div>
              <p className="font-display text-3xl leading-none text-tinta">Bienvenido</p>
              <p className="mt-1 text-xs text-tenue">Panel administrativo · Biblioteca Central</p>
            </div>
          </div>

          <form onSubmit={onSubmit} className="mt-8 space-y-4">
            <Campo etiqueta="Usuario" icono="usuario">
              <input value={usuario} onChange={(e) => setUsuario(e.target.value)} required maxLength={100}
                autoComplete="username" autoFocus placeholder="admin"
                className="min-w-0 flex-1 bg-transparent py-3 text-[15px] text-tinta outline-none placeholder:text-tenue/60" />
            </Campo>
            <Campo etiqueta="Contraseña" icono="candado">
              <input type={verClave ? "text" : "password"} value={clave} onChange={(e) => setClave(e.target.value)}
                required maxLength={200} autoComplete="current-password" placeholder="••••••••"
                className="min-w-0 flex-1 bg-transparent py-3 text-[15px] text-tinta outline-none placeholder:text-tenue/60" />
              <button type="button" onClick={() => setVerClave((v) => !v)} aria-pressed={verClave}
                aria-label={verClave ? "Ocultar contraseña" : "Mostrar contraseña"}
                className={`grid size-9 shrink-0 place-items-center rounded-lg transition hover:bg-verde/10 ${verClave ? "text-verde" : "text-tenue"}`}>
                <Icono id="ojo" className="size-[18px]" />
              </button>
            </Campo>

            {error && (
              <p role="alert" className="aparecer rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200">
                {error}
              </p>
            )}

            <button type="submit" disabled={enviando || !usuario.trim() || !clave}
              className="escenario group mt-2 flex w-full items-center justify-center gap-2 rounded-2xl py-3.5 text-sm font-semibold text-white shadow-[0_14px_30px_-12px_rgb(15_58_37/0.8)] transition hover:brightness-110 disabled:opacity-60">
              {enviando ? <span className="animate-pulse">Verificando…</span> : (
                <>Ingresar <Icono id="enviar" className="size-4 transition group-hover:translate-x-0.5" /></>
              )}
            </button>
          </form>

          <Link href="/" className="mt-6 block text-center text-xs text-tenue transition hover:text-verde">← Volver al portal</Link>
        </div>
      </section>
    </main>
  );
}

function Campo({ etiqueta, icono, children }: { etiqueta: string; icono: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-medium text-tinta">{etiqueta}</span>
      <span className="flex items-center gap-2.5 rounded-2xl border border-borde bg-papel pl-3.5 pr-1.5 transition focus-within:border-verde focus-within:shadow-[0_0_0_4px_rgb(0_132_59/0.12)]">
        <Icono id={icono} className="size-[18px] shrink-0 text-tenue" />
        {children}
      </span>
    </label>
  );
}
