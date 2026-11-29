#!/usr/bin/env -S NODE_NO_WARNINGS=1 pnpm ts-node-esm --files
// Adaptado para o SDK instalado.

import { repositoryStatusPrompt } from "./repository_status.ts";
import { Codex } from "@openai/codex-sdk";
import z from "zod";
import zodToJsonSchema from "zod-to-json-schema";

const codex = new Codex();
const thread = codex.startThread();

const schema = z.object({
  summary: z.string(),
  status: z.enum(["ok", "action_required"]),
});

const turn = await thread.run(repositoryStatusPrompt(), {
  outputSchema: zodToJsonSchema(schema, { target: "openAi" }),
});
console.log(schema.parse(JSON.parse(turn.finalResponse)));
