"use client";

import Image from "next/image";
import { useEffect, useMemo, useState } from "react";
import {
  Cpu,
  FileText,
  Menu,
  Search,
  SquarePen,
  Trash2,
  X,
} from "lucide-react";
import { HEALTH_POLL_INTERVAL_MS, MIN_DOCS_FOR_SEARCH } from "@/constants";
import { checkHealth } from "@/lib/api";
import { DocumentSummary } from "@/types";
import logo from "../images/logo.svg";

interface DocumentSidebarProps {
  documents: DocumentSummary[];
  selectedDocument: DocumentSummary | null;
  onSelect: (document: DocumentSummary) => void;
  onDelete: (document: DocumentSummary) => void;
  onNewDocument: () => void;
}

interface SidebarInnerProps extends DocumentSidebarProps {
  apiOnline: boolean | null;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onCloseMobile?: () => void;
}

function SidebarContent({
  documents,
  selectedDocument,
  onSelect,
  onDelete,
  onNewDocument,
  apiOnline,
  searchQuery,
  onSearchChange,
  onCloseMobile,
}: SidebarInnerProps) {
  const filteredDocuments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return documents;
    return documents.filter((doc) =>
      doc.filename.toLowerCase().includes(query),
    );
  }, [documents, searchQuery]);

  return (
    <>
      {/* Brand header */}
      <div className="flex h-16 shrink-0 items-center justify-between border-b border-white/[0.07] px-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white shadow-xs">
            <Image
              src={logo}
              alt="PDF RAG"
              width={18}
              height={18}
              className="h-[18px] w-[18px]"
            />
          </div>
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-white">
              PDF RAG
            </h1>
            <p className="text-[10px] text-[#8e8ea0]">LangChain · LangGraph</p>
          </div>
        </div>

        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close menu"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-[#8e8ea0] transition-colors hover:bg-white/10 hover:text-white"
          >
            <X size={18} />
          </button>
        )}
      </div>

      {/* New Upload / Chat */}
      <div className="px-3 pt-3 pb-2">
        <button
          type="button"
          onClick={() => {
            onNewDocument();
            onCloseMobile?.();
          }}
          className="
            flex w-full items-center gap-2.5 rounded-xl
            border border-white/10 bg-white/[0.04] px-3 py-2.5
            text-sm font-medium text-[#ececec]
            transition hover:border-white/20 hover:bg-white/10
          "
        >
          <SquarePen size={15} className="shrink-0 text-indigo-400" />
          <span>New document</span>
        </button>

        {documents.length >= MIN_DOCS_FOR_SEARCH && (
          <div className="relative mt-2.5">
            <Search
              size={13}
              className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-[#71717a]"
            />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Filter PDFs..."
              aria-label="Filter documents"
              className="
                w-full rounded-lg border border-white/[0.08] bg-white/[0.03]
                py-1.5 pr-3 pl-8 text-xs text-white
                placeholder:text-[#71717a] focus:border-white/20 focus:outline-none
              "
            />
          </div>
        )}
      </div>

      {/* Document list */}
      <div className="flex-1 overflow-y-auto px-3 pb-4 [&::-webkit-scrollbar]:w-0">
        <div className="mb-1.5 flex items-center justify-between px-2 py-1">
          <p className="text-[11px] font-medium uppercase tracking-wider text-[#8e8ea0]">
            Documents
          </p>
          <span className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[10px] font-medium text-[#a1a1aa]">
            {documents.length}
          </span>
        </div>

        {documents.length === 0 ? (
          <div className="mt-4 flex flex-col items-center gap-2 rounded-xl border border-dashed border-white/10 px-4 py-6 text-center">
            <FileText size={26} className="text-[#4d4d4f]" />
            <p className="text-xs font-medium text-[#a1a1aa]">
              No documents yet
            </p>
            <p className="text-[11px] text-[#6b6b76]">
              Upload a PDF to get started
            </p>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <p className="mt-4 px-2 text-center text-xs text-[#71717a]">
            No matching PDFs
          </p>
        ) : (
          <ul className="space-y-1">
            {filteredDocuments.map((item) => {
              const isSelected =
                selectedDocument?.document_id === item.document_id;

              return (
                <li key={item.document_id}>
                  <div
                    className={`
                      group relative flex items-center justify-between
                      rounded-xl px-2.5 py-2 transition-colors duration-150
                      ${isSelected
                        ? "bg-white/12 text-white"
                        : "text-[#d4d4d8] hover:bg-white/[0.06]"
                      }
                    `}
                  >
                    {isSelected && (
                      <span
                        aria-hidden="true"
                        className="absolute top-2 bottom-2 left-0 w-0.5 rounded-r bg-indigo-400"
                      />
                    )}

                    <button
                      type="button"
                      onClick={() => {
                        onSelect(item);
                        onCloseMobile?.();
                      }}
                      className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
                    >
                      <FileText
                        size={15}
                        className={`shrink-0 ${isSelected ? "text-indigo-400" : "text-[#8e8ea0]"
                          }`}
                      />

                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium leading-snug sm:text-[13px]">
                          {item.filename}
                        </p>
                        <p className="mt-0.5 text-[11px] text-[#8e8ea0]">
                          {item.pages}p · {item.chunks} chunks
                        </p>
                      </div>
                    </button>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDelete(item);
                        onCloseMobile?.();
                      }}
                      aria-label={`Delete ${item.filename}`}
                      className="
                        ml-1 flex h-7 w-7 shrink-0 items-center justify-center
                        rounded-lg text-[#8e8ea0] transition-all duration-150
                        hover:bg-white/10 hover:text-red-400
                        md:opacity-0 md:group-hover:opacity-100 md:focus:opacity-100
                      "
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Footer with live API status */}
      <div className="shrink-0 border-t border-white/[0.08] p-3">
        <div className="flex items-center gap-3 rounded-xl px-2.5 py-2 transition-colors hover:bg-white/[0.05]">
          <div
            className={`flex h-7 w-7 items-center justify-center rounded-full ${apiOnline === false
              ? "bg-red-500/15"
              : apiOnline === true
                ? "bg-emerald-500/15"
                : "bg-zinc-500/15"
              }`}
          >
            <Cpu
              size={14}
              className={
                apiOnline === false
                  ? "text-red-400"
                  : apiOnline === true
                    ? "text-emerald-400"
                    : "text-zinc-400"
              }
            />
          </div>

          <div className="min-w-0 flex-1">
            <p className="text-xs font-medium text-[#ececec]">
              {apiOnline === false
                ? "Backend offline"
                : apiOnline === true
                  ? "System online"
                  : "Checking API..."}
            </p>
            <p className="text-[10px] text-[#8e8ea0]">
              {apiOnline === false
                ? "Unable to reach server"
                : "FastAPI + pgvector"}
            </p>
          </div>

          <span
            className={`h-2 w-2 rounded-full ${apiOnline === false
              ? "bg-red-400 shadow-[0_0_6px_rgba(248,113,113,0.8)]"
              : apiOnline === true
                ? "bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.8)]"
                : "animate-pulse bg-zinc-400"
              }`}
          />
        </div>
      </div>
    </>
  );
}

export default function DocumentSidebar(props: DocumentSidebarProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  useEffect(() => {
    let active = true;

    const verify = async () => {
      const ok = await checkHealth();
      if (active) {
        setApiOnline(ok);
      }
    };

    verify();
    const intervalId = window.setInterval(verify, HEALTH_POLL_INTERVAL_MS);

    return () => {
      active = false;
      window.clearInterval(intervalId);
    };
  }, []);

  return (
    <>
      {/* Mobile top bar */}
      <div className="fixed inset-x-0 top-0 z-40 flex h-14 items-center justify-between bg-[#171717] px-3 text-white shadow-sm md:hidden">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white">
            <Image
              src={logo}
              alt="PDF RAG"
              width={18}
              height={18}
              className="h-[18px] w-[18px]"
            />
          </div>
          <h1 className="text-[15px] font-semibold">PDF RAG</h1>
        </div>

        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          aria-label="Open documents menu"
          aria-expanded={mobileMenuOpen}
          className="flex h-9 w-9 items-center justify-center rounded-lg text-[#8e8ea0] transition-colors hover:bg-white/10 hover:text-white"
        >
          <Menu size={21} />
        </button>
      </div>

      {/* Mobile backdrop */}
      {mobileMenuOpen && (
        <button
          type="button"
          aria-label="Close documents menu"
          onClick={() => setMobileMenuOpen(false)}
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] md:hidden"
        />
      )}

      {/* Mobile drawer */}
      <aside
        className={`
          fixed inset-y-0 left-0 z-50 flex w-[280px] flex-col
          bg-[#171717] text-white shadow-2xl
          transition-transform duration-200 ease-out md:hidden
          ${mobileMenuOpen ? "translate-x-0" : "-translate-x-full"}
        `}
      >
        <SidebarContent
          {...props}
          apiOnline={apiOnline}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onCloseMobile={() => setMobileMenuOpen(false)}
        />
      </aside>

      {/* Desktop sidebar */}
      <aside className="hidden w-[268px] shrink-0 flex-col bg-[#171717] text-white md:flex">
        <SidebarContent
          {...props}
          apiOnline={apiOnline}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
        />
      </aside>
    </>
  );
}
