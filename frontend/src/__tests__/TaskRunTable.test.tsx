// Copyright (c) 2026 Mechemsi. All rights reserved.
// Licensed under AGPLv3. See LICENSE file.
// Commercial licensing: info@mechemsi.com

import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, it, expect } from "vitest";
import TaskRunTable from "../components/runs/TaskRunTable";
import type { TaskRun } from "../types";

const baseMockRun: TaskRun = {
  id: 1,
  run_type: "ai_task",
  task_id: "TASK-1",
  project_id: "proj-1",
  title: "Fix bug",
  description: "Fix the login bug",
  branch_name: "feature/ai-TASK-1",
  status: "running",
  current_phase: "coding",
  retry_count: 0,
  error_message: null,
  pr_url: null,
  approved: null,
  rejection_reason: null,
  parent_run_id: null,
  flow_prompt_id: null,
  total_cost_usd: null,
  execution_mode: "structured",
  kind: "task",
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  started_at: null,
  completed_at: null,
};

const mockRun = baseMockRun;

describe("TaskRunTable", () => {
  it("shows empty message when no runs", () => {
    render(<MemoryRouter><TaskRunTable runs={[]} /></MemoryRouter>);
    expect(screen.getByText("No runs found.")).toBeInTheDocument();
  });

  it("renders rows for runs", () => {
    render(<MemoryRouter><TaskRunTable runs={[mockRun]} /></MemoryRouter>);
    expect(screen.getByText("Fix bug")).toBeInTheDocument();
    expect(screen.getByText("proj-1")).toBeInTheDocument();
  });

  it("links to run detail page", () => {
    render(<MemoryRouter><TaskRunTable runs={[mockRun]} /></MemoryRouter>);
    const link = screen.getByText("Fix bug").closest("a");
    expect(link).toHaveAttribute("href", "/runs/1");
  });

  it("shows the server instead of the phase", () => {
    const runs = [{ ...baseMockRun, server_name: "worker-2" }, { ...baseMockRun, id: 2, server_name: null }];
    render(<MemoryRouter><TaskRunTable runs={runs} /></MemoryRouter>);
    expect(screen.getByText("Server")).toBeInTheDocument();
    expect(screen.queryByText("Phase")).not.toBeInTheDocument();
    expect(screen.getByText("worker-2")).toBeInTheDocument();
    expect(screen.queryByText("coding")).not.toBeInTheDocument();
  });

  it("shows a colored type badge per run kind", () => {
    const runs = (["task", "test", "fix", "review"] as const).map((kind, i) => ({
      ...baseMockRun,
      id: i + 1,
      kind,
    }));
    render(<MemoryRouter><TaskRunTable runs={runs} /></MemoryRouter>);
    expect(screen.getByText("Type")).toBeInTheDocument();
    expect(screen.getByText("fix")).toHaveClass("text-amber-300");
    expect(screen.getByText("review")).toHaveClass("text-fuchsia-300");
    expect(screen.getByText("test")).toHaveClass("text-teal-300");
    expect(screen.getByText("task")).toHaveClass("text-sky-300");
  });

});