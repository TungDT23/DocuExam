import { useEffect, useState, type FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, Clock, Send } from "lucide-react";
import { roomApi } from "@/features/exam-room/api/roomApi";
import { useExamRoomStore } from "@/features/exam-room/stores/examRoomStore";
import type { Exam, Submission } from "@/core/types/domain";
import { formatSeconds } from "@/shared/lib/utils";
import { Badge } from "@/shared/components/ui/Badge";
import { Button } from "@/shared/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/shared/components/ui/Card";

export function ExamRoomPage() {
  const [roomCode, setRoomCode] = useState("");
  const [joinError, setJoinError] = useState<string | null>(null);
  const [submission, setSubmission] = useState<Submission | null>(null);
  const [exam, setExam] = useState<Exam | null>(null);

  const {
    answers,
    activeIndex,
    remainingSeconds,
    lastSavedAt,
    setAnswer,
    setActiveIndex,
    tickSecond,
    markSaved,
    reset,
  } = useExamRoomStore();

  const joinMutation = useMutation({
    mutationFn: async (code: string) => {
      const sub = await roomApi.join(code);
      const roomExam = await roomApi.getRoomExam(sub.room_id);
      return { sub, roomExam };
    },
    onSuccess: ({ sub, roomExam }) => {
      setJoinError(null);
      setSubmission(sub);
      setExam(roomExam);
      const initial: Record<string, string> = {};
      for (const a of sub.answers) {
        initial[a.question_id] = a.student_answer;
      }
      reset(initial, 45 * 60);
    },
    onError: () => {
      setJoinError("Invalid, closed, or expired room code.");
    },
  });

  const submitMutation = useMutation({
    mutationFn: async () => {
      if (!submission) throw new Error("No active submission");
      const payload = Object.entries(answers).map(([question_id, student_answer]) => ({
        question_id,
        student_answer,
      }));
      return roomApi.submit(submission.id, payload);
    },
    onSuccess: (graded) => {
      setSubmission(graded);
    },
  });

  useEffect(() => {
    if (!submission || submission.status !== "in_progress") return;
    const timer = window.setInterval(() => {
      tickSecond();
    }, 1000);
    return () => window.clearInterval(timer);
  }, [submission, tickSecond]);

  const handleJoin = (e: FormEvent) => {
    e.preventDefault();
    if (!roomCode.trim()) return;
    joinMutation.mutate(roomCode.trim().toUpperCase());
  };

  const handleAnswerChange = (questionId: string, value: string) => {
    setAnswer(questionId, value);
    if (submission && submission.status === "in_progress") {
      void roomApi.autosave(submission.id, questionId, value).then(() => markSaved());
    }
  };

  if (!submission || !exam) {
    return (
      <div className="max-w-md mx-auto mt-12">
        <Card>
          <CardHeader>
            <h1 className="text-xl font-bold text-slate-900">Enter Exam Room</h1>
            <p className="text-sm text-slate-500">Enter the 6-character code provided by your teacher.</p>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleJoin} className="space-y-4">
              {joinError && (
                <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-sm text-rose-700">
                  {joinError}
                </div>
              )}
              <input
                value={roomCode}
                onChange={(e) => setRoomCode(e.target.value.toUpperCase())}
                placeholder="e.g. A1B2C3"
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-center text-lg font-mono tracking-widest uppercase"
              />
              <Button type="submit" className="w-full" disabled={joinMutation.isPending}>
                {joinMutation.isPending ? "Joining..." : "Join Exam"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (submission.status === "graded") {
    return (
      <div className="space-y-6">
        <Card>
          <CardContent className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">{exam.title} — Results</h1>
              <p className="text-sm text-slate-500">AI-graded short essays & objective scoring</p>
            </div>
            <div className="text-right">
              <div className="text-3xl font-bold text-indigo-600">
                {submission.total_score} / {submission.max_total_score}
              </div>
              <Badge tone="success">
                <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                Graded
              </Badge>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-4">
          {exam.questions.map((q, idx) => {
            const ans = submission.answers.find((a) => a.question_id === q.id);
            return (
              <Card key={q.id}>
                <CardContent className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">
                      Q{idx + 1}. {q.prompt}
                    </span>
                    <Badge tone="info">
                      {ans?.score ?? 0} / {q.max_score} pts
                    </Badge>
                  </div>
                  <p className="text-sm text-slate-700">
                    <strong>Your Answer:</strong> {ans?.student_answer || "(blank)"}
                  </p>
                  <p className="text-sm text-indigo-700 bg-indigo-50 rounded-lg px-3 py-2">
                    <strong>AI Feedback:</strong> {ans?.ai_feedback}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    );
  }

  const currentQuestion = exam.questions[activeIndex];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 bg-white p-4 rounded-xl border border-slate-200">
        <div>
          <h1 className="text-lg font-bold text-slate-900">{exam.title}</h1>
          {lastSavedAt && <p className="text-xs text-emerald-600">Auto-saved at {lastSavedAt}</p>}
        </div>
        <div className="flex items-center gap-3">
          <Badge tone={remainingSeconds < 300 ? "danger" : "info"} className="text-sm px-3 py-1">
            <Clock className="h-4 w-4 mr-1.5" />
            {formatSeconds(remainingSeconds)}
          </Badge>
          <Button
            onClick={() => submitMutation.mutate()}
            disabled={submitMutation.isPending}
          >
            <Send className="h-4 w-4" />
            {submitMutation.isPending ? "Grading..." : "Submit Exam"}
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-8">
          <CardHeader>
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-slate-700">
                Question {activeIndex + 1} of {exam.questions.length}
              </span>
              <Badge>{currentQuestion.max_score} pts</Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-base font-medium text-slate-900">{currentQuestion.prompt}</p>

            {currentQuestion.question_type === "multiple_choice" ? (
              <div className="space-y-2">
                {currentQuestion.options.map((opt) => (
                  <label
                    key={opt}
                    className={`flex items-center gap-3 rounded-lg border p-3 cursor-pointer ${
                      answers[currentQuestion.id] === opt
                        ? "border-indigo-500 bg-indigo-50"
                        : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <input
                      type="radio"
                      name={currentQuestion.id}
                      checked={answers[currentQuestion.id] === opt}
                      onChange={() => handleAnswerChange(currentQuestion.id, opt)}
                    />
                    <span className="text-sm text-slate-800">{opt}</span>
                  </label>
                ))}
              </div>
            ) : (
              <textarea
                rows={6}
                value={answers[currentQuestion.id] ?? ""}
                onChange={(e) => handleAnswerChange(currentQuestion.id, e.target.value)}
                placeholder="Write your short essay response here..."
                className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            )}

            <div className="flex justify-between pt-2">
              <Button
                variant="outline"
                size="sm"
                disabled={activeIndex === 0}
                onClick={() => setActiveIndex(activeIndex - 1)}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={activeIndex === exam.questions.length - 1}
                onClick={() => setActiveIndex(activeIndex + 1)}
              >
                Next
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-4 h-fit">
          <CardHeader>
            <h2 className="font-semibold text-slate-900">Question Navigator</h2>
          </CardHeader>
          <CardContent className="grid grid-cols-5 gap-2">
            {exam.questions.map((q, idx) => {
              const answered = Boolean(answers[q.id]?.trim());
              return (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => setActiveIndex(idx)}
                  className={`h-10 rounded-lg text-sm font-medium border cursor-pointer ${
                    activeIndex === idx
                      ? "bg-indigo-600 text-white border-indigo-600"
                      : answered
                        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                        : "bg-white text-slate-700 border-slate-200"
                  }`}
                >
                  {idx + 1}
                </button>
              );
            })}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
