import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { App } from "@/App";
import { useVerificationStore } from "@/features/exams/stores/verificationStore";
import { formatFileSize, formatSeconds } from "@/shared/lib/utils";

describe("DocuExam Frontend", () => {
  it("renders login page by default when unauthenticated", () => {
    render(<App />);
    expect(screen.getByText(/Sign in to DocuExam AI/i)).toBeInTheDocument();
  });

  it("syncs citation selection in verification store", () => {
    useVerificationStore.getState().selectCitation("q1", "c1", "Hybrid RAG combines");
    const state = useVerificationStore.getState();
    expect(state.activeQuestionId).toBe("q1");
    expect(state.activeChunkId).toBe("c1");
    expect(state.highlightedQuote).toBe("Hybrid RAG combines");
  });

  it("formats file size and countdown seconds accurately", () => {
    expect(formatFileSize(2048)).toBe("2.0 KB");
    expect(formatSeconds(125)).toBe("02:05");
  });
});
