// A dashed box marking where a later phase's feature will appear.
export default function PhasePlaceholder({ title, phase, children }) {
  return (
    <div className="rounded-2xl border-2 border-dashed border-stone-300 p-4 text-sm text-stone-500">
      <p className="font-semibold text-stone-600">{title}</p>
      <p className="mt-1">{children}</p>
      <span className="mt-2 inline-block rounded-full bg-stone-200 px-2 py-0.5 text-xs font-medium">Phase {phase}</span>
    </div>
  );
}
