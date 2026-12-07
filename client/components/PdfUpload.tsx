"use client";

import { ChangeEvent, DragEvent, KeyboardEvent, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Loader2,
  LoaderCircle,
  Upload,
  UploadCloud,
  X,
} from "lucide-react";

import {
  MAX_FILE_SIZE_BYTES,
  MAX_FILE_SIZE_MB,
  PDF_EXTENSION,
  PDF_MIME_TYPE,
} from "@/constants";
import { UploadStatus } from "@/enums";
import { uploadDocument } from "@/lib/api";
import { UploadDocumentResponse } from "@/types";
import { useToast } from "@/components/Toast";

interface PdfUploadProps {
  onUploaded: (document: UploadDocumentResponse) => void;
}

export default function PdfUpload({ onUploaded }: PdfUploadProps) {
  const { toast } = useToast();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const uploadInProgress = useRef(false);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [status, setStatus] = useState<UploadStatus>(UploadStatus.IDLE);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [error, setError] = useState("");
  const isBusy =
    status === UploadStatus.UPLOADING || status === UploadStatus.PROCESSING;

  const validateFile = (file: File): string => {
    const isPdf =
      file.type === PDF_MIME_TYPE ||
      (["", "application/x-pdf", "application/octet-stream"].includes(file.type) &&
        file.name.toLowerCase().endsWith(PDF_EXTENSION));
    if (!isPdf) {
      return "Only PDF files are allowed.";
    }
    if (file.size === 0) {
      return "The PDF file is empty.";
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return `PDF file must be ${MAX_FILE_SIZE_MB} MB or smaller.`;
    }

    return "";
  };

  const handleFile = (file: File) => {
    if (uploadInProgress.current) return;

    const validationError = validateFile(file);
    setSelectedFile(validationError ? null : file);
    setStatus(UploadStatus.IDLE);
    setUploadPercent(0);
    setError(validationError);
    if (validationError) toast.error(validationError);
  };

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      handleFile(file);
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    if (isBusy || !event.dataTransfer.types.includes("Files")) {
      return;
    }
    setDragActive(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    if (
      event.relatedTarget instanceof Node &&
      event.currentTarget.contains(event.relatedTarget)
    ) return;
    setDragActive(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragActive(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      handleFile(file);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (uploadInProgress.current) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      inputRef.current?.click();
    }
  };

  const handleUpload = async () => {
    if (!selectedFile || uploadInProgress.current) return;

    uploadInProgress.current = true;
    let progress = 0;
    setStatus(UploadStatus.UPLOADING);
    setUploadPercent(0);
    setError("");

    let result: UploadDocumentResponse;
    try {
      result = await uploadDocument(selectedFile, (percent) => {
        progress = percent;
        setUploadPercent(percent);
        if (percent === 100) {
          setStatus(UploadStatus.PROCESSING);
        }
      });
    } catch (err: unknown) {
      let message = "Unable to process the PDF. Please try again.";

      if (typeof err === "object" && err !== null && "response" in err) {
        const errorData = (err as { response?: { data?: { detail?: string } } })
          .response?.data;
        if (typeof errorData?.detail === "string") {
          message = errorData.detail;
        }
      } else if (err instanceof Error) {
        message = err.message;
      }

      setError(message);
      if (progress < 100) {
        toast.error(`PDF upload failure: ${message}`);
      } else {
        toast.error(`PDF processing failure: ${message}`);
      }
      setStatus(UploadStatus.ERROR);
      return;
    } finally {
      uploadInProgress.current = false;
    }

    setSelectedFile(null);
    setStatus(UploadStatus.IDLE);
    setUploadPercent(0);
    toast.success(`Processed "${result.filename}" (${result.chunks} chunks).`);
    onUploaded(result);
  };

  const removeFile = () => {
    if (uploadInProgress.current) return;
    setSelectedFile(null);
    setStatus(UploadStatus.IDLE);
    setUploadPercent(0);
    setError("");

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  return (
    <div className="w-full">
      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        disabled={isBusy}
        onChange={handleInputChange}
        className="hidden"
        aria-label="Upload PDF file"
      />
      <div
        role="button"
        tabIndex={isBusy ? -1 : 0}
        aria-disabled={isBusy}
        onKeyDown={handleKeyDown}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => {
          if (!uploadInProgress.current) {
            inputRef.current?.click();
          }
        }}
        className={`
          group relative cursor-pointer rounded-3xl border-2 border-dashed
          p-7 text-center transition-all duration-200 sm:p-9
          focus:outline-none focus:ring-2 focus:ring-indigo-500/40
          ${isBusy
            ? "cursor-not-allowed border-zinc-200 bg-zinc-50 opacity-60"
            : dragActive
              ? "border-indigo-500 bg-indigo-50/50 shadow-sm"
              : "border-zinc-200 bg-white hover:border-indigo-300 hover:bg-zinc-50/60"
          }
        `}
      >
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 transition-transform duration-200 group-hover:scale-105">
          <UploadCloud size={28} />
        </div>

        <h3 className="text-base font-semibold text-zinc-900 sm:text-lg">
          {dragActive ? "Drop your PDF here" : "Upload your PDF"}
        </h3>

        <p className="mt-1.5 text-sm text-zinc-500">
          Drag and drop a file here, or{" "}
          <span className="font-medium text-indigo-600">browse</span>
        </p>

        <p className="mt-3 text-xs text-zinc-400">
          PDF format · Up to {MAX_FILE_SIZE_MB} MB
        </p>
      </div>

      {/* Selected file card */}
      {selectedFile && (
        <div className="animate-fade-in-up mt-4 rounded-2xl border border-zinc-200 bg-white p-4 text-left shadow-sm sm:p-5">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-red-50 text-red-500">
              <FileText size={20} />
            </div>

            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-zinc-900">
                {selectedFile.name}
              </p>
              <p className="mt-0.5 text-xs text-zinc-500">
                {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
              </p>
            </div>

            {!isBusy && (
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation();
                  removeFile();
                }}
                aria-label="Remove selected file"
                className="rounded-lg p-2 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X size={17} />
              </button>
            )}
          </div>

          {status === UploadStatus.UPLOADING && (
            <div className="mt-4 rounded-xl border border-indigo-100 bg-indigo-50/50 p-3.5">
              <div className="flex items-center gap-3">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-100">
                  <Upload size={16} className="text-indigo-600" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-indigo-950">
                      Uploading PDF...
                    </span>
                    <span className="font-medium text-indigo-700">
                      {uploadPercent}%
                    </span>
                  </div>
                  <div
                    role="progressbar"
                    aria-label="PDF upload progress"
                    aria-valuenow={uploadPercent}
                    className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-indigo-100"
                  >
                    <div
                      className="h-full rounded-full bg-indigo-600 transition-all duration-200"
                      style={{ width: `${uploadPercent}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>
          )}

          {status === UploadStatus.PROCESSING && (
            <div className="mt-4 rounded-xl border border-zinc-200/80 bg-zinc-50 p-3.5">
              <div className="flex items-center gap-3">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-zinc-200/70">
                  <LoaderCircle
                    size={16}
                    className="animate-spin text-zinc-700"
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-zinc-900">
                      Indexing document...
                    </span>
                    <span className="text-[11px] font-medium text-zinc-500">
                      Chunking & embedding
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-zinc-200">
                    <div className="h-full w-3/4 animate-pulse rounded-full bg-indigo-600" />
                  </div>
                </div>
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              handleUpload();
            }}
            disabled={isBusy}
            className="
              mt-4 flex w-full items-center justify-center gap-2
              rounded-xl bg-zinc-900 px-4 py-3
              text-sm font-semibold text-white
              transition hover:bg-zinc-800
              disabled:cursor-not-allowed disabled:opacity-60
            "
          >
            {status === UploadStatus.UPLOADING ? (
              <>
                <Loader2 size={17} className="animate-spin" />
                Uploading PDF...
              </>
            ) : status === UploadStatus.PROCESSING ? (
              <>
                <Loader2 size={17} className="animate-spin" />
                Chunking & Embedding...
              </>
            ) : (
              <>
                <CheckCircle2 size={17} />
                Upload & Process
              </>
            )}
          </button>
        </div>
      )}

      {error && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-left text-sm text-red-600">
          <AlertCircle size={17} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
