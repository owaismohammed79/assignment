export type Label = 'On Track' | 'Behind' | 'At Risk' | 'Critical'

export type Indicator = {
  name: string
  pct: number | null
  label: Label | null
  reason: string
}

export type Overall = {
  score: number
  label: Label
  reason: string
  capped: boolean
  weakest: string
  indicators: Record<string, Indicator>
  thresholds_version: string
}

export type Mom = { value: number | null; direction: string }

export type Dashboard = {
  filters: Record<string, string>
  kpis: {
    total_schools: number
    participating_schools: number
    participation_pct: number | null
    evidence_pct: number | null
    enrollment: number
    attendance: number
    attendance_pct: number | null
  }
  month_over_month: Record<string, Mom>
  trend: Array<{
    month: string
    participation_pct: number | null
    evidence_pct: number | null
    attendance_pct: number | null
  }>
  indicators: Record<string, Indicator>
  overall: Overall | null
  thresholds_version: string
  empty: boolean
}

export type GeoRow = {
  level: string
  name: string
  district: string
  block: string
  total_schools: number
  participation_pct: number | null
  evidence_pct: number | null
  attendance_pct: number | null
  overall: Overall | null
  indicators: Record<string, Indicator>
}

export type Rankings = {
  districts: GeoRow[]
  blocks: GeoRow[]
  top_districts: GeoRow[]
  bottom_districts: GeoRow[]
  follow_up: GeoRow[]
  thresholds_version: string
}

export type FilterOptions = {
  months: string[]
  districts: string[]
  blocks: string[]
  grades: string[]
  subjects: string[]
}

export type GrantSummary = {
  grant_id: string
  grant_name: string
  short_label: string
}

export type EvidenceItem = {
  record_id: string
  record_type: string
  title: string
  caption: string
  file_name: string
  usage_note: string
  image_url: string
  synthetic_tag: string
}

export type GrantReport = {
  grant_id: string
  grant_name: string
  month: string
  report_status: string
  finance: {
    utilization_pct: number
    time_elapsed_pct: number
    pace: { label: string; reason: string }
    lines: Array<{
      budget_line: string
      approved_budget_units: number
      cumulative_utilized_units: number
      utilization_pct: number
    }>
  }
  outcomes: {
    districts: string[]
    schools: number
    completion_pct: number
    evidence_pct: number
    attendance_pct: number
    badges: Record<string, string>
  }
  milestones: Array<{ milestone: string; status: string; owner: string }>
  risk: {
    money_status: string
    money_reason: string
    results_status: string
    results_reason: string
  }
  evidence_assets: EvidenceItem[]
  media_records: EvidenceItem[]
  no_evidence_message: string | null
  report: { facts: string; sources: string[]; ai_used: boolean }
}

export type MonthlySummary = {
  narrative: string
  source: string
  fallback_reason: string | null
  insights: {
    tones: Record<string, { direction: string; tone: string }>
    priority_districts: string[]
    priority_blocks: string[]
  }
}
