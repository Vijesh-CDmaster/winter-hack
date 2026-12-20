export type RiskLevel = "unknown" | "stable" | "watch" | "urgent" | "critical";
export type TaskStatus =
  | "recommended"
  | "approved"
  | "accepted"
  | "rejected"
  | "en_route"
  | "arrived"
  | "completed"
  | "unable"
  | "cancelled";

export interface DashboardSummary {
  is_simulation: boolean;
  seed: number;
  outdoor_temp_c: number;
  storm_active: boolean;
  storm_elapsed_min: number;
  active_outage_feeders: string[];
  total_households: number;
  risk_counts: Record<RiskLevel, number>;
  unresolved_count: number;
  pending_approval_count: number;
  approved_task_count: number;
  completed_task_count: number;
  available_responders: number;
  review_queue_count: number;
  last_recompute_at: string;
  last_solver_used: string;
  data_disclaimer: string;
}

export interface DeviceSpec {
  device_id: string;
  device_class: string;
  label: string;
  capacity_wh: number | null;
  health_factor: number | null;
  current_soc: number | null;
  power_watts: number | null;
  safety_reserve_pct: number;
  source: string;
}

export interface Household {
  household_id: string;
  display_label: string;
  service_area_id: string;
  feeder_id: string;
  latitude: number;
  longitude: number;
  building_type: string;
  tau_hours: number | null;
  indoor_temp_c: number | null;
  indoor_temp_source: string | null;
  heating_available: boolean | null;
  power_available: boolean | null;
  danger_temp_c: number;
  support_needs: string[];
  vulnerability_score: number;
  devices: DeviceSpec[];
  last_checkin_status: string;
  last_checkin_at: string | null;
  consent?: {
    consent_id: string;
    share_location: boolean;
    share_device_needs: boolean;
    share_checkins: boolean;
    granted_at: string;
    expires_at: string | null;
    revoked_at: string | null;
  } | null;
  is_synthetic: boolean;
}

export interface PredictionResult {
  household_id: string;
  model_version: string;
  seed: number;
  hazard_driver: string;
  thermal: {
    status: string;
    time_to_threshold_min: number | null;
    current_temp_c: number | null;
    outdoor_temp_c: number | null;
    danger_temp_c: number;
    tau_hours: number | null;
    curve_points: Array<{ hours: number; temp_c: number }>;
    assumptions: string[];
  };
  battery: {
    status: string;
    device_label: string | null;
    runtime_min: number | null;
    usable_wh: number | null;
    power_watts: number | null;
    missing_fields: string[];
    assumptions: string[];
  };
  t_danger_p10_min: number | null;
  t_danger_p50_min: number | null;
  t_danger_p90_min: number | null;
  estimated_travel_min: number | null;
  estimated_service_min: number;
  slack_p10_min: number | null;
  risk_level: RiskLevel;
  reason: string;
  assumptions: string[];
  unknown_fields: string[];
}

export interface Responder {
  responder_id: string;
  display_name: string;
  service_area_id: string;
  latitude: number;
  longitude: number;
  capacity: number;
  active_task_count: number;
  available: boolean;
  skills: string[];
}

export interface TaskAssignment {
  task_id: string;
  household_id: string;
  household_label: string;
  responder_id: string;
  responder_name: string;
  risk_level: RiskLevel;
  hazard_driver: string;
  t_danger_p10_min: number | null;
  t_danger_p50_min: number | null;
  t_danger_p90_min: number | null;
  estimated_travel_min: number;
  estimated_service_min: number;
  slack_p10_min: number | null;
  rank: number;
  reason: string;
  status: TaskStatus;
  approved_by: string | null;
  override_reason: string | null;
  outcome_notes: string | null;
  latitude?: number | null;
  longitude?: number | null;
  support_needs?: string[];
  consent_active?: boolean;
}

export interface QueueRow {
  household_id: string;
  display_label: string;
  service_area_id: string;
  feeder_id: string;
  power_available: boolean | null;
  last_checkin_status: string;
  risk_level: RiskLevel;
  hazard_driver: string;
  t_danger_p10_min: number | null;
  t_danger_p50_min: number | null;
  t_danger_p90_min: number | null;
  slack_p10_min: number | null;
  estimated_travel_min: number | null;
  reason: string;
  unknown_fields: string[];
  task: TaskAssignment | null;
}

export interface StrategyMetrics {
  strategy: "fcfs" | "static_vulnerability" | "dynamic_slack";
  label: string;
  total_households_evaluated: number;
  households_requiring_action: number;
  assigned_count: number;
  reached_before_danger_count: number;
  negative_slack_count: number;
  unserved_count: number;
  avg_response_min: number | null;
  median_response_min: number | null;
  p90_response_min: number | null;
  total_travel_min: number;
  avg_travel_min: number | null;
  responder_utilization_pct: number;
  completion_rate_pct: number;
  solver_used: string;
  timeline_sample: Array<{
    step: number;
    household_id: string;
    arrival_min: number;
    danger_p10_min: number | null;
    met_before_danger: boolean;
    cumulative_reached: number;
  }>;
}

export interface AuditEvent {
  audit_id: string;
  entity_id: string;
  actor_id: string;
  actor_role: string;
  action: string;
  reason: string;
  timestamp: string;
}
