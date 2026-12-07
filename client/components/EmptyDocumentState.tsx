"use client";

import { BookOpenCheck, MessagesSquare, ShieldCheck } from "lucide-react";
import PdfUpload from "./PdfUpload";
import { UploadDocumentResponse } from "@/types";

interface EmptyDocumentStateProps {
  onUploaded: (document: UploadDocumentResponse) => void;
}

const highlights = [
  {
    icon: BookOpenCheck,
    label: "Page citations",
    detail: "Every answer links to source chunks",
  },
  {
    icon: MessagesSquare,
    label: "Follow-up memory",
    detail: "Context-aware multi-turn chat",
  },
  {
    icon: ShieldCheck,
    label: "PDF-grounded",
    detail: "Answers only from your document",
  },
];

export default function EmptyDocumentState({
  onUploaded,
}: EmptyDocumentStateProps) {
  return (
    <div className="flex flex-1 items-center justify-center overflow-y-auto px-4 py-10 sm:px-6">
      <div className="mx-auto flex w-full max-w-xl flex-col items-center text-center">
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 sm:text-3xl">
          Chat with your PDF
        </h1>

        <p className="mt-2 max-w-md text-sm leading-6 text-zinc-500">
          Upload a document to index its pages with LangChain embeddings and ask
          questions grounded in the source text.
        </p>

        <div className="mt-7 w-full">
          <PdfUpload onUploaded={onUploaded} />
        </div>

        <div className="mt-7 grid w-full grid-cols-1 gap-3 text-left sm:grid-cols-3">
          {highlights.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                className="rounded-2xl border border-zinc-200/80 bg-white/80 p-3.5 shadow-2xs"
              >
                <div className="flex items-center gap-2 text-xs font-semibold text-zinc-800">
                  <Icon size={15} className="text-indigo-600" />
                  <span>{item.label}</span>
                </div>
                <p className="mt-1 text-[11px] leading-4 text-zinc-500">
                  {item.detail}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
