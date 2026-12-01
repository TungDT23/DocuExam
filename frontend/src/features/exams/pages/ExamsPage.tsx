import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, Plus, RefreshCw, ShieldAlert } from "lucide-react";
import { documentsApi } from "@/features/documents/api/documentsApi";
import { examsApi } from "@/features/exams/api/examsApi";
import { useVerificationStore } from "@/features/exams/stores/verificationStore";
import { roomApi } from "@/features/exam-room/api/roomApi";
import type { Exam } from "@/core/types/domain";
import { Badge } from "@/shared/components/ui/Badge";
import { Button } from "@/shared/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/shared/components/ui/Card";

function highlightText(text: string, quote: string) {
  if (!quote.trim()) return text;
  const idx = text.toLowerCase().indexOf(quote.toLowerCase().slice(0, 40));
  if (idx === -1) return text;
  const end = Math.min(text.length, idx + quote.length);
  return (
    <>
      {text.slice(0, idx)}
      <mark className="bg-amber-200 text-slate-900 px-0.5 rounded">{text.slice(idx, end)}</mark>
      {text.slice(end)}
    </>
  );
}

export function ExamsPage() {
  const queryClient = useQueryClient();
  const [selectedExam, setSelectedExam] = useState<Exam | null>(null);
  const [showMatrixModal, setShowMatrixModal] = useState(false);
  const [title, setTitle] = useState("Midterm Assessment");
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [mcqCount, setMcqCount] = useState(3);
  const [essayCount, setEssayCount] = useState(2);
  const [topics, setTopics] = useState("");
  const [roomCodeBanner, setRoomCodeBanner] = useState<string | null>(null);

  const { activeQuestionId, activeChunkId, highlightedQuote, selectCitation } =
    useVerificationStore();

  const { data: exams = [] } = useQuery({ queryKey: ["exams"], queryFn: examsApi.list });
  const { data: documents = [] } = useQuery({ queryKey: ["documents"], queryFn: documentsApi.list });
  const readyDocs = documents.filter((d) => d.status === "ready");

  const activeExam = selectedExam ?? exams[0] ?? null;
  const primaryDocId = activeExam?.document_ids[0];

  const { data: chunks = [] } = useQuery({
    queryKey: ["document-chunks", primaryDocId],
    queryFn: () => documentsApi.getChunks(primaryDocId!),
    enabled: Boolean(primaryDocId),
  });

  const generateMutation = useMutation({
    mutationFn: examsApi.generate,
    onSuccess: (created) => {
      setSelectedExam(created);
      setShowMatrixModal(false);
      void queryClient.invalidateQueries({ queryKey: ["exams"] });
    },
  });

  const regenMutation = useMutation({
    mutationFn: ({ examId, questionId }: { examId: string; questionId: string }) =>
      examsApi.regenerateQuestion(examId, questionId, "Generate a clearer alternative."),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["exams"] });
    },
  });

  const createRoomMutation = useMutation({
    mutationFn: (exam: Exam) => {
      const now = new Date();
      const ends = new Date(now.getTime() + 4 * 60 * 60 * 1000);
      return roomApi.create({
        exam_id: exam.id,
        title: `${exam.title} Room`,
        duration_minutes: 45,
        starts_at: now.toISOString(),
        ends_at: ends.toISOString(),
      });
    },
    onSuccess: (room) => {
      setRoomCodeBanner(`Exam room created! Share code: ${room.room_code}`);
    },
  });

  const handleGenerate = (e: FormEvent) => {
    e.preventDefault();
    if (selectedDocIds.length === 0) return;
    generateMutation.mutate({
      title,
      description: "Generated via Hybrid RAG",
      document_ids: selectedDocIds,
      matrix: {
        total_questions: mcqCount + essayCount,
        mcq_count: mcqCount,
        essay_count: essayCount,
        topics: topics
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      },
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Exams & Citation Verification</h1>
          <p className="text-sm text-slate-500">
            Side-by-side verification linking every AI question to its source chunk.
          </p>
        </div>
        <Button onClick={() => setShowMatrixModal(true)}>
          <Plus className="h-4 w-4" />
          Generate Exam
        </Button>
      </div>

      {roomCodeBanner && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-3 text-sm font-medium text-emerald-800">
          {roomCodeBanner}
        </div>
      )}

      {exams.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {exams.map((ex) => (
            <Button
              key={ex.id}
              size="sm"
              variant={activeExam?.id === ex.id ? "primary" : "outline"}
              onClick={() => setSelectedExam(ex)}
            >
              {ex.title}
            </Button>
          ))}
        </div>
      )}

      {activeExam && (
        <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200">
          <div>
            <h2 className="font-semibold text-slate-900">{activeExam.title}</h2>
            <p className="text-xs text-slate-500">{activeExam.questions.length} questions</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => examsApi.exportFile(activeExam.id, "pdf", true)}
            >
              <Download className="h-4 w-4" />
              Export PDF
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => examsApi.exportFile(activeExam.id, "docx", true)}
            >
              <Download className="h-4 w-4" />
              Export DOCX
            </Button>
            <Button
              size="sm"
              onClick={() => createRoomMutation.mutate(activeExam)}
              disabled={createRoomMutation.isPending}
            >
              Open Exam Room
            </Button>
          </div>
        </div>
      )}

      {/* Side-by-Side Verification UI */}
      {activeExam ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 space-y-4">
            {activeExam.questions.map((q, idx) => {
              const isSelected = activeQuestionId === q.id;
              return (
                <Card
                  key={q.id}
                  onClick={() =>
                    selectCitation(
                      q.id,
                      q.citation?.chunk_id ?? null,
                      q.citation?.source_quote ?? ""
                    )
                  }
                  className={`cursor-pointer transition-all ${
                    isSelected ? "ring-2 ring-indigo-500" : "hover:border-slate-300"
                  }`}
                >
                  <CardContent className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Badge tone="info">Q{idx + 1}</Badge>
                        <Badge>{q.question_type.replace("_", " ")}</Badge>
                        <Badge>{q.difficulty}</Badge>
                      </div>
                      <div className="flex items-center gap-2">
                        {q.citation && (
                          <Badge tone={q.citation.is_verified ? "success" : "warning"}>
                            {q.citation.is_verified ? (
                              <CheckCircle2 className="h-3 w-3 mr-1" />
                            ) : (
                              <ShieldAlert className="h-3 w-3 mr-1" />
                            )}
                            Match {q.citation.match_rate}%
                          </Badge>
                        )}
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            regenMutation.mutate({ examId: activeExam.id, questionId: q.id });
                          }}
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>

                    <p className="text-sm font-medium text-slate-900">{q.prompt}</p>

                    {q.options.length > 0 && (
                      <ul className="space-y-1 text-xs text-slate-700 pl-4 list-disc">
                        {q.options.map((opt, i) => (
                          <li key={i}>{opt}</li>
                        ))}
                      </ul>
                    )}

                    <div className="text-xs text-emerald-700 bg-emerald-50 rounded-md px-2.5 py-1.5">
                      <strong>Answer:</strong> {q.correct_answer}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          <Card className="lg:col-span-5 h-fit sticky top-6">
            <CardHeader>
              <h3 className="font-semibold text-slate-900">Highlighted Source Chunks</h3>
              <p className="text-xs text-slate-500">
                Click any question on the left to jump to its verified source quote.
              </p>
            </CardHeader>
            <CardContent className="max-h-[600px] overflow-y-auto space-y-3">
              {chunks.length === 0 ? (
                <p className="text-sm text-slate-500">No source chunks loaded.</p>
              ) : (
                chunks.map((chunk) => {
                  const isMatch = activeChunkId === chunk.id;
                  return (
                    <div
                      key={chunk.id}
                      className={`rounded-lg border p-3 text-xs leading-relaxed transition-colors ${
                        isMatch
                          ? "border-indigo-500 bg-indigo-50/70"
                          : "border-slate-200 bg-slate-50"
                      }`}
                    >
                      <div className="font-medium text-slate-500 mb-1">
                        Chunk #{chunk.chunk_index + 1} • Page {chunk.page_number}
                      </div>
                      <p className="text-slate-800">
                        {isMatch ? highlightText(chunk.content, highlightedQuote) : chunk.content}
                      </p>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </div>
      ) : (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-500">
            No exams generated yet. Click "Generate Exam" to configure a matrix.
          </CardContent>
        </Card>
      )}

      {/* Matrix Config Modal */}
      {showMatrixModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <Card className="w-full max-w-lg">
            <CardHeader className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">Configure Exam Matrix</h2>
              <Button variant="ghost" size="sm" onClick={() => setShowMatrixModal(false)}>
                Close
              </Button>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleGenerate} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Exam Title</label>
                  <input
                    required
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Source Documents (Ready)
                  </label>
                  <div className="max-h-32 overflow-y-auto space-y-1 border border-slate-200 rounded-lg p-2">
                    {readyDocs.map((doc) => (
                      <label key={doc.id} className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          checked={selectedDocIds.includes(doc.id)}
                          onChange={(e) =>
                            setSelectedDocIds((prev) =>
                              e.target.checked
                                ? [...prev, doc.id]
                                : prev.filter((id) => id !== doc.id)
                            )
                          }
                        />
                        <span className="truncate">{doc.filename}</span>
                      </label>
                    ))}
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-1">MCQ Count</label>
                    <input
                      type="number"
                      min={0}
                      max={30}
                      value={mcqCount}
                      onChange={(e) => setMcqCount(Number(e.target.value))}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-1">
                      Short Essay Count
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={20}
                      value={essayCount}
                      onChange={(e) => setEssayCount(Number(e.target.value))}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Topics (comma-separated)
                  </label>
                  <input
                    value={topics}
                    onChange={(e) => setTopics(e.target.value)}
                    placeholder="e.g. Retrieval, Embeddings, RRF"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <Button
                  type="submit"
                  className="w-full"
                  disabled={generateMutation.isPending || selectedDocIds.length === 0}
                >
                  {generateMutation.isPending ? "Generating with Gemini..." : "Generate Exam"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
