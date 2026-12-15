import type { NextConfig } from "next";

// Cache Components (on in the default template) is left off: nearly every page here depends
// on who is logged in, so there is little to cache and a lot to get wrong.
const nextConfig: NextConfig = {
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        // Other sites can't show ours in a frame and trick people into clicking (clickjacking).
        { key: "X-Frame-Options", value: "DENY" },
        // Browsers must not guess a file's type and run something as a script.
        { key: "X-Content-Type-Options", value: "nosniff" },
        // Links to other sites don't reveal which page the reader came from.
        { key: "Referrer-Policy", value: "same-origin" },
      ],
    },
  ],
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
};

export default nextConfig;
