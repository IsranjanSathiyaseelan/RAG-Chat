"use client";

import { useState } from "react";
import { ChevronDown, FileText } from "lucide-react";
import { SOURCE_PREVIEW_CHAR_LIMIT } from "@/constants";
import { Reference } from "@/types";

interface SourcesProps {
  references: Reference[];
}

export default function Sources({ references }: SourcesProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [expandedChunks, setExpandedChunks] = useState<Record<number, boolean>>(
    {},
  );

  if (!references || references.length === 0) {
    return null;
  }

  const uniquePages = Array.from(
    new Set(references.map((ref) => ref.page_number)),
  ).sort((a, b) => a - b);

  const toggleChunk = (chunkId: number) => {
    setExpandedChunks((prev) => ({
      ...prev,
      [chunkId]: !prev[chunkId],
    }));
  };

  return (
    <div className="mt-2.5">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        aria-expanded={isOpen}
        className="
          inline-flex items-center gap-2 rounded-xl border border-zinc-200
          bg-white px-3 py-1.5 text-xs font-medium text-zinc-600
          shadow-2xs transition-colors hover:bg-zinc-50 hover:text-zinc-900
        "
      >
        <FileText size={13} className="text-indigo-500" />
        <span>
          {references.length} source{references.length !== 1 ? "s" : ""}
          {uniquePages.length > 0 && (
            <span className="ml-1 text-zinc-400">
              · p.{uniquePages.join(", ")}
            </span>
          )}
        </span>
        <ChevronDown
          size={13}
          className={`text-zinc-400 transition-transform duration-200 ${
            isOpen ? "rotate-180" : ""
          }`}
        />
      </button>

      {isOpen && (
        <div className="animate-fade-in-up mt-2 space-y-2 rounded-2xl border border-zinc-200/90 bg-white p-3 shadow-xs">
          {references.map((reference, index) => {
            const isLong =
              reference.source_text.length > SOURCE_PREVIEW_CHAR_LIMIT;
            const isExpanded = Boolean(expandedChunks[reference.chunk_id]);

            return (
              <div
                key={`${reference.chunk_id}-${index}`}
                className="rounded-xl border border-zinc-100 bg-zinc-50/80 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-zinc-700">
                    Source {index + 1}
                  </span>
                  <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-medium text-zinc-500 ring-1 ring-zinc-200/70">
                    Page {reference.page_number}
                  </span>
                </div>

                <p
                  className={`mt-1.5 whitespace-pre-wrap leading-relaxed text-zinc-600 ${
                    !isExpanded && isLong ? "line-clamp-3" : ""
                  }`}
                >
                  {reference.source_text}
                </p>

                {isLong && (
                  <button
                    type="button"
                    onClick={() => toggleChunk(reference.chunk_id)}
                    className="mt-1.5 text-[11px] font-medium text-indigo-600 hover:text-indigo-700"
                  >
                    {isExpanded ? "Show less" : "Read full excerpt"}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
