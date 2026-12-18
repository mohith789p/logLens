import { apiRequest } from "./apiClient";
import type {
  CreateInvestigationRequest,
  Investigation,
  UploadedFileMeta,
} from "../types/investigation";

export function listInvestigations(): Promise<Investigation[]> {
  return apiRequest<Investigation[]>("/api/investigations");
}

export function getInvestigation(id: string): Promise<Investigation> {
  return apiRequest<Investigation>(`/api/investigations/${id}`);
}

export function createInvestigation(
  data: CreateInvestigationRequest
): Promise<Investigation> {
  return apiRequest<Investigation>("/api/investigations", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function uploadFiles(
  investigationId: string,
  files: File[]
): Promise<UploadedFileMeta[]> {
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  return apiRequest<UploadedFileMeta[]>(
    `/api/investigations/${investigationId}/files`,
    { method: "POST", body: formData }
  );
}

export function startAnalysis(investigationId: string): Promise<Investigation> {
  return apiRequest<Investigation>(
    `/api/investigations/${investigationId}/analyze`,
    { method: "POST" }
  );
}
