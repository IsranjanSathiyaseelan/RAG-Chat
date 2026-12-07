"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  X,
} from "lucide-react";
import {
  TOAST_AUTO_DISMISS_MS,
  TOAST_DUPLICATE_WINDOW_MS,
  TOAST_RETENTION_WINDOW_MS,
} from "@/constants";
import { ToastType } from "@/enums";
import { ToastItem } from "@/types";

interface ToastContextValue {
  showToast: (message: string, type?: ToastType) => void;
  toast: {
    success: (message: string) => void;
    error: (message: string) => void;
    warning: (message: string) => void;
    info: (message: string) => void;
  };
}

const ToastContext = createContext<ToastContextValue | null>(null);

function ToastNotification({
  item,
  onDismiss,
}: {
  item: ToastItem;
  onDismiss: (id: string) => void;
}) {
  useEffect(() => {
    const timeoutId = window.setTimeout(
      () => onDismiss(item.id),
      TOAST_AUTO_DISMISS_MS,
    );
    return () => window.clearTimeout(timeoutId);
  }, [item.id, onDismiss]);

  let border = "border-zinc-200";
  let icon = <Info className="h-5 w-5 shrink-0 text-blue-500" />;

  if (item.type === ToastType.SUCCESS) {
    border = "border-emerald-200";
    icon = <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-500" />;
  } else if (item.type === ToastType.ERROR) {
    border = "border-red-200";
    icon = <AlertCircle className="h-5 w-5 shrink-0 text-red-500" />;
  } else if (item.type === ToastType.WARNING) {
    border = "border-amber-200";
    icon = <AlertTriangle className="h-5 w-5 shrink-0 text-amber-500" />;
  }

  return (
    <div
      role={item.type === ToastType.ERROR ? "alert" : "status"}
      className={`
        pointer-events-auto flex items-start gap-3 rounded-2xl border bg-white p-4
        text-zinc-800 shadow-lg shadow-zinc-900/5 transition-all duration-300 ${border}
      `}
    >
      {icon}
      <div className="min-w-0 flex-1 wrap-anywhere text-xs font-medium leading-5">
        {item.message}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(item.id)}
        aria-label="Close notification"
        className="rounded-lg p-0.5 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-600"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  // Store recent messages to prevent duplicates
  const recentMessagesRef = useRef<Map<string, number>>(new Map());
  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const showToast = useCallback(
    (message: string, type: ToastType = ToastType.INFO) => {
      const trimmed = message.trim();
      if (!trimmed) return;

      const now = Date.now();
      const messageKey = `${type}:${trimmed}`;
      const lastShown = recentMessagesRef.current.get(messageKey);
      if (lastShown !== undefined && now - lastShown < TOAST_DUPLICATE_WINDOW_MS) {
        return;
      }
      recentMessagesRef.current.set(messageKey, now);

      // Clean up old entries
      for (const [msg, timestamp] of recentMessagesRef.current.entries()) {
        if (now - timestamp > TOAST_RETENTION_WINDOW_MS) {
          recentMessagesRef.current.delete(msg);
        }
      }

      const id = `${now}-${Math.random().toString(36).substring(2, 7)}`;
      const newToast: ToastItem = { id, message: trimmed, type };

      setToasts((prev) => [...prev, newToast]);

    },
    [],
  );

  const success = useCallback(
    (message: string) => showToast(message, ToastType.SUCCESS),
    [showToast],
  );
  const error = useCallback(
    (message: string) => showToast(message, ToastType.ERROR),
    [showToast],
  );
  const warning = useCallback(
    (message: string) => showToast(message, ToastType.WARNING),
    [showToast],
  );
  const info = useCallback(
    (message: string) => showToast(message, ToastType.INFO),
    [showToast],
  );

  const toast = useMemo(
    () => ({ success, error, warning, info }),
    [success, error, warning, info],
  );

  return (
    <ToastContext.Provider value={{ showToast, toast }}>
      {children}
      <div
        className="pointer-events-none fixed inset-x-5 bottom-5 z-50 ml-auto flex max-w-sm flex-col gap-2.5"
      >
        {toasts.map((item) => (
          <ToastNotification key={item.id} item={item} onDismiss={removeToast} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return context;
}
