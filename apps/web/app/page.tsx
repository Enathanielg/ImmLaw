"use client";

import { useEffect, useState } from "react";

type UpdateItem = {
  id: string;
  title: string;
  teaser?: string;
  published_at?: string;
  canonical_url: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export default function Home() {
  const [items, setItems] = useState<UpdateItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);

  async function fetchUpdates() {
    const response = await fetch(`${API_BASE}/updates`);
    if (!response.ok) {
      throw new Error("Failed to load updates");
    }
    const data = await response.json();
    setItems(data);
  }

  async function manualRefresh() {
    setLoading(true);
    try {
      await fetch(`${API_BASE}/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ adapters: [] }),
      });
      setLastChecked(new Date());
      await fetchUpdates();
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchUpdates().catch((error) => {
      console.error(error);
    });
  }, []);

  return (
    <main className="app-shell">
      <header className="app-header">
        <h1 className="app-title">US Immigration Updates</h1>
        <div className="header-controls">
          {lastChecked && <span>Last checked: {lastChecked.toLocaleString()}</span>}
          <button onClick={manualRefresh} disabled={loading} className="refresh-button">
            {loading ? "Refreshing…" : "Manual Refresh"}
          </button>
        </div>
      </header>

      {items.length === 0 ? (
        <div className="empty-state">No updates yet. Try Manual Refresh.</div>
      ) : (
        <section className="card-grid">
          {items.map((item) => (
            <article key={item.id} className="update-card">
              <div className="card-meta">
                <span className="source-badge">Federal Register</span>
                <span className="card-date">
                  {item.published_at ? new Date(item.published_at).toLocaleDateString() : "—"}
                </span>
              </div>
              <h2 className="card-title">{item.title}</h2>
              {item.teaser ? <p className="card-teaser">{item.teaser}</p> : null}
              <div className="card-links">
                <a href={item.canonical_url} target="_blank" rel="noreferrer">
                  Open source document
                </a>
              </div>
              <button className="save-button" type="button">
                Save
              </button>
            </article>
          ))}
        </section>
      )}
    </main>
  );
}
