import { useState, type DragEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, FileText, Trash2, UploadCloud } from "lucide-react";
import { documentsApi } from "@/features/documents/api/documentsApi";
import type { DocumentStatus } from "@/core/types/domain";
import { formatFileSize } from "@/shared/lib/utils";
import { Badge } from "@/shared/components/ui/Badge";
import { Button } from "@/shared/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/shared/components/ui/Card";

const statusTone: Record<DocumentStatus, "warning" | "info" | "success" | "danger"> = {
  pending: "warning",
  processing: "info",
  ready: "success",
  failed: "danger",
};

export function DocumentsPage() {
  const queryClient = useQueryClient();
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const { data: documents = [], isLoading } = useQuery({
    queryKey: ["documents"],
    queryFn: documentsApi.list,
    refetchInterval: (query) => {
      const items = query.state.data ?? [];
      const hasPending = items.some((d) => d.status === "pending" || d.status === "processing");
      return hasPending ? 3000 : false;
    },
  });

  const { data: chunks = [] } = useQuery({
    queryKey: ["document-chunks", selectedDocId],
    queryFn: () => documentsApi.getChunks(selectedDocId!),
    enabled: Boolean(selectedDocId),
  });

  const uploadMutation = useMutation({
    mutationFn: documentsApi.upload,
    onSuccess: () => {
      setUploadError(null);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: () => {
      setUploadError("Upload failed. Ensure file is a valid PDF or DOCX under 25 MB.");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: documentsApi.remove,
    onSuccess: () => {
      if (selectedDocId) setSelectedDocId(null);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    const ext = file.name.toLowerCase();
    if (!ext.endsWith(".pdf") && !ext.endsWith(".docx")) {
      setUploadError("Only .pdf and .docx files are supported.");
      return;
    }
    uploadMutation.mutate(file);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Document Knowledge Base</h1>
        <p className="text-sm text-slate-500">
          Upload PDF or DOCX materials. Celery chunks & embeds them for Hybrid RAG.
        </p>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
          isDragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300 bg-white"
        }`}
      >
        <UploadCloud className="mx-auto h-10 w-10 text-indigo-500 mb-3" />
        <p className="text-sm font-medium text-slate-800">
          Drag and drop a PDF or DOCX here, or click to browse
        </p>
        <p className="text-xs text-slate-500 mt-1">Maximum file size: 25 MB</p>
        <label className="mt-4 inline-block">
          <input
            type="file"
            accept=".pdf,.docx"
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />
          <span className="inline-flex items-center px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 cursor-pointer">
            {uploadMutation.isPending ? "Uploading..." : "Select File"}
          </span>
        </label>
        {uploadError && <p className="mt-3 text-sm text-rose-600">{uploadError}</p>}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-7">
          <CardHeader>
            <h2 className="font-semibold text-slate-900">Uploaded Documents</h2>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0">
            {isLoading ? (
              <p className="p-5 text-sm text-slate-500">Loading documents...</p>
            ) : documents.length === 0 ? (
              <p className="p-5 text-sm text-slate-500">No documents uploaded yet.</p>
            ) : (
              documents.map((doc) => (
                <div key={doc.id} className="p-4 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <FileText className="h-5 w-5 text-slate-400 shrink-0" />
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-slate-900 truncate">{doc.filename}</p>
                      <p className="text-xs text-slate-500">
                        {formatFileSize(doc.file_size)} • {doc.page_count} pages
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Badge tone={statusTone[doc.status]}>{doc.status}</Badge>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedDocId(doc.id)}
                      disabled={doc.status !== "ready"}
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Inspect
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => deleteMutation.mutate(doc.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                    </Button>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <h2 className="font-semibold text-slate-900">Chunk Inspector</h2>
          </CardHeader>
          <CardContent className="max-h-[460px] overflow-y-auto space-y-3">
            {!selectedDocId ? (
              <p className="text-sm text-slate-500">Select a ready document to inspect its chunks.</p>
            ) : chunks.length === 0 ? (
              <p className="text-sm text-slate-500">No chunks found.</p>
            ) : (
              chunks.map((c) => (
                <div key={c.id} className="rounded-lg border border-slate-200 p-3 bg-slate-50">
                  <div className="flex items-center justify-between text-xs text-slate-500 mb-1">
                    <span>Chunk #{c.chunk_index + 1}</span>
                    <span>
                      Page {c.page_number} • {c.token_count} words
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">{c.content}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
