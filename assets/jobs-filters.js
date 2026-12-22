
'use strict';
const UNKNOWN_MATERIAL = 'Unknown';
function materialsOf(parcel) {
  return parcel.siding_families && parcel.siding_families.length > 0 ? parcel.siding_families : [UNKNOWN_MATERIAL];
}
function roofCoverOf(parcel) {
  return parcel.roof_family || UNKNOWN_MATERIAL;
}
function canopyFilterValue(parcel) {
  if (parcel.pct_tree_canopy_nearby !== null && parcel.pct_tree_canopy_nearby !== undefined) {
    return parcel.pct_tree_canopy_nearby;
  }
  if (parcel.components && parcel.components.canopy !== null && parcel.components.canopy !== undefined) {
    return parcel.components.canopy * 100;
  }
  return null;
}
function isClaimedTerritory(parcel, soldTowns) {
  const allowed = new Set(soldTowns.map((t) => t.toLowerCase()));
  return allowed.has((parcel.town || '').toLowerCase());
}
function isStateOnly(parcel) {
  return Boolean(parcel.flags.is_state_only);
}
function hasRealPermitHistory(parcel) {
  return Boolean(parcel.flags.permit_data_available) && !parcel.flags.permit_history_short;
}
function inRange(value, min, max) {
  if (value === null || value === undefined) return true; // unknown passes through, never silently excluded
  if (min !== null && min !== undefined && value < min) return false;
  if (max !== null && max !== undefined && value > max) return false;
  return true;
}
function applyFilters(parcels, filterState, soldTowns, jobSizePercentiles) {
  return parcels.filter((parcel) => {
    if (filterState.towns && filterState.towns.size > 0 && !filterState.towns.has(parcel.town)) {
      return false;
    }
    if (!inRange(parcel.year_built, filterState.yearBuiltMin, filterState.yearBuiltMax)) {
      return false;
    }
    if (!inRange(canopyFilterValue(parcel), filterState.canopyMin, filterState.canopyMax)) {
      return false;
    }
    if (filterState.jobSizePctMin !== null || filterState.jobSizePctMax !== null) {
      const pct = jobSizePercentiles ? jobSizePercentiles.get(parcel.lead_key) : null;
      const pct100 = pct === null || pct === undefined ? null : pct * 100;
      if (!inRange(pct100, filterState.jobSizePctMin, filterState.jobSizePctMax)) {
        return false;
      }
    }
    if (filterState.sidingMaterials && filterState.sidingMaterials.size > 0) {
      const materials = materialsOf(parcel);
      if (!materials.some((m) => filterState.sidingMaterials.has(m))) {
        return false;
      }
    }
    if (filterState.roofCoverMaterials && filterState.roofCoverMaterials.size > 0) {
      if (!filterState.roofCoverMaterials.has(roofCoverOf(parcel))) {
        return false;
      }
    }
    if (filterState.requireRealPermitHistory && !hasRealPermitHistory(parcel)) {
      return false;
    }
    if (!filterState.showStateOnly && isStateOnly(parcel)) {
      return false;
    }
    return true;
  });
}
const DEFAULT_FILTER_STATE = {
  towns: null,
  yearBuiltMin: null,
  yearBuiltMax: null,
  canopyMin: null,
  canopyMax: null,
  jobSizePctMin: null,
  jobSizePctMax: null,
  sidingMaterials: null,
  roofCoverMaterials: null,
  requireRealPermitHistory: false,
  showStateOnly: false,
};
if (typeof module !== 'undefined') {
  module.exports = {
    isClaimedTerritory,
    isStateOnly,
    hasRealPermitHistory,
    materialsOf,
    roofCoverOf,
    canopyFilterValue,
    UNKNOWN_MATERIAL,
    inRange,
    applyFilters,
    DEFAULT_FILTER_STATE,
  };
}
