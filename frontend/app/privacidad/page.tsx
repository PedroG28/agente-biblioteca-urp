import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Política de privacidad · Palma, Biblioteca URP" };

const SECCIONES: [string, string][] = [
  ["Qué es Palma",
    "Palma es un agente inteligente creado como proyecto académico del curso Redes Neuronales Artificiales de la " +
    "Universidad Ricardo Palma. No es un servicio oficial de la universidad."],
  ["Qué datos usamos",
    "Los mensajes que escribes en el chat y, si haces una reserva, tu correo institucional (@urp.edu.pe), tu código " +
    "de alumno y tu nombre. Se guardan en la base de datos del proyecto solo para responderte, registrar la reserva " +
    "y mostrar métricas de uso en el panel administrativo."],
  ["Con quién se comparten",
    "Tus mensajes se envían a la API de Google Gemini para generar las respuestas. No vendemos ni compartimos tus " +
    "datos con nadie más."],
  ["Permiso de Gmail",
    "La cuenta de correo del proyecto autoriza a Palma únicamente a enviar correos (permiso gmail.send) para " +
    "confirmar reservas. Palma no lee, modifica ni borra correos de ninguna cuenta."],
  ["Cuánto tiempo se guardan",
    "Los datos se conservan mientras dure el proyecto del curso y se eliminan al terminarlo. Puedes pedir que " +
    "borremos tus datos antes escribiendo al correo de contacto."],
  ["Contacto", "agente.biblioteca.urp@gmail.com"],
];

export default function Privacidad() {
  return (
    <main className="mx-auto max-w-2xl px-6 py-16 text-[#1f2a24]">
      <h1 className="text-3xl font-semibold">Política de privacidad</h1>
      <p className="mt-2 text-sm text-[#5b6b63]">Palma · Agente de la Biblioteca URP — diciembre de 2026</p>
      {SECCIONES.map(([titulo, texto]) => (
        <section key={titulo} className="mt-8">
          <h2 className="text-lg font-semibold">{titulo}</h2>
          <p className="mt-2 leading-relaxed text-[#3d4a43]">{texto}</p>
        </section>
      ))}
      <Link href="/" className="mt-12 inline-block text-sm font-medium text-[#0b6b3a] underline">Volver al portal</Link>
    </main>
  );
}
