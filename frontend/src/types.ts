import type { RegionKey } from './data/turkeyProvincesSvg';

export type { RegionKey };

export type GameMode = 'city_finder' | 'drag_drop';

export type CategoryKey =
  | 'harita_kavramlari'
  | 'yon_bolge_komsular'
  | 'turizm_ve_ekonomi';

export type KnowledgeLevel = 1 | 2 | 3 | 4;

export type MapLayer = 'political' | 'region' | 'physical' | 'blank';

export type PlateStatus = 'correct' | 'wrong' | 'hint';

export type AIIntent = 'hint' | 'question' | 'feedback' | 'explain';

export interface Learner {
  id: string;
  display_name: string;
  knowledge_level: KnowledgeLevel;
  avatar: string;
  total_xp: number;
  current_streak: number;
  longest_streak: number;
  level: number;
  level_progress: number;
  xp_to_next_level: number;
  created_at: string;
}

export interface LearnerCreate {
  display_name: string;
  knowledge_level: KnowledgeLevel;
  avatar?: string;
}

export interface CategoryInfo {
  key: CategoryKey;
  label: string;
  description: string;
}

export interface ModeInfo {
  key: GameMode;
  label: string;
  description: string;
}

export interface RegionInfo {
  key: RegionKey;
  name: string;
  color: string;
  province_count: number;
}

export interface DifficultyInfo {
  level: number;
  label: string;
  description: string;
}

export interface GameMeta {
  categories: CategoryInfo[];
  modes: ModeInfo[];
  regions: RegionInfo[];
  difficulties: DifficultyInfo[];
  knowledge_level: KnowledgeLevel[];
  total_provinces: number;
  ai_enabled: boolean;
  pgvector_enabled: boolean;
  data_version: string;
}

export interface ProvinceOption {
  plate_code: number;
  name: string;
  region: RegionKey;
  region_label: string;
  elevation_m: number | null;
}

export interface ProvinceDetail extends ProvinceOption {
  is_coastal: boolean;
  sea: string | null;
  summary: string;
  geography: string;
  climate: string;
  economy: string;
  tourism: string;
  culture: string;
  neighbours: string[];
}

export interface SessionSummary {
  id: string;
  learner_id: string;
  preferred_mode: GameMode | null;
  preferred_category: CategoryKey | null;
  difficulty: number;
  difficulty_label: string;
  session_xp: number;
  total_xp: number;
  level: number;
  level_progress: number;
  xp_to_next_level: number;
  streak: number;
  max_streak: number;
  attempts: number;
  correct: number;
  accuracy: number;
  hints_used: number;
  is_active: boolean;
}

export interface SessionStart {
  session: SessionSummary;
  focus_message: string;
}

export interface SessionEnd {
  session: SessionSummary;
  farewell: string;
}

export interface GameTask {
  id: string;
  mode: GameMode;
  mode_label: string;
  category: CategoryKey;
  category_label: string;
  difficulty: number;
  difficulty_label: string;
  prompt: string;
  clue_chips: string[];
  piece: ProvinceOption | null;
  options: ProvinceOption[];
  focus_region: string | null;
  focus_region_label: string | null;
  adaptation_note: string;
  attempts: number;
  hints_used: number;
  created_at: string;
}

export interface TaskEnvelope {
  task: GameTask;
  session: SessionSummary;
}

export interface PuzzleRound {
  round_token: string;
  tasks: GameTask[];
  session: SessionSummary;
  message: string;
}

export interface AnswerRequest {
  task_id: string;
  selected_plate: number;
  response_ms: number;
  hints_used: number;
}

export interface Badge {
  code: string;
  title: string;
  description: string;
  icon: string;
  color: string;
  earned: boolean;
  earned_at: string | null;
}

export interface AnswerResult {
  is_correct: boolean;
  task_completed: boolean;
  selected: ProvinceOption | null;
  direction: string | null;
  bearing_degrees: number | null;
  distance_km: number | null;
  are_neighbours: boolean | null;
  same_region: boolean | null;
  target_region: string | null;
  feedback: string;
  points_earned: number;
  streak: number;
  session: SessionSummary;
  revealed_target: ProvinceDetail | null;
  new_badges: Badge[];
  attempt_id: string;
}

export interface AISource {
  category: CategoryKey;
  category_label: string;
  title: string;
  snippet: string;
  verified: boolean;
}

export interface AIResponse {
  answer: string;
  provider: string;
  model: string | null;
  safe: boolean;
  target_revealed: boolean;
  sources: AISource[];
  followups: string[];
  hint_used: boolean;
  latency_ms: number;
}

export interface LevelInfo {
  level: number;
  title: string;
  progress_percent: number;
  xp_in_level: number;
  xp_for_next: number;
  total_xp: number;
}

export interface OverviewStats {
  attempts: number;
  correct: number;
  accuracy: number;
  total_response_seconds: number;
  average_response_seconds: number;
  hints_used: number;
  provinces_discovered: number;
  provinces_total: number;
  sessions_completed: number;
}

export interface RegionProgress {
  key: RegionKey;
  name: string;
  color: string;
  completed: number;
  total: number;
  percent: number;
  attempts: number;
  accuracy: number;
}

export interface CategoryProgress {
  key: CategoryKey;
  label: string;
  attempts: number;
  correct: number;
  accuracy: number;
  strength: string;
}

export interface ProvincePerformance {
  plate_code: number;
  name: string;
  region: RegionKey;
  region_label: string;
  attempts: number;
  correct: number;
  accuracy: number;
  avg_response_seconds: number;
}

export interface Confusion {
  target: ProvinceOption;
  selected: ProvinceOption;
  count: number;
}

export interface Attempt {
  id: string;
  target: ProvinceOption;
  selected: ProvinceOption | null;
  mode: GameMode;
  category: CategoryKey;
  is_correct: boolean;
  response_seconds: number;
  created_at: string;
}

export interface Adaptation {
  difficulty: number;
  difficulty_label: string;
  focus_region: RegionKey;
  focus_region_label: string;
  focus_category: CategoryKey;
  focus_category_label: string;
  message: string;
  next_step_tip: string;
}

export interface ProgressDashboard {
  learner: Learner;
  level: LevelInfo;
  overview: OverviewStats;
  regions: RegionProgress[];
  categories: CategoryProgress[];
  difficult_provinces: ProvincePerformance[];
  confusions: Confusion[];
  badges: Badge[];
  recent_attempts: Attempt[];
  adaptation: Adaptation;
  recommended_mode: GameMode;
}

export interface AttemptHistory {
  attempts: Attempt[];
  total: number;
}

export interface Health {
  status: string;
  database: boolean;
  version: string;
  environment: string;
  pgvector: boolean;
  ai_configured: boolean;
  timestamp: string;
}
