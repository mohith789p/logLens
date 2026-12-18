export type InvestigationStatus =
  | "created"
  | "uploaded"
  | "preprocessing"
  | "analysis"
  | "investigating"
  | "validating"
  | "recommending"
  | "completed"
  | "failed";

export interface UploadedFileMeta {
  id: string;
  filename: string;
  size_bytes: number;
  uploaded_at: string;
}

export interface Investigation {
  id: string;
  title: string;
  status: InvestigationStatus;
  severity?: string | null;
  incident_category?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at?: string;
  files: UploadedFileMeta[];
}

export interface CreateInvestigationRequest {
  title: string;
}
