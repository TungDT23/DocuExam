import { apiClient } from "@/core/api/client";
import type { Exam, ExamRoom, Submission } from "@/core/types/domain";

export interface CreateRoomPayload {
  exam_id: string;
  title: string;
  duration_minutes: number;
  starts_at: string;
  ends_at: string;
}

export const roomApi = {
  list: async (): Promise<ExamRoom[]> => {
    const { data } = await apiClient.get<ExamRoom[]>("/rooms");
    return data;
  },
  create: async (payload: CreateRoomPayload): Promise<ExamRoom> => {
    const { data } = await apiClient.post<ExamRoom>("/rooms", payload);
    return data;
  },
  join: async (roomCode: string): Promise<Submission> => {
    const { data } = await apiClient.post<Submission>("/rooms/join", {
      room_code: roomCode,
    });
    return data;
  },
  getRoomExam: async (roomId: string): Promise<Exam> => {
    const { data } = await apiClient.get<Exam>(`/rooms/${roomId}/exam`);
    return data;
  },
  autosave: async (
    submissionId: string,
    questionId: string,
    studentAnswer: string
  ): Promise<Submission> => {
    const { data } = await apiClient.put<Submission>(
      `/rooms/submissions/${submissionId}/autosave`,
      { question_id: questionId, student_answer: studentAnswer }
    );
    return data;
  },
  submit: async (
    submissionId: string,
    answers: Array<{ question_id: string; student_answer: string }>
  ): Promise<Submission> => {
    const { data } = await apiClient.post<Submission>(
      `/rooms/submissions/${submissionId}/submit`,
      { answers }
    );
    return data;
  },
};
