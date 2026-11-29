import { spawnSync } from "node:child_process";

const git = spawnSync("git", ["--no-optional-locks", "status", "--porcelain=v1"], {
  encoding: "utf8",
});
const successful = git.status === 0 && !git.error;
const output = successful ? git.stdout.trimEnd() : (git.error?.message || git.stderr.trim());
const clean = successful && output === "";

console.log(JSON.stringify({
  status: clean ? "ok" : "action_required",
  summary: successful
    ? (clean ? "Árvore de trabalho limpa." : "Há alterações na árvore de trabalho.")
    : "Não foi possível consultar o Git.",
  details: output,
}, null, 2));
if (!successful) process.exitCode = 1;
