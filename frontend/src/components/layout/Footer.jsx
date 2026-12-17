// Small print at the bottom of every page. Says plainly that nothing here is real.
export default function Footer({ dataMode }) {
  return (
    <footer className="border-t border-stone-200 bg-white">
      <div className="mx-auto max-w-6xl px-4 py-4 text-center text-xs text-stone-500 md:text-left">
        <span className="font-semibold text-stone-600">SquadSync</span> · student prototype ·
        Powered by Swiggy data ({dataMode ?? "mock"}) · No real orders or payments
      </div>
    </footer>
  );
}
