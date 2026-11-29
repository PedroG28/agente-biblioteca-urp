import { API_URL } from "../lib/palma";

export class ErrorApi extends Error {
  constructor(public estado: number, mensaje: string) {
    super(mensaje);
  }
}

/** fetch al backend con el token del administrador; lanza ErrorApi con el detalle que devuelve FastAPI. */
export async function pedirAdmin<T>(ruta: string, token: string | null, init: RequestInit = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`${API_URL}${ruta}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
  } catch {
    throw new ErrorApi(0, "No hay conexión con el servidor. ¿Está corriendo el backend?");
  }
  if (!r.ok) {
    const cuerpo = await r.json().catch(() => null);
    const detalle = typeof cuerpo?.detail === "string" ? cuerpo.detail : `Error ${r.status}`;
    throw new ErrorApi(r.status, detalle);
  }
  return r.json();
}
