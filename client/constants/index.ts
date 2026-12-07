// API & Health
export const SERVER_UNAVAILABLE_MESSAGE = "Server is not working.";
export const HEALTH_CHECK_TIMEOUT_MS = 3000;
export const HEALTH_POLL_INTERVAL_MS = 30000;

// Upload
export const MAX_FILE_SIZE_MB = 10;
export const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;
export const PDF_MIME_TYPE = "application/pdf";
export const PDF_EXTENSION = ".pdf";

// Sidebar
export const MIN_DOCS_FOR_SEARCH = 3;

// Chat & Sources
export const DEFAULT_TOP_K = 5;
export const TOP_K_OPTIONS = [3, 5, 8] as const;
export const MAX_TEXTAREA_HEIGHT_PX = 144;
export const SOURCE_PREVIEW_CHAR_LIMIT = 220;

export const SUGGESTED_QUESTIONS = [
  "What is this document about?",
  "Summarize the key points.",
  "What are the main conclusions?",
  "Highlight any important metrics or dates.",
] as const;

// Toast notifications
export const TOAST_DUPLICATE_WINDOW_MS = 2500;
export const TOAST_RETENTION_WINDOW_MS = 5000;
export const TOAST_AUTO_DISMISS_MS = 4000;
export const COPY_FEEDBACK_DURATION_MS = 1800;
