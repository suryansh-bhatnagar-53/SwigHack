// Temporary page for sections built in later phases. Each phase replaces one of these in App.jsx.
export default function ComingSoon({ emoji, title, text, phase }) {
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        {emoji}
      </div>
      <h1 className="mt-3 text-xl font-bold">{title}</h1>
      <p className="mt-1 text-stone-500">{text}</p>
      <span className="mt-4 inline-block rounded-full bg-brand-50 px-3 py-1 text-sm font-medium text-brand-600">
        Coming in Phase {phase}
      </span>
    </div>
  );
}
