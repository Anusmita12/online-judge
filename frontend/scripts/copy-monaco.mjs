// Copies the editor into public/, so the browser loads it from us. By default it comes from
// a CDN: that fails offline, and runs someone else's copy of the code on our pages.
import { cpSync, rmSync } from "node:fs";

rmSync("public/monaco", { recursive: true, force: true });
cpSync("node_modules/monaco-editor/min/vs", "public/monaco/vs", { recursive: true });
