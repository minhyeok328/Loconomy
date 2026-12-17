export function isReady(value: unknown): boolean {
  return typeof value === "object" && value !== null &&
    "status" in value && value.status === "ready";
}
