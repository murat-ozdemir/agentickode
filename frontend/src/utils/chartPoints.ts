// Copyright (c) 2026 Mechemsi. All rights reserved.
// Licensed under AGPLv3. See LICENSE file.
// Commercial licensing: info@mechemsi.com

// bimetri patch: daily bar chart points; days without data are skipped instead of drawn as gaps.
import type { DistributionDim, GraphUsage, RunDistribution } from "../api";

/** One stacked bar per day with runs (Task Distribution). */
export function historyPoints(data: RunDistribution, dim: DistributionDim) {
  return data.days
    .filter((d) => d.total > 0)
    .map((d) => ({ date: d.date.slice(5), ...d.by[dim] }));
}

/** One bar per day with graph use (Code graph). */
export function savedPoints(days: GraphUsage["days"]) {
  return days
    .filter((d) => d.saved_tokens !== 0)
    .map((d) => ({ date: d.date.slice(5), saved: d.saved_tokens }));
}
