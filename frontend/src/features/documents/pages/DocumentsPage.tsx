import { useState, type DragEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import { Eye, FileText, Trash2, UploadCloud } from "lucide-react";
import { documentsApi } from "@/features/documents/api/documentsApi";
import type { DocumentStatus } from "@/core/types/domain";
import { Badge } from "@/shared/components/ui/Badge";
import { Button } from "@/shared/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/shared/components/ui/Card";

const statusTone: Record<DocumentStatus, "info" | "success" | "danger"> = {
  PROCESSING: "info",
  READY: "success",
  FAILED: "danger",
};

const MAX_BYTES = 20 * 1024 * 1024;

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
      return items.some((d) => d.status === "PROCESSING") ? 3000 : false;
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
    onError: (err: unknown) => {
      if (axios.isAxiosError(err)) {
        const data = err.response?.data as { error_code?: string; message?: string } | undefined;
        if (data?.message) {
          setUploadError(`${data.error_code ?? "ERROR"}: ${data.message}`);
          return;
        }
      }
      setUploadError("Upload failed. Ensure file is a valid PDF or DOCX under 20 MB.");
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
      setUploadError("UNSUPPORTED_FILE_TYPE: Only .pdf and .docx files are supported.");
      return;
    }
    if (file.size === 0) {
      setUploadError("EMPTY_FILE: Cannot upload an empty 0 KB file.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setUploadError("FILE_TOO_LARGE: Maximum allowed size is 20 MB.");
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
          Upload PDF or DOCX materials (≤ 20 MB). Celery chunks & embeds them for Hybrid RAG.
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
        <p className="text-xs text-slate-500 mt-1">
          Max 20 MB • Password-protected or scanned image-only PDFs are rejected
        </p>
        <label className="mt-4 inline-block">
          <input
            type="file"
            accept=".pdf,.docx"
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />
          <span className="inline-flex items-center px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 cursor-pointer">
            {uploadMutation.isPending ? "Validating & Uploading..." : "Select File"}
          </span>
        </label>
        {uploadError && (
          <p className="mt-3 text-sm font-medium text-rose-600">{uploadError}</p>
        )}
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
                        {doc.page_count} pages • Hash: {doc.file_hash.slice(0, 10)}…
                      </p>
                      {doc.error_message && (
                        <p className="text-xs text-rose-600 truncate">{doc.error_message}</p>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Badge tone={statusTone[doc.status]}>{doc.status}</Badge>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedDocId(doc.id)}
                      disabled={doc.status !== "READY"}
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
              <p className="text-sm text-slate-500">
                Select a READY document to inspect its structure-aware chunks.
              </p>
            ) : chunks.length === 0 ? (
              <p className="text-sm text-slate-500">No chunks found.</p>
            ) : (
              chunks.map((c) => (
                <div key={c.id} className="rounded-lg border border-slate-200 p-3 bg-slate-50">
                  <div className="flex items-center justify-between text-xs text-slate-500 mb-1">
                    <span>Chunk #{c.chunk_index + 1}</span>
                    <span>Page {c.page_num}</span>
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
