import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Portadas de libros desde Open Library (se sirven sin optimizar: redirigen a archive.org).
  images: { remotePatterns: [new URL("https://covers.openlibrary.org/b/**")] },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
