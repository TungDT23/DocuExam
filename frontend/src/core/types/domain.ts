export type Role = "admin" | "teacher" | "student";

export type DocumentStatus = "pending" | "processing" | "ready" | "failed";

export type QuestionType = "multiple_choice" | "short_essay";

export type DifficultyLevel = "easy" | "medium" | "hard";

export type SubmissionStatus = "in_progress" | "submitted" | "graded";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface DocumentItem {
  id: string;
  owner_id: string;
  filename: string;
  content_type: string;
  file_size: number;
  status: DocumentStatus;
  page_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  content: string;
  page_number: number;
  token_count: number;
}

export interface Citation {
  chunk_id: string | null;
  source_quote: string;
  match_rate: number;
  is_verified: boolean;
  page_number: number | null;
}

export interface Question {
  id: string;
  exam_id: string;
  question_type: QuestionType;
  difficulty: DifficultyLevel;
  prompt: string;
  options: string[];
  correct_answer: string;
  rubric: string;
  max_score: number;
  citation: Citation | null;
  order_index: number;
}

export interface Exam {
  id: string;
  creator_id: string;
  title: string;
  description: string;
  document_ids: string[];
  questions: Question[];
  created_at: string;
}

export interface ExamRoom {
  id: string;
  exam_id: string;
  creator_id: string;
  room_code: string;
  title: string;
  duration_minutes: number;
  starts_at: string;
  ends_at: string;
  is_active: boolean;
  created_at: string;
}

export interface AnswerItem {
  question_id: string;
  student_answer: string;
  score: number;
  max_score: number;
  ai_feedback: string;
  is_graded: boolean;
}

export interface Submission {
  id: string;
  room_id: string;
  student_id: string;
  answers: AnswerItem[];
  total_score: number;
  max_total_score: number;
  status: SubmissionStatus;
  started_at: string;
  submitted_at: string | null;
}

export interface RoomStatistics {
  room_id: string;
  total_submissions: number;
  average_score: number;
  max_score_achieved: number;
  min_score_achieved: number;
  score_distribution: Array<{ range: string; count: number }>;
  question_accuracy: Array<{
    question_id: string;
    accuracy_pct: number;
    attempts: number;
  }>;
}

export interface BenchmarkHit {
  chunk_id: string;
  page_number: number;
  content_preview: string;
  vector_rank: number | null;
  fts_rank: number | null;
  rrf_score: number;
}

export interface BenchmarkResult {
  query: string;
  latency_ms: number;
  hits: BenchmarkHit[];
}
