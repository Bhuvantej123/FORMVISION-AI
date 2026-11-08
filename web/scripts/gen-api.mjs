// Regenerate web/openapi.json from the Flask code, then the TypeScript types from that document.
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const root = join(web, "..");
const python = [join(root, ".venv", "Scripts", "python.exe"), join(root, ".venv", "bin", "python")].find(existsSync);
if (!python) throw new Error("Python environment not found. Create .venv first.");

execFileSync(python, [join(root, "scripts", "export_openapi.py")], { stdio: "inherit", cwd: root });
execFileSync(process.execPath, [join(web, "node_modules", "openapi-typescript", "bin", "cli.js"), "openapi.json", "-o", "src/api/schema.d.ts"], { stdio: "inherit", cwd: web });
