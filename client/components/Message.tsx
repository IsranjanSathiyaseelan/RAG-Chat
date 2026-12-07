"use client";

import { useEffect, useState } from "react";
import { Bot, Check, Copy, User } from "lucide-react";
import { COPY_FEEDBACK_DURATION_MS } from "@/constants";
import { MessageRole } from "@/enums";
import { ChatMessage } from "@/types";
import Sources from "./Sources";
import { useToast } from "./Toast";

interface MessageProps {
  message: ChatMessage;
}

export default function Message({ message }: MessageProps) {
  const isUser = message.role === MessageRole.USER;
  const { toast } = useToast();
  const [copiedAt, setCopiedAt] = useState<number | null>(null);
  const copied = copiedAt !== null;

  useEffect(() => {
    if (copiedAt === null) return;

    const timeoutId = window.setTimeout(
      () => setCopiedAt(null),
      COPY_FEEDBACK_DURATION_MS,
    );
    return () => window.clearTimeout(timeoutId);
  }, [copiedAt]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopiedAt(performance.now());
    } catch {
      setCopiedAt(null);
      toast.error("Unable to copy the answer.");
    }
  };

  const inputTokens =
    typeof message.usage?.input_tokens === "number"
      ? message.usage.input_tokens
      : undefined;
  const outputTokens =
    typeof message.usage?.output_tokens === "number"
      ? message.usage.output_tokens
      : undefined;
  const totalTokens =
    typeof message.usage?.total_tokens === "number"
      ? message.usage.total_tokens
      : undefined;

  return (
    <div
      className={`
        animate-fade-in-up flex gap-3
        ${isUser ? "justify-end" : "justify-start"}
      `}
    >
      {!isUser && (
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-zinc-200/80 bg-white shadow-2xs">
          <Bot size={17} className="text-indigo-600" />
        </div>
      )}

      <div className="min-w-0 max-w-[85%] sm:max-w-[80%]">
        <div
          className={`
            rounded-2xl px-4 py-3
            ${
              isUser
                ? "rounded-br-md bg-zinc-900 text-white shadow-xs"
                : "rounded-bl-md border border-zinc-200/90 bg-white text-zinc-800 shadow-xs"
            }
          `}
        >
          <p className="wrap-anywhere whitespace-pre-wrap text-sm leading-6">
            {message.content}
          </p>
        </div>

        {!isUser && (
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleCopy}
              aria-label={copied ? "Answer copied" : "Copy answer"}
              className="
                inline-flex items-center gap-1 rounded-lg px-2 py-1
                text-[11px] font-medium text-zinc-400
                transition hover:bg-zinc-200/60 hover:text-zinc-700
              "
            >
              {copied ? (
                <>
                  <Check size={12} className="text-emerald-600" />
                  <span className="text-emerald-600">Copied</span>
                </>
              ) : (
                <>
                  <Copy size={12} />
                  <span>Copy</span>
                </>
              )}
            </button>

            {typeof totalTokens === "number" && totalTokens > 0 && (
              <span className="text-[11px] text-zinc-400">
                {typeof inputTokens === "number" &&
                typeof outputTokens === "number"
                  ? `${inputTokens.toLocaleString()} in · ${outputTokens.toLocaleString()} out · ${totalTokens.toLocaleString()} total tokens`
                  : `${totalTokens.toLocaleString()} tokens`}
              </span>
            )}
          </div>
        )}

        {!isUser && message.references && message.references.length > 0 && (
          <Sources references={message.references} />
        )}
      </div>

      {isUser && (
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-zinc-200 text-zinc-700">
          <User size={17} />
        </div>
      )}
    </div>
  );
}
