import type { NextConfig } from "next";

// Cache Components (on in the default template) is left off: nearly every page here depends
// on who is logged in, so there is little to cache and a lot to get wrong.
const nextConfig: NextConfig = {
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
};

export default nextConfig;
