export const CATEGORY_LABELS = {
  safety: "Electrical safety",
  outage: "Power outage",
  power_quality: "Voltage / power quality",
  billing: "Billing",
  meter: "Meter",
  connection: "Connection",
  other: "Other",
};

export const INTENT_LABELS = {
  supply_outage: "Supply outage",
  equipment_failure: "Equipment failure",
  power_quality: "Power quality",
  metering_issue: "Metering issue",
  billing_dispute: "Billing dispute",
  new_connection: "New connection",
  theft_assessment: "Theft assessment",
  safety_hazard: "Safety hazard",
};

export const STATUS_LABELS = {
  received: "Received",
  under_review: "Under review",
  assigned: "Assigned",
  in_progress: "In progress",
  resolved: "Resolved",
  closed: "Closed",
  reopened: "Reopened",
};

export function formatDate(value, options = {}) {
  if (!value) return "Not available";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    ...options,
  }).format(new Date(value));
}

export function formatHours(value) {
  if (value == null) return "Awaiting data";
  if (value < 24) return `${Math.round(value)} hrs`;
  const days = value / 24;
  return `${days < 10 ? days.toFixed(1) : Math.round(days)} days`;
}
