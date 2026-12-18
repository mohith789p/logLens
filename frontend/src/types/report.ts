export interface EvidenceCitation {
  source_file: string;
  line_number: number;
  timestamp?: string | null;
  severity?: string | null;
  service?: string | null;
  raw: string;
}

export interface RootCauseHypothesis {
  hypothesis: string;
  status: "confirmed" | "probable" | "inconclusive";
  explanation: string;
  supporting_evidence: EvidenceCitation[];
}

export interface RecommendationAction {
  action: string;
  reason: string;
  priority?: "HIGH" | "MEDIUM" | "LOW";
  prerequisites?: string[];
}

export interface InvestigationReport {
  investigation_id: string;
  summary: string;
  incident_category: string;
  severity: string;
  affected_services: string[];
  initial_observations: string[];
  root_cause_findings: RootCauseHypothesis[];
  confidence: string;
  limitations: string[];
  short_term_actions: RecommendationAction[];
  long_term_actions: RecommendationAction[];
  created_at: string;
}
