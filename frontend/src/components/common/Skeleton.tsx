export function TableSkeleton({ rows = 5, cols = 6 }: { rows?: number; cols?: number }) {
  return (
    <>
      {Array.from({ length: rows }).map((_, r) => (
        <tr key={r} className="animate-pulse">
          {Array.from({ length: cols }).map((__, c) => (
            <td key={c} className="py-3 px-4">
              <div className="h-3.5 bg-slate-800/70 rounded w-full max-w-[140px]" />
            </td>
          ))}
        </tr>
      ))}
    </>
  );
}

export function CardSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 animate-pulse space-y-2.5">
          <div className="h-3 w-24 bg-slate-800 rounded" />
          <div className="h-7 w-20 bg-slate-800 rounded" />
          <div className="h-2.5 w-32 bg-slate-800/80 rounded" />
        </div>
      ))}
    </div>
  );
}

