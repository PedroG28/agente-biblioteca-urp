"use client";

import { useEffect, useState } from "react";
import Login from "./Login";
import Panel from "./Panel";

export default function Admin() {
  // El token vive solo en memoria: al salir de /admin, recargar o cerrar la pestaña, la sesión se cierra.
  const [token, setToken] = useState<string | null>(null);

  // Si el navegador restaura la página desde su caché al volver con "Atrás", también se cierra.
  useEffect(() => {
    const cerrar = () => setToken(null);
    window.addEventListener("pagehide", cerrar);
    return () => window.removeEventListener("pagehide", cerrar);
  }, []);

  return token ? <Panel token={token} onSalir={() => setToken(null)} /> : <Login onEntrar={setToken} />;
}
