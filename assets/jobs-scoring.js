
'use strict';
const COMPONENT_ORDER = ['property', 'canopy', 'storm', 'siding', 'jobSize', 'saleRecency'];
function computeScore(components, weights, spendBonus) {
  let weightedSum = 0;
  let totalWeight = 0;
  for (const key of COMPONENT_ORDER) {
    const value = components[key];
    if (value === null || value === undefined) continue;
    const weight = weights[key] || 0;
    weightedSum += weight * value;
    totalWeight += weight;
  }
  let score = totalWeight > 0 ? weightedSum / totalWeight : 0;
  // `score_property`'s spend bonus: a 0-1 `spend` component (recent window/
  // door/deck/porch permits, see `willingness_to_spend_score`) adds at most
  // `spendBonus` on top of the weighted average, capped at 1. Applies only
  // when the config's `spend_bonus` is > 0; a row with no `spend` component
  // (every teaser row, whose embedded score is computed without it) adds 0.
  if (spendBonus > 0 && components.spend !== null && components.spend !== undefined) {
    score = Math.min(1, score + spendBonus * components.spend);
  }
  return score;
}
function percentileRank(sortedValues, value) {
  if (value === null || value === undefined) return null;
  if (sortedValues.length === 0) return null;
  if (sortedValues.length === 1) return 1.0;
  let lo = 0;
  let hi = sortedValues.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (sortedValues[mid] <= value) lo = mid + 1;
    else hi = mid;
  }
  // lo is now the count of values <= value.
  return lo / sortedValues.length;
}
function computeJobSizeComponent(parcel, sortedSqft, sortedAssessedValue) {
  if (parcel.living_area_sqft !== null && parcel.living_area_sqft !== undefined) {
    const rank = percentileRank(sortedSqft, parcel.living_area_sqft);
    if (rank !== null) return rank;
  }
  if (parcel.assessed_value !== null && parcel.assessed_value !== undefined) {
    const rank = percentileRank(sortedAssessedValue, parcel.assessed_value);
    if (rank !== null) return rank;
  }
  return 0.5;
}
function computeSaleRecencyComponent(parcel, sortedSaleYears) {
  if (parcel.last_sale_year === null || parcel.last_sale_year === undefined) return 0.5;
  const rank = percentileRank(sortedSaleYears, parcel.last_sale_year);
  if (rank === null) return 0.5;
  return 1 - rank;
}
function compareLeadsDesc(a, b) {
  if (a.score !== b.score) return b.score - a.score;
  const aSqft = a.living_area_sqft || 0;
  const bSqft = b.living_area_sqft || 0;
  if (aSqft !== bSqft) return bSqft - aSqft;
  const aYear = a.year_built || 0;
  const bYear = b.year_built || 0;
  if (aYear !== bYear) return aYear - bYear; // oldest (smallest year_built) first
  if (a.parcel_id === b.parcel_id) return 0;
  return a.parcel_id < b.parcel_id ? 1 : -1; // descending (reverse=True) lexicographic
}
function constantComponentKeys(parcels, keys) {
  const constant = new Set();
  if (!parcels.length) return constant;
  for (const key of keys) {
    const first = parcels[0].components ? parcels[0].components[key] : undefined;
    if (first === null || first === undefined) continue;
    if (parcels.every((p) => p.components && p.components[key] === first)) constant.add(key);
  }
  return constant;
}
function scoreBreakdown(components, weights, constantKeys) {
  const rows = [];
  COMPONENT_ORDER.forEach((key, order) => {
    const value = components[key];
    if (value === null || value === undefined) return;
    const weight = weights[key] || 0;
    if (!(weight > 0)) return;
    rows.push({
      key,
      value,
      weight,
      contribution: weight * value,
      constant: Boolean(constantKeys && constantKeys.has(key)),
      order,
    });
  });
  rows.sort(compareBreakdownRows);
  return rows;
}
// Non-constant rows first, then biggest contribution, then component order.
function compareBreakdownRows(a, b) {
  if (a.constant !== b.constant) return a.constant ? 1 : -1;
  if (a.contribution !== b.contribution) return b.contribution - a.contribution;
  return a.order - b.order;
}
function pointsBreakdown(components, weights, constantKeys, spendBonus) {
  const rows = scoreBreakdown(components, weights, constantKeys);
  const totalWeight = rows.reduce((sum, r) => sum + r.weight, 0);
  if (!(totalWeight > 0)) return { score: 0, rows: [] };
  rows.forEach((r) => {
    r.possibleExact = (r.weight / totalWeight) * 100;
    r.earnedExact = r.possibleExact * r.value;
  });
  const hasSpend = spendBonus > 0 && components.spend !== null && components.spend !== undefined;
  if (hasSpend) {
    rows.push({
      key: 'spend',
      value: components.spend,
      weight: null,
      contribution: spendBonus * components.spend,
      constant: false,
      order: COMPONENT_ORDER.length,
      possibleExact: spendBonus * 100,
      earnedExact: spendBonus * components.spend * 100,
    });
    rows.sort(compareBreakdownRows);
  }
  rows.forEach((r) => {
    r.possible = Math.round(r.possibleExact);
    r.earned = Math.min(Math.round(r.earnedExact), r.possible);
  });
  const score = Math.round(computeScore(components, weights, spendBonus) * 100);
  const possibleTarget = 100 + (hasSpend ? Math.round(spendBonus * 100) : 0);
  const byPossibleDesc = rows.slice().sort((a, b) => b.possibleExact - a.possibleExact || a.order - b.order);
  let diff = possibleTarget - rows.reduce((sum, r) => sum + r.possible, 0);
  for (const r of byPossibleDesc) {
    if (diff === 0) break;
    const step = diff > 0 ? diff : Math.max(diff, -r.possible);
    r.possible += step;
    diff -= step;
  }
  rows.forEach((r) => {
    r.earned = Math.min(r.earned, r.possible);
  });
  diff = score - rows.reduce((sum, r) => sum + r.earned, 0);
  for (const r of byPossibleDesc) {
    if (diff === 0) break;
    const step = diff > 0 ? Math.min(diff, r.possible - r.earned) : Math.max(diff, -r.earned);
    r.earned += step;
    diff -= step;
  }
  return { score, rows };
}
function rankLeads(parcels, weights, jobSizeComponents, saleRecencyComponents, spendBonus) {
  const scored = parcels.map((parcel) => {
    const components = {
      property: parcel.components.property,
      canopy: parcel.components.canopy,
      storm: parcel.components.storm,
      siding: parcel.components.siding,
      jobSize: jobSizeComponents ? jobSizeComponents.get(parcel.lead_key) : undefined,
      saleRecency: saleRecencyComponents ? saleRecencyComponents.get(parcel.lead_key) : undefined,
      spend: parcel.components.spend,
    };
    const score = computeScore(components, weights, spendBonus);
    return Object.assign({}, parcel, { score, _components: components });
  });
  scored.sort(compareLeadsDesc);
  scored.forEach((lead, index) => {
    lead.rank = index + 1;
  });
  return scored;
}
// `module` doesn't exist in a browser <script> tag -- guarded so this
// file can be `require()`d by Node tests AND inlined verbatim into the
// page by the build scripts, with the same functions landing as plain
// globals either way (see this file's own module docstring).
if (typeof module !== 'undefined') {
  module.exports = {
    COMPONENT_ORDER,
    computeScore,
    percentileRank,
    computeJobSizeComponent,
    computeSaleRecencyComponent,
    compareLeadsDesc,
    constantComponentKeys,
    scoreBreakdown,
    pointsBreakdown,
    rankLeads,
  };
}
