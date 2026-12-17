import { Link } from "react-router";

export default function NotFoundPage() {
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      <div className="text-5xl" aria-hidden="true">
        🛵💨
      </div>
      <h1 className="mt-3 text-xl font-bold">This page went out for delivery</h1>
      <p className="mt-1 text-stone-500">…and never came back.</p>
      <Link to="/" className="mt-4 inline-block font-semibold text-brand-600 hover:underline">
        Back to home
      </Link>
    </div>
  );
}
