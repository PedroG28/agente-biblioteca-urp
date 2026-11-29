import type { Metadata } from "next";
import Admin from "./Admin";

export const metadata: Metadata = {
  title: "Panel administrativo · Biblioteca URP",
  robots: { index: false, follow: false },
};

export default function PaginaAdmin() {
  return <Admin />;
}
