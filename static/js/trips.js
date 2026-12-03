import { api, escapeHtml, formatPkr, moneyTable, setStatus } from "./api.js";
import { loadReports } from "./reports.js";

const $ = (id) => document.getElementById(id);
let catalogue = { destinations: [], destination_types: [], travel_categories: [] };
let currentEstimate = null;
let editingTripId = null;
let pendingEditDraft = null;
let busy = false;

export async function initTrips() {
  await loadDestinations();
  $("tripForm").addEventListener("submit", handleEstimate);
  $("optimizeTripBtn").addEventListener("click", handleOptimize);
  $("saveTripBtn").addEventListener("click", handleSave);
  $("confirmTripEditBtn").addEventListener("click", handleConfirmEdit);
  $("cancelTripEditBtn").addEventListener("click", () => resetEditing());
  $("tripDestinationType").addEventListener("change", referenceChanged);
  $("tripDestination").addEventListener("change", updatePreferenceOptions);
  $("tripCategory").addEventListener("change", updatePreferenceOptions);
  $("savedTrips").addEventListener("click", handleSavedTripAction);
  await loadTrips();
}

async function loadDestinations() {
  catalogue = await api("/api/destinations");
  $("tripDisclaimer").textContent = catalogue.cost_disclaimer;
  fillSelect($("tripDestinationType"), catalogue.destination_types);
  $("tripDestination").innerHTML = `<option value="">Auto-select by type</option>${catalogue.destinations.map((d) => `<option value="${escapeHtml(d.id)}">${escapeHtml(d.name)} (${escapeHtml(d.category)})</option>`).join("")}`;
  updatePreferenceOptions();
}

function fillSelect(select, values) {
  select.innerHTML = values.map((value) => `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join("");
}

function referenceDestination() {
  const selectedId = $("tripDestination").value;
  const direct = catalogue.destinations.find((item) => item.id === selectedId);
  if (direct) return direct;
  const type = $("tripDestinationType").value;
  const matches = catalogue.destinations.filter((item) => type === "Any" || item.category === type);
  return matches[0] || catalogue.destinations[0];
}

function updatePreferenceOptions() {
  const destination = referenceDestination();
  if (!destination) return;
  const categories = Object.keys(destination.travel_options).sort();
  fillSelect($("tripCategory"), categories);
  const category = categories.includes($("tripCategory").value) ? $("tripCategory").value : categories[0];
  $("tripCategory").value = category;
  fillSelect($("tripTransport"), Object.keys(destination.travel_options[category].transport).sort());
  fillSelect($("tripAccommodation"), Object.keys(destination.travel_options[category].accommodation).sort());
}

function referenceChanged() {
  if ($("tripDestination").value) {
    const selected = catalogue.destinations.find((item) => item.id === $("tripDestination").value);
    if (selected && $("tripDestinationType").value !== "Any" && selected.category !== $("tripDestinationType").value) {
      $("tripDestination").value = "";
    }
  }
  updatePreferenceOptions();
}

function collectPayload() {
  const payload = {
    budget: $("tripBudget").value,
    travellers: Number($("tripTravellers").value),
    destination_id: $("tripDestination").value,
    departure_city: $("tripDeparture").value.trim(),
    days: Number($("tripDays").value),
    nights: Number($("tripNights").value),
    travel_category: $("tripCategory").value,
    transportation_preference: $("tripTransport").value,
    accommodation_preference: $("tripAccommodation").value,
    destination_type: $("tripDestinationType").value,
  };
  if (!payload.destination_id && payload.destination_type === "Any") {
    throw new Error("Choose a destination or a specific destination type.");
  }
  if (payload.nights > payload.days) {
    throw new Error("Nights cannot exceed days.");
  }
  return payload;
}

function setBusy(value) {
  busy = value;
  for (const id of ["estimateTripBtn", "optimizeTripBtn", "saveTripBtn", "confirmTripEditBtn"]) {
    $(id).disabled = value;
  }
}

async function handleEstimate(event) {
  event.preventDefault();
  if (busy) return;
  setBusy(true);
  try {
    currentEstimate = await api("/api/trips/estimate", { method: "POST", body: collectPayload() });
    renderEstimate(currentEstimate);
    renderItinerary(currentEstimate.itinerary);
    setStatus($("tripStatus"), "Estimate calculated. Nothing has been saved yet.");
  } catch (error) {
    setStatus($("tripStatus"), error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function handleOptimize() {
  if (busy) return;
  setBusy(true);
  try {
    const result = await api("/api/trips/optimize", { method: "POST", body: collectPayload() });
    renderAlternatives(result);
    setStatus($("tripStatus"), result.messages.join(" "));
  } catch (error) {
    setStatus($("tripStatus"), error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function handleSave() {
  if (busy) return;
  setBusy(true);
  try {
    const payload = collectPayload();
    if (editingTripId) {
      pendingEditDraft = null;
      $("confirmTripEditBtn").classList.add("hidden");
      const preview = await api(`/api/trips/${encodeURIComponent(editingTripId)}/preview-edit`, {
        method: "POST", body: payload,
      });
      pendingEditDraft = payload;
      renderComparison(preview);
      $("confirmTripEditBtn").classList.remove("hidden");
      setStatus($("tripStatus"), "Review the before/after comparison, then confirm or cancel.");
    } else {
      const estimate = await api("/api/trips/estimate", { method: "POST", body: payload });
      if (!window.confirm(`Save this confirmed trip to ${estimate.destination.name} for ${formatPkr(estimate.costs.total)}?`)) return;
      const saved = await api("/api/trips", { method: "POST", body: estimate.inputs });
      setStatus($("tripStatus"), `Trip saved: ${saved.id}`);
      currentEstimate = saved;
      await loadTrips();
    }
  } catch (error) {
    setStatus($("tripStatus"), error.message, "error");
  } finally {
    setBusy(false);
  }
}

async function handleConfirmEdit() {
  if (busy || !editingTripId) return;
  setBusy(true);
  try {
    if (!pendingEditDraft) {
      throw new Error("Preview the edit again before confirming it.");
    }
    await api(`/api/trips/${encodeURIComponent(editingTripId)}`, {
      method: "PUT", body: { draft: pendingEditDraft, confirm: true },
    });
    resetEditing("Confirmed trip updated.");
    await loadTrips();
  } catch (error) {
    setStatus($("tripStatus"), error.message, "error");
  } finally {
    setBusy(false);
  }
}

function resetEditing(message = "Edit cancelled. Saved trip unchanged.") {
  editingTripId = null;
  pendingEditDraft = null;
  $("tripForm").reset();
  $("tripDestinationType").value = "Any";
  updatePreferenceOptions();
  $("cancelTripEditBtn").classList.add("hidden");
  $("confirmTripEditBtn").classList.add("hidden");
  $("tripComparison").classList.add("hidden");
  $("saveTripBtn").textContent = "Confirm & save trip";
  setStatus($("tripStatus"), message);
}

function renderEstimate(estimate) {
  const f = estimate.feasibility;
  const c = estimate.costs;
  const badgeClass = f.status === "Over Budget" ? "over" : "good";
  $("tripEstimate").classList.remove("placeholder");
  $("tripEstimate").innerHTML = `
    <div class="estimate__head">
      <div>
        <p class="panel-label">Destination</p>
        <h3>${escapeHtml(estimate.destination.name)}</h3>
        <p class="estimate__meta">${escapeHtml(estimate.inputs.travellers)} traveller(s) · ${escapeHtml(estimate.inputs.days)} days / ${escapeHtml(estimate.inputs.nights)} nights</p>
      </div>
      <span class="badge ${badgeClass}">${escapeHtml(f.status)}</span>
    </div>
    <div class="stat-grid stat-grid--3">
      <div class="stat"><p class="stat__label">Total estimate</p><p class="stat__value">${formatPkr(c.total)}</p></div>
      <div class="stat ${Number(f.remaining_budget) < 0 ? "stat--bad" : "stat--good"}"><p class="stat__label">Remaining budget</p><p class="stat__value">${formatPkr(f.remaining_budget)}</p></div>
      <div class="stat"><p class="stat__label">Per person</p><p class="stat__value">${formatPkr(f.cost_per_person)}</p></div>
    </div>
    ${moneyTable([
      ["Transportation", c.transportation], [`Accommodation (${c.required_rooms} room(s))`, c.accommodation],
      ["Food", c.food], ["Activities", c.activities], ["Miscellaneous", c.miscellaneous],
      ["Emergency allowance", c.emergency_allowance], ["Total estimated cost", c.total],
      ["Shortage", f.shortage],
    ])}`;
}

function itineraryText(item) {
  if (item && typeof item === "object") {
    const time = item.time ? `${item.time} ` : "";
    return `${time}${item.text || item.activity || item.label || ""}`.trim();
  }
  return String(item ?? "");
}

function renderItinerary(items) {
  $("tripItinerary").classList.remove("placeholder");
  $("tripItinerary").innerHTML = `
    <ol class="timeline">
      ${items.map((day, index) => `
        <li class="day">
          <span class="day__num" aria-hidden="true">${String(index + 1).padStart(2, "0")}</span>
          <div class="day__body">
            <h4>${escapeHtml(day.title)}</h4>
            <ul>${day.items.map((item) => `<li>${escapeHtml(itineraryText(item))}</li>`).join("")}</ul>
          </div>
        </li>`).join("")}
    </ol>`;
}

function renderAlternatives(result) {
  if (!result.alternatives.length) {
    $("tripAlternatives").classList.remove("placeholder");
    $("tripAlternatives").innerHTML = `<p>${escapeHtml(result.messages.join(" "))}</p>`;
    return;
  }
  const increase = result.budget_increase || {};
  $("tripAlternatives").classList.remove("placeholder");
  $("tripAlternatives").innerHTML = `
    <p>${escapeHtml(result.messages.join(" "))}</p>
    ${increase.minimum_budget_required ? `<p>Minimum budget for current plan: ${formatPkr(increase.minimum_budget_required)}. Additional needed: ${formatPkr(increase.additional_budget_needed)}.</p>` : ""}
    <div class="table-wrap">
      <table><thead><tr><th>Destination</th><th>Changes</th><th class="num">Total</th><th class="num">Remaining</th></tr></thead>
        <tbody>${result.alternatives.map((alt) => {
          const changes = Object.entries(alt.changes).map(([key, value]) => `${key}: ${value.from} → ${value.to}`).join("; ") || "none";
          return `<tr><td><strong>${escapeHtml(alt.destination.name)}</strong></td><td>${escapeHtml(changes)}</td><td class="num">${formatPkr(alt.costs.total)}</td><td class="num">${formatPkr(alt.feasibility.remaining_budget)}</td></tr>`;
        }).join("")}</tbody></table>
    </div>`;
}

function renderComparison(preview) {
  const changes = Object.entries(preview.changes).map(([key, value]) => `<li><strong>${escapeHtml(key)}:</strong> ${escapeHtml(value.from)} → ${escapeHtml(value.to)}</li>`).join("");
  $("tripComparison").innerHTML = `
    <h4>Proposed changes</h4><ul>${changes || "<li>No field changes</li>"}</ul>
    ${moneyTable([
      ["Total before", preview.before.costs.total], ["Total after", preview.after.costs.total],
      ["Remaining before", preview.before.feasibility.remaining_budget], ["Remaining after", preview.after.feasibility.remaining_budget],
    ])}
    <p>Status before: ${escapeHtml(preview.before.feasibility.status)} → after: ${escapeHtml(preview.after.feasibility.status)}</p>`;
  $("tripComparison").classList.remove("hidden");
}

async function loadTrips() {
  const data = await api("/api/trips");
  $("savedTrips").classList.remove("placeholder");
  if (!data.trips.length) {
    $("savedTrips").innerHTML = `
      <div class="empty-state">
        <p class="empty-state__title">No saved trips yet</p>
        <p class="empty-state__text">Estimate a route above, then confirm it to keep the plan with its cost breakdown and itinerary.</p>
      </div>`;
    return;
  }
  $("savedTrips").innerHTML = `
    <div class="table-wrap">
      <table><thead><tr><th>Destination</th><th>Duration</th><th class="num">Total</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>${data.trips.map((trip) => `<tr>
        <td><strong>${escapeHtml(trip.inputs.destination_id)}</strong></td>
        <td>${escapeHtml(trip.inputs.days)}d / ${escapeHtml(trip.inputs.nights)}n</td>
        <td class="num">${formatPkr(trip.costs.total)}</td>
        <td><span class="badge ${trip.feasibility.status === "Over Budget" ? "over" : "good"}">${escapeHtml(trip.feasibility.status)}</span></td>
        <td class="row-actions">
          <button type="button" class="small" data-action="edit" data-id="${escapeHtml(trip.id)}">Edit</button>
          <button type="button" class="small" data-action="report" data-id="${escapeHtml(trip.id)}">PDF</button>
          <button type="button" class="small danger" data-action="delete" data-id="${escapeHtml(trip.id)}">Delete</button>
        </td></tr>`).join("")}</tbody></table>
    </div>`;
}

async function handleSavedTripAction(event) {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const { action, id } = button.dataset;
  try {
    if (action === "edit") {
      const trip = await api(`/api/trips/${encodeURIComponent(id)}`);
      fillFormFromTrip(trip);
      renderEstimate(trip);
      renderItinerary(trip.itinerary);
      setStatus($("tripStatus"), "Editing draft loaded. Changes are not saved until confirmed.");
    } else if (action === "report") {
      const report = await api(`/api/reports/trip/${encodeURIComponent(id)}`, { method: "POST" });
      setStatus($("tripStatus"), `Report generated: ${report.filename}`);
      await loadReports();
    } else if (action === "delete") {
      if (!window.confirm("Delete this trip permanently?")) return;
      await api(`/api/trips/${encodeURIComponent(id)}`, { method: "DELETE" });
      setStatus($("tripStatus"), "Trip deleted.");
      await loadTrips();
    }
  } catch (error) {
    setStatus($("tripStatus"), error.message, "error");
  }
}

function fillFormFromTrip(trip) {
  const inputs = trip.inputs;
  editingTripId = trip.id;
  $("tripBudget").value = inputs.budget;
  $("tripTravellers").value = inputs.travellers;
  $("tripDestinationType").value = inputs.destination_type;
  updatePreferenceOptions();
  $("tripDestination").value = inputs.destination_id;
  $("tripDeparture").value = inputs.departure_city;
  $("tripDays").value = inputs.days;
  $("tripNights").value = inputs.nights;
  updatePreferenceOptions();
  $("tripCategory").value = inputs.travel_category;
  updatePreferenceOptions();
  $("tripTransport").value = inputs.transportation_preference;
  $("tripAccommodation").value = inputs.accommodation_preference;
  $("saveTripBtn").textContent = "Preview changes";
  $("cancelTripEditBtn").classList.remove("hidden");
  $("confirmTripEditBtn").classList.add("hidden");
}
