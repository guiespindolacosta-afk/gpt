// Manual example; run only in an isolated environment without authenticated MCPs.
import { Codex } from "@openai/codex-sdk";
import { execFileSync } from "node:child_process";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

const folder = await mkdtemp(join(tmpdir(), "codex-demo-"));
try {
  execFileSync("git", ["init", "-q", folder]);
  await writeFile(join(folder, "README.md"), "# Synthetic example\n");
  const codex = new Codex();
  const thread = codex.startThread({
    workingDirectory: folder,
    sandboxMode: "read-only",
    approvalPolicy: "never",
    networkAccessEnabled: false,
    webSearchMode: "disabled",
  });
  const result = await thread.run("Read README.md and summarize it in one sentence. Do not modify anything or use external tools.");
  console.log(result.finalResponse);
} finally {
  await rm(folder, { recursive: true, force: true });
}
