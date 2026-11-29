#!/usr/bin/env -S NODE_NO_WARNINGS=1 pnpm ts-node-esm --files
// Adaptado para o SDK instalado.

import { repositoryStatusPrompt } from "./repository_status.ts";
import { Codex } from "@openai/codex-sdk";


const codex = new Codex();

const thread = codex.startThread();

const schema = {
  type: "object",
  properties: {
    summary: { type: "string" },
    status: { type: "string", enum: ["ok", "action_required"] },
  },
  required: ["summary", "status"],
  additionalProperties: false,
} as const;

const turn = await thread.run(repositoryStatusPrompt(), { outputSchema: schema });
console.log(turn.finalResponse);
