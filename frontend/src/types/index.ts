export interface User {
  id: number;
  full_name: string;
  email: string;
  company_name: string;
  job_title: string;
  avatar_url?: string;
  role: string;
  created_at?: string;
  last_login_at?: string;
}

export interface Workspace {
  id: number;
  name: string;
  business_name: string;
  industry: string;
  description: string;
  website: string;
  currency: string;
  timezone: string;
  plan: string;
  has_demo_data: boolean;
  workspace_role?: string;
}

export interface KpiSet {
  impressions: number;
  reach: number;
  clicks: number;
  engagements: number;
  conversions: number;
  spend: number;
  revenue: number;
  engagement_rate: number;
  ctr: number;
  cpc: number;
  cpm: number;
  cpa: number;
  conversion_rate: number;
  roas: number;
  roi: number;
  total_campaigns?: number;
  active_campaigns?: number;
  paused_campaigns?: number;
  draft_campaigns?: number;
  completed_campaigns?: number;
  total_budget?: number;
  budget_utilization?: number;
}

export interface CampaignHealth {
  score: number;
  label: string;
  color: string;
}

export interface Campaign {
  id: number;
  workspace_id: number;
  name: string;
  description: string;
  objective: string;
  campaign_type: string;
  platform: string;
  target_audience: string;
  target_location: string;
  budget: number;
  daily_budget: number;
  start_date: string;
  end_date: string;
  status: 'Active' | 'Draft' | 'Paused' | 'Completed';
  ad_headline: string;
  ad_content: string;
  call_to_action: string;
  is_demo: boolean;
  budget_utilization: number;
  health: CampaignHealth;
  metrics: KpiSet;
  daily_metrics?: Array<KpiSet & { date: string; is_demo: boolean }>;
}

export interface NotificationItem {
  id: number;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at?: string;
}

export interface MarketingStrategy {
  id: number;
  title: string;
  inputs: Record<string, any>;
  output: Record<string, any>;
  generation_mode: string;
  is_demo: boolean;
  created_at?: string;
}

export interface GeneratedContent {
  id: number;
  title: string;
  content_type: string;
  platform: string;
  product_service: string;
  target_audience: string;
  brand_tone: string;
  language: string;
  objective: string;
  keywords: string;
  body: string;
  variations: string[];
  hashtags: string[];
  extra_fields?: Record<string, any>;
  structured_variations?: any[];
  status: string;
  generation_mode: string;
  is_demo: boolean;
  created_at?: string;
}

export interface CalendarEvent {
  id: number;
  campaign_id?: number | null;
  campaign_name?: string | null;
  content_id?: number | null;
  title: string;
  platform: string;
  content_type: string;
  description: string;
  scheduled_at: string;
  status: 'Draft' | 'Scheduled' | 'Published' | 'Failed';
  note?: string;
  is_demo: boolean;
}

export interface AudienceSegment {
  id: number;
  name: string;
  description: string;
  size_estimate: number;
  age_range: string;
  gender_split: Record<string, number>;
  top_locations: Array<{ region: string; share: number }>;
  interests: string[];
  behaviors: string[];
  preferred_platforms: string[];
  engagement_rate: number;
  conversion_propensity: number;
  best_active_hours: Array<{ hour: string; score: number }>;
  persona_summary: { name?: string; goal?: string; objection?: string };
  targeting_recommendations: string[];
  is_demo: boolean;
}

export interface Competitor {
  id: number;
  name: string;
  industry: string;
  website: string;
  social_presence: Record<string, string>;
  posting_frequency: string;
  engagement_rate: number;
  estimated_share_of_voice: number;
  content_strategy: string;
  strengths: string[];
  weaknesses: string[];
  opportunities: string[];
  threats: string[];
  ai_insights: string;
  is_demo: boolean;
}

export interface AIRecommendation {
  id: number;
  campaign_id?: number | null;
  campaign_name: string;
  category: string;
  title: string;
  problem_identified: string;
  evidence: string;
  suggested_improvement: string;
  expected_impact: string;
  confidence_level?: string;
  actual_outcome?: string;
  priority: 'High' | 'Medium' | 'Low';
  status: 'Pending' | 'Accepted' | 'Rejected' | 'Implemented';
  is_demo: boolean;
  created_at?: string;
}

export interface AgentDefinition {
  key: string;
  name: string;
  description: string;
  order: number;
}

export interface AgentTask {
  id: number;
  agent_key: string;
  agent_name: string;
  sequence_order: number;
  status: 'Idle' | 'Running' | 'Completed' | 'Failed' | 'Waiting for Approval';
  progress: number;
  current_task: string;
  input_context: Record<string, any>;
  output_data?: Record<string, any> | null;
  error_message?: string | null;
  requires_approval: boolean;
  approved?: boolean | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface AgentLog {
  id: number;
  agent_key: string;
  level: string;
  message: string;
  created_at?: string;
}

export interface AgentRun {
  id: number;
  user_request: string;
  objective: string;
  status: 'Idle' | 'Running' | 'Completed' | 'Failed' | 'Waiting for Approval';
  selected_agents: string[];
  final_output?: Record<string, any> | null;
  generation_mode: string;
  created_at?: string;
  completed_at?: string | null;
  tasks: AgentTask[];
  logs: AgentLog[];
}

export interface ReportItem {
  id: number;
  title: string;
  report_type: string;
  date_from: string;
  date_to: string;
  campaign_ids: number[];
  summary: string;
  data_snapshot: Record<string, any>;
  is_demo: boolean;
  created_at?: string;
}
