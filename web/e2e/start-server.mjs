// Start the real API and built frontend against a fresh, throwaway database.
import { spawn } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const root = join(web, "..");
const data = join(web, ".e2e-data");
rmSync(data, { recursive: true, force: true });

const python = [join(root, ".venv", "Scripts", "python.exe"), join(root, ".venv", "bin", "python")].find(existsSync);
const server = spawn(python, ["-m", "api", "--port", "8765"], {
  cwd: root,
  stdio: "inherit",
  env: { ...process.env, GLOG_minloglevel: "2", FORMVISION_DB: join(data, "e2e.sqlite3"), FORMVISION_WORK_DIR: join(data, "work") },
});
const stop = () => server.kill();
process.on("SIGTERM", stop);
process.on("SIGINT", stop);
process.on("exit", stop);
server.on("exit", (code) => process.exit(code ?? 0));
