"use client";

import { FormEvent, useEffect, useState } from "react";

type Props = {
  onSubmit: (query: string) => void;
  loading: boolean;
  initialValue?: string;
};

export function SearchForm({ onSubmit, loading, initialValue = "NVIDIA" }: Props) {
  const [query, setQuery] = useState(initialValue);

  useEffect(() => {
    setQuery(initialValue);
  }, [initialValue]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) return;
    onSubmit(query.trim());
  }

  return (
    <form onSubmit={handleSubmit} className="search-form">
      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Enter company name or ticker"
        aria-label="Company name or ticker"
      />
      <button type="submit" disabled={loading}>
        {loading ? "Running agents..." : "Generate Memo"}
      </button>
    </form>
  );
}
