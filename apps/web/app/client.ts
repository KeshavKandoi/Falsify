import { z } from "zod";

export const evidenceSchema = z.object({
  target: z.string(), requirement: z.string(), requirement_id: z.string().optional(),
  inputs: z.record(z.string(), z.unknown()), expected_result: z.unknown().optional(),
  actual_result: z.unknown().optional(), actual: z.unknown().optional(), replayed: z.boolean().optional(),
});
export const recordedSchema = z.object({
  counterexample: evidenceSchema, contract: z.string(), source: z.string(), regression: z.string(),
  proposal: z.object({ contract: z.string(), model: z.string() }),
  inference: z.object({requests: z.array(z.object({
    capability: z.string(), model: z.string(), seconds: z.number(),
  }))}),
});
export const repoSchema = z.object({
  id: z.string(), name: z.string(), revision: z.string(), fixture: z.string().nullable(),
  files: z.number(),
});
export const jobSchema = z.object({
  id: z.string(), state: z.string(), created: z.number(), task: z.string(),
  error: z.string().nullish(),
});
export const eventSchema = z.object({
  id: z.number(), stage: z.string(), timestamp: z.number(), result: z.record(z.string(), z.unknown()),
});
export const resultsSchema = z.object({
  requirements: z.array(z.object({
    target: z.string(), status: z.string(), requirement: z.string().optional(),
    case: z.string().optional(), inputs: z.record(z.string(), z.unknown()).optional(),
    actual: z.unknown().optional(), expected_result: z.unknown().optional(), reason: z.string().optional(),
  })),
});
export const requirementSchema = z.object({
  contracts: z.array(z.object({path:z.string(), line:z.number(), source:z.string()})),
  prose: z.array(z.object({id:z.string(), text:z.string(), source:z.string(), line:z.number(), candidates:z.array(z.string())})),
});

export function label(value: string) {
  return value.toLowerCase().replaceAll("_", " ").replaceAll(".", " ");
}
export function codeValue(value: unknown): string {
  return value === undefined ? "—" : JSON.stringify(value, null, 2);
}
export async function api<T>(path: string, schema: z.ZodType<T>, body?: unknown): Promise<T> {
  const response = await fetch(`/api/v1/${path}`, {
    cache:"no-store",
    ...(body !== undefined ? { method:"POST", headers:{"Content-Type":"application/json","x-falsify-workspace":"1"}, body:JSON.stringify(body) } : {}),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`);
  }
  return schema.parse(await response.json());
}
