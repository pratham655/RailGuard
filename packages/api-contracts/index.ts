/**
 * Shared RailGuard API Contracts & Provenance Types
 */

export type DataFreshness = "REALTIME" | "FRESH" | "STALE" | "HISTORICAL" | "UNKNOWN";

export type EnvironmentClassification = "production" | "staging" | "sandbox";

export interface DataProvenance {
  provider_id: string;
  retrieval_timestamp_utc: string;
  source_timestamp_utc?: string;
  freshness: DataFreshness;
  is_stale: boolean;
  quality_score: number;
  environment: EnvironmentClassification;
}

export interface HealthCheckResponse {
  status: "healthy" | "degraded" | "unhealthy";
  timestamp_utc: string;
  version: string;
  environment: string;
  services: Record<string, { status: string; details?: string }>;
}
