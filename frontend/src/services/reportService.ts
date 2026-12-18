import { apiRequest } from "./apiClient";
import type { InvestigationReport } from "../types/report";

export function getReport(investigationId: string): Promise<InvestigationReport> {
  return apiRequest<InvestigationReport>(
    `/api/investigations/${investigationId}/report`
  );
}
