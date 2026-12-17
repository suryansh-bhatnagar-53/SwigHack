// Shared "loading" and "something went wrong" views, so every page handles them the same way.

export function ErrorBox({ message, onRetry }) {
  return (
    <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm" role="alert">
      <p className="font-semibold text-red-700">😕 Something went wrong</p>
      <p className="mt-1 text-red-700">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-3 rounded-full bg-brand-500 px-4 py-1.5 font-semibold text-white hover:bg-brand-600"
        >
          Try again
        </button>
      )}
    </div>
  );
}

export function SkeletonCards({ count = 4 }) {
  return (
    <div className="grid grid-cols-1 gap-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex animate-pulse gap-3 rounded-2xl bg-white p-3 ring-1 ring-stone-200">
          <div className="h-24 w-24 shrink-0 rounded-xl bg-stone-200" />
          <div className="flex-1 space-y-2 py-1">
            <div className="h-4 w-2/3 rounded bg-stone-200" />
            <div className="h-3 w-1/2 rounded bg-stone-200" />
            <div className="h-3 w-3/4 rounded bg-stone-200" />
          </div>
        </div>
      ))}
    </div>
  );
}
