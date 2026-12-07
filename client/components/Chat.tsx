"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowUp,
  Bot,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";

import {
  DEFAULT_TOP_K,
  MAX_TEXTAREA_HEIGHT_PX,
  SUGGESTED_QUESTIONS,
  TOP_K_OPTIONS,
} from "@/constants";
import { MessageRole } from "@/enums";
import { askQuestion, getChatHistory } from "@/lib/api";
import { ChatMessage } from "@/types";
import { useToast } from "@/components/Toast";
import Message from "./Message";

interface ChatProps {
  documentId: number;
  filename?: string;
}

function createMessageId(): string {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function Chat({ documentId, filename }: ChatProps) {
  const { toast } = useToast();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState<number>(DEFAULT_TOP_K);
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [error, setError] = useState("");
  const [reloadNonce, setReloadNonce] = useState(0);
  const canSend = !loading && !loadingHistory && !historyError;

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    let cancelled = false;

    const load = async () => {
      try {
        const history = await getChatHistory(documentId);
        if (cancelled) return;

        const formattedMessages: ChatMessage[] = [];
        for (const item of history) {
          formattedMessages.push({
            id: `user-${item.id}`,
            role: MessageRole.USER,
            content: item.question,
          });
          formattedMessages.push({
            id: `assistant-${item.id}`,
            role: MessageRole.ASSISTANT,
            content: item.answer,
          });
        }
        setMessages(formattedMessages);
      } catch (err: unknown) {
        if (cancelled) return;
        let msg = "Unable to load previous chats for this document.";
        if (typeof err === "object" && err !== null && "response" in err) {
          const errorData = (
            err as { response?: { data?: { detail?: string } } }
          ).response?.data;
          if (typeof errorData?.detail === "string") {
            msg = errorData.detail;
          }
        } else if (err instanceof Error) {
          msg = err.message;
        }
        setHistoryError(msg);
        toast.error(msg);
      } finally {
        if (!cancelled) {
          setLoadingHistory(false);
        }
      }
    };

    load();
    return () => {
      cancelled = true;
    };
  }, [documentId, reloadNonce, toast]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const adjustTextareaHeight = (el: HTMLTextAreaElement | null) => {
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT_PX)}px`;
  };

  const sendQuestion = async (text?: string) => {
    const finalQuestion = (text ?? question).trim();

    if (!finalQuestion) {
      toast.warning("Please enter a question.");
      return;
    }

    if (!canSend) {
      return;
    }

    setError("");

    const userMessageId = createMessageId();
    const userMessage: ChatMessage = {
      id: userMessageId,
      role: MessageRole.USER,
      content: finalQuestion,
    };

    setMessages((previous) => [...previous, userMessage]);
    setQuestion("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
    setLoading(true);

    try {
      const response = await askQuestion({
        document_id: documentId,
        question: finalQuestion,
        top_k: topK,
      });

      const assistantMessage: ChatMessage = {
        id: createMessageId(),
        role: MessageRole.ASSISTANT,
        content: response.answer,
        references: response.references,
        usage: response.usage,
      };

      setMessages((previous) => [...previous, assistantMessage]);
    } catch (err: unknown) {
      // Remove unsaved optimistic user turn and restore text for easy retry
      setMessages((previous) =>
        previous.filter((item) => item.id !== userMessageId),
      );
      setQuestion((current) => current || finalQuestion);

      let message = "Something went wrong while generating the answer.";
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
      toast.error(message);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    sendQuestion();
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-zinc-50/60">
      <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
        <div className="mx-auto w-full max-w-4xl">
          {loadingHistory ? (
            <div className="flex min-h-[50vh] flex-col items-center justify-center text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-zinc-200 bg-white text-indigo-600 shadow-xs">
                <Loader2 size={22} className="animate-spin" />
              </div>
              <p className="mt-4 text-sm font-semibold text-zinc-800">
                Loading conversation...
              </p>
              <p className="mt-1 text-xs text-zinc-400">
                Retrieving message history for this document
              </p>
            </div>
          ) : historyError ? (
            <div className="flex min-h-[50vh] flex-col items-center justify-center text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-red-100 text-red-600">
                <AlertCircle size={24} />
              </div>
              <p className="mt-4 text-sm font-semibold text-zinc-800">
                Failed to load conversation history
              </p>
              <p className="mt-1 max-w-sm text-xs text-zinc-500">
                {historyError}
              </p>
              <button
                type="button"
                onClick={() => {
                  setHistoryError("");
                  setLoadingHistory(true);
                  setReloadNonce((n) => n + 1);
                }}
                className="mt-4 inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-2 text-xs font-semibold text-zinc-700 shadow-xs transition hover:bg-zinc-50"
              >
                <RefreshCw size={14} />
                Retry
              </button>
            </div>
          ) : messages.length === 0 ? (
            <div className="flex min-h-[55vh] items-center justify-center">
              <div className="w-full max-w-2xl text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-zinc-200/80 bg-white shadow-xs">
                  <Bot size={26} className="text-indigo-600" />
                </div>

                <h2 className="mt-5 text-xl font-semibold tracking-tight text-zinc-900 sm:text-2xl">
                  Ready to explore{" "}
                  <span className="text-indigo-600">
                    {filename || "your document"}
                  </span>
                </h2>

                <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-zinc-500">
                  Ask anything about this PDF. LangGraph will retrieve relevant
                  excerpts, verify relevance, and cite exact pages.
                </p>

                <div className="mt-7 grid gap-3 sm:grid-cols-2">
                  {SUGGESTED_QUESTIONS.map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => sendQuestion(suggestion)}
                      className="
                        group rounded-2xl border border-zinc-200/90 bg-white
                        p-4 text-left text-sm text-zinc-700 shadow-2xs
                        transition hover:border-indigo-300 hover:bg-indigo-50/40
                      "
                    >
                      <div className="mb-1.5 flex items-center gap-2 text-xs font-medium text-zinc-400 group-hover:text-indigo-600">
                        <Sparkles size={14} />
                        <span>Suggested prompt</span>
                      </div>
                      <span className="font-medium text-zinc-800">
                        {suggestion}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-6">
              {messages.map((message) => (
                <Message key={message.id} message={message} />
              ))}

              {loading && (
                <div className="animate-fade-in-up flex gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-zinc-200/80 bg-white shadow-2xs">
                    <Bot size={17} className="text-indigo-600" />
                  </div>

                  <div className="flex items-center gap-3 rounded-2xl rounded-bl-md border border-zinc-200/90 bg-white px-4 py-3.5 shadow-xs">
                    <div className="flex items-center gap-1.5">
                      <span className="h-2 w-2 animate-pulse-dot rounded-full bg-indigo-600" />
                      <span
                        className="h-2 w-2 animate-pulse-dot rounded-full bg-indigo-600"
                        style={{ animationDelay: "0.2s" }}
                      />
                      <span
                        className="h-2 w-2 animate-pulse-dot rounded-full bg-indigo-600"
                        style={{ animationDelay: "0.4s" }}
                      />
                    </div>
                    <span className="text-xs font-medium text-zinc-400">
                      Searching document & verifying context...
                    </span>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="mx-auto mb-3 w-full max-w-4xl px-4 sm:px-8">
          <div className="flex items-center justify-between gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-600">
            <div className="flex items-center gap-2">
              <AlertCircle size={16} className="shrink-0" />
              <span>{error}</span>
            </div>
            <button
              type="button"
              onClick={() => setError("")}
              className="text-xs font-medium text-red-500 hover:text-red-700"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      <div className="border-t border-zinc-200/80 bg-white/95 px-4 py-3.5 backdrop-blur sm:px-8">
        <form onSubmit={handleSubmit} className="mx-auto max-w-4xl">
          <div className="flex items-end gap-2.5 rounded-2xl border border-zinc-200 bg-zinc-50/80 p-2 shadow-xs transition focus-within:border-indigo-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-indigo-100">
            <textarea
              ref={textareaRef}
              value={question}
              onChange={(event) => {
                setQuestion(event.target.value);
                adjustTextareaHeight(event.target);
                if (error) setError("");
              }}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  sendQuestion();
                }
              }}
              disabled={!canSend}
              rows={1}
              placeholder={
                loadingHistory
                  ? "Loading chat history..."
                  : "Ask a question about your document... (Enter to send, Shift+Enter for new line)"
              }
              className="
                max-h-36 min-h-11 flex-1 resize-none bg-transparent
                px-3 py-2.5 text-sm text-zinc-900 outline-none
                placeholder:text-zinc-400 disabled:opacity-50
              "
            />

            <button
              type="submit"
              disabled={!canSend || !question.trim()}
              aria-label="Send question"
              className="
                flex h-10 w-10 shrink-0 items-center justify-center
                rounded-xl bg-zinc-900 text-white transition
                hover:bg-zinc-800 disabled:cursor-not-allowed disabled:bg-zinc-300
              "
            >
              {loading ? (
                <Loader2 size={17} className="animate-spin" />
              ) : (
                <ArrowUp size={18} />
              )}
            </button>
          </div>

          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-zinc-400">
            <span>
              Answers are generated strictly from retrieved PDF excerpts.
            </span>
            <label className="inline-flex items-center gap-1.5">
              <span>Sources:</span>
              <select
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                disabled={loading}
                aria-label="Number of retrieved sources"
                className="rounded-md border border-zinc-200 bg-white px-1.5 py-0.5 text-[11px] font-medium text-zinc-600 outline-none focus:border-indigo-400"
              >
                {TOP_K_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    Top {option}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </form>
      </div>
    </div>
  );
}
