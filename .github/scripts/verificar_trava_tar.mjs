// Diz se o override do tar ainda é necessário em um projeto npm.
// Uso: node verificar_trava_tar.mjs <pasta-do-projeto>
// Copia o projeto para uma pasta temporária, tira o override, atualiza o
// @openai/agents para a versão mais recente e confere a versão do tar instalada.
// Sai com 1 (e mensagem ::error::) quando o override já pode ser removido.
import { execFileSync } from "node:child_process";
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

// Primeira versão que corrige todos os alertas do Dependabot de 04/12/2026.
const MINIMO = [8, 0, 2];

const projeto = resolve(process.argv[2] ?? ".");
const pasta = mkdtempSync(join(tmpdir(), "trava-tar-"));
const npm = (...args) => execFileSync("npm", args, { cwd: pasta, encoding: "utf8", stdio: ["ignore", "pipe", "inherit"] });
// "npm ls" sai com erro quando a árvore tem avisos (peer deps etc.), mas o JSON vem
// completo na saída padrão; usa a saída mesmo nesse caso.
const arvore = () => {
  try {
    return JSON.parse(npm("ls", "--all", "--json"));
  } catch (erro) {
    if (erro.stdout) return JSON.parse(erro.stdout);
    throw erro;
  }
};

try {
  for (const arquivo of ["package.json", "package-lock.json"]) {
    cpSync(join(projeto, arquivo), join(pasta, arquivo));
  }
  const pacote = JSON.parse(readFileSync(join(pasta, "package.json"), "utf8"));
  if (!pacote.overrides?.tar) {
    console.log(`${projeto}: sem override do tar; nada a verificar.`);
    process.exit(0);
  }
  delete pacote.overrides.tar;
  if (Object.keys(pacote.overrides).length === 0) delete pacote.overrides;
  writeFileSync(join(pasta, "package.json"), JSON.stringify(pacote, null, 2) + "\n");

  npm("install", "--no-audit", "--no-fund", "--ignore-scripts", "@openai/agents@latest");
  const raiz = arvore();
  const agents = raiz.dependencies["@openai/agents"].version;

  const versoes = new Set();
  const coletar = (no) => {
    for (const [nome, dep] of Object.entries(no.dependencies ?? {})) {
      if (nome === "tar" && dep.version) versoes.add(dep.version);
      coletar(dep);
    }
  };
  // A árvore inteira, sem filtrar por nome: se o tar sumir dela, o override também pode sair.
  coletar(raiz);

  const seguro = (v) => {
    const partes = v.split(/[.-]/).slice(0, 3).map(Number);
    for (let i = 0; i < 3; i++) if (partes[i] !== MINIMO[i]) return partes[i] > MINIMO[i];
    return true;
  };
  const lista = [...versoes].join(", ");
  if (versoes.size === 0) {
    console.log(`::error title=Override do tar pode sair (${projeto})::Com @openai/agents ${agents}, o tar não está mais na árvore de dependências. Atualize o @openai/agents e remova "overrides.tar" do package.json.`);
    process.exit(1);
  }
  if ([...versoes].every(seguro)) {
    console.log(`::error title=Override do tar pode sair (${projeto})::Com @openai/agents ${agents}, o tar instalado sem override é ${lista}. Atualize o @openai/agents e remova "overrides.tar" do package.json.`);
    process.exit(1);
  }
  console.log(`${projeto}: override ainda necessário (@openai/agents ${agents} instala tar ${lista} sem ele).`);
} finally {
  rmSync(pasta, { recursive: true, force: true });
}
