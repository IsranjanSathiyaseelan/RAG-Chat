"use client";

import { FilePlus2, FileText, Sparkles, Trash2 } from "lucide-react";
import { DocumentSummary } from "@/types";

interface HeaderProps {
  document: DocumentSummary | null;
  onNewDocument: () => void;
  onDeleteDocument: () => void;
}

export default function Header({
  document,
  onNewDocument,
  onDeleteDocument,
}: HeaderProps) {
  return (
    <header
      className="
        relative z-30 mt-14 flex h-16 shrink-0
        items-center justify-between gap-4
        border-b border-zinc-200/80 bg-white/95
        px-4 backdrop-blur sm:px-8 md:mt-0
      "
    >
      {/* Document title & metadata */}
      <div className="flex min-w-0 items-center gap-3">
        {document ? (
          <>
            <div className="hidden h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-zinc-100 text-zinc-700 sm:flex">
              <FileText size={17} />
            </div>
            <div className="min-w-0">
              <h2 className="truncate text-sm font-semibold text-zinc-900 sm:text-base">
                {document.filename}
              </h2>
              <div className="mt-0.5 flex items-center gap-2 text-[11px] text-zinc-500">
                <span>
                  {document.pages} page{document.pages === 1 ? "" : "s"}
                </span>
                <span aria-hidden="true">·</span>
                <span>
                  {document.chunks} chunk{document.chunks === 1 ? "" : "s"}
                </span>
              </div>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-2.5">
            <h2 className="truncate text-base font-semibold text-zinc-900 sm:text-lg">
              Document Intelligence
            </h2>
            <span className="hidden items-center gap-1 rounded-full border border-indigo-200/80 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700 sm:inline-flex">
              <Sparkles size={11} />
              LangGraph RAG
            </span>
          </div>
        )}
      </div>

      {/* Right-side actions */}
      {document && (
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={onNewDocument}
            className="
              hidden items-center gap-1.5 rounded-xl
              border border-zinc-200 bg-white px-3 py-2
              text-xs font-medium text-zinc-700
              transition hover:bg-zinc-50 hover:text-zinc-900
              sm:inline-flex
            "
          >
            <FilePlus2 size={14} />
            Upload PDF
          </button>

          <button
            type="button"
            onClick={onDeleteDocument}
            aria-label={`Delete ${document.filename}`}
            className="
              inline-flex items-center gap-1.5 rounded-xl
              border border-red-200/80 bg-white px-3 py-2
              text-xs font-medium text-red-600
              transition hover:border-red-300 hover:bg-red-50
            "
          >
            <Trash2 size={14} />
            <span className="hidden sm:inline">Delete</span>
          </button>
        </div>
      )}
    </header>
  );
}
