import { Loader2 } from "lucide-react";

export default function Loading() {
  return (
    <main className="flex h-screen items-center justify-center bg-zinc-50 px-4">
      <div className="flex flex-col items-center gap-3 rounded-2xl border border-zinc-200/80 bg-white px-8 py-6 shadow-sm">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-900 text-white">
          <Loader2 size={20} className="animate-spin" />
        </div>
        <div className="text-center">
          <p className="text-sm font-semibold text-zinc-900">
            Loading workspace
          </p>
          <p className="mt-0.5 text-xs text-zinc-500">
            Fetching your documents...
          </p>
        </div>
      </div>
    </main>
  );
}
