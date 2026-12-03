// Copyright (c) 2026 Mechemsi. All rights reserved.
// Licensed under AGPLv3. See LICENSE file.
// Commercial licensing: info@mechemsi.com

import { describe, it, expect, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { GraphUsage } from "../api";

vi.mock("../api", () => ({ getGraphUsage: vi.fn() }));

import CodeGraphCard from "../components/graph/CodeGraphCard";
import { compact } from "../components/graph/graphFormat";
import { savedPoints } from "../utils/chartPoints";
import { getGraphUsage } from "../api";

const sums = (runs: number, calls: number, saved: number, pct: number) => ({
  runs, calls, saved_tokens: saved, saved_usd: 5.1, returned_chars: 21_000, full_chars: 214_000, saved_pct: pct,
});

const DATA: GraphUsage = {
  range: "7d",
  total_runs: 58,
  since: "2026-11-16",
  totals: sums(41, 312, 1_840_000, 91),
  agents: { claude: 30, codex: 11 },
  days: [{ date: "2026-11-22", saved_tokens: 1_840_000 }],
  workers: [
    { name: "worker-1", ...sums(28, 214, 1_250_000, 93) },
    { name: "worker-2", ...sums(13, 98, 590_000, 90) },
  ],
  run_tokens: { calls: 20, tokens_per_call: 1_250_000, turns_per_call: 31.5, turn_calls: 12 },
};

describe("CodeGraphCard", () => {
  beforeEach(() => {
    vi.mocked(getGraphUsage).mockReset().mockResolvedValue(DATA);
  });

  it("shows the tiles and the worker table with a total", async () => {
    render(<CodeGraphCard />);
    const tiles = await screen.findByTestId("graph-tiles");
    expect(screen.queryByTestId("graph-summary")).toBeNull();
    expect(tiles).toHaveTextContent("41 / 58");
    expect(tiles).toHaveTextContent("71% · claude 30, codex 11");
    expect(tiles).toHaveTextContent("7.6 per run");
    expect(tiles).toHaveTextContent("1.84M");
    expect(tiles).toHaveTextContent("≈ $5.10 at input price");
    expect(tiles).toHaveTextContent("sent 21k of 214k chars");
    expect(tiles).toHaveTextContent("Read savings91%");
    expect(tiles).toHaveTextContent("Tokens per call1.25M31.5 turns · 20 calls");
    expect(tiles).not.toHaveTextContent("vs before");
    const rows = within(screen.getByTestId("graph-workers")).getAllByRole("row");
    expect(rows.map((r) => r.textContent)).toEqual([
      "WorkerRunsCallsSaved%",
      "worker-1282141.25M93%",
      "worker-21398590k90%",
      "Total413121.84M91%",
    ]);
  });

  it("shows over-reading as negative savings in red", async () => {
    const over = { ...sums(1, 9, -12_790, -24), returned_chars: 260_455, full_chars: 209_292 };
    const workers = [{ name: "worker-1", ...over }];
    vi.mocked(getGraphUsage).mockResolvedValue({ ...DATA, totals: over, workers });
    render(<CodeGraphCard />);
    const tiles = await screen.findByTestId("graph-tiles");
    expect(tiles).toHaveTextContent("Tokens saved-13k");
    expect(within(tiles).getByText("-24%")).toHaveClass("text-red-400");
    const cells = within(screen.getByTestId("graph-workers")).getAllByRole("cell");
    expect(cells.map((c) => c.textContent)).toEqual(["worker-1", "1", "9", "-13k", "-24%"]);
    expect(cells[4]).toHaveClass("text-red-400");
  });

  it("shows Codex shell reads of source files under the saved share", async () => {
    const run_tokens = { ...DATA.run_tokens, shell_reads: 7, shell_read_calls: 3 };
    vi.mocked(getGraphUsage).mockResolvedValue({ ...DATA, run_tokens });
    render(<CodeGraphCard />);
    expect(await screen.findByTestId("graph-tiles")).toHaveTextContent("sent 21k of 214k chars · 7 shell reads (Codex)");
  });

  it("reloads for another range", async () => {
    render(<CodeGraphCard />);
    await screen.findByTestId("graph-tiles");
    fireEvent.click(screen.getByRole("button", { name: "30d" }));
    await waitFor(() => expect(getGraphUsage).toHaveBeenLastCalledWith("30d"));
    expect(screen.getByRole("button", { name: "30d" })).toHaveAttribute("aria-pressed", "true");
  });

  it("offers 7, 14 and 30 day ranges only", async () => {
    render(<CodeGraphCard />);
    await screen.findByTestId("graph-tiles");
    const ranges = within(screen.getByRole("group", { name: "Time range" })).getAllByRole("button");
    expect(ranges.map((b) => b.textContent)).toEqual(["7d", "14d", "30d"]);
    fireEvent.click(screen.getByRole("button", { name: "14d" }));
    await waitFor(() => expect(getGraphUsage).toHaveBeenLastCalledWith("14d"));
  });

  it("leaves days without graph use out of the chart", () => {
    const days = [
      { date: "2026-11-27", saved_tokens: 0 },
      { date: "2026-11-28", saved_tokens: -400 },
      { date: "2026-11-29", saved_tokens: 0 },
      { date: "2026-12-02", saved_tokens: 450_000 },
    ];
    expect(savedPoints(days)).toEqual([
      { date: "11-28", saved: -400 },
      { date: "12-02", saved: 450_000 },
    ]);
  });

  it("shows the error", async () => {
    vi.mocked(getGraphUsage).mockReset().mockRejectedValue(new Error("boom"));
    render(<CodeGraphCard />);
    expect(await screen.findByText("Could not load graph usage: boom")).toBeInTheDocument();
  });

  it("formats token counts compactly", () => {
    expect(compact(950)).toBe("950");
    expect(compact(812_000)).toBe("812k");
    expect(compact(1_840_000)).toBe("1.84M");
    expect(compact(12_300_000)).toBe("12.3M");
    expect(compact(-12_790)).toBe("-13k");
    expect(compact(-950)).toBe("-950");
  });
});
