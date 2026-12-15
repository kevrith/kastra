/** Mirrors the backend rule for POST /api/quotations/{id}/reopen. */
export function canReopenQuotation(q) {
  return q.status === "expired" || q.status === "declined" || (q.status === "pending" && q.is_expired === true);
}

/** Default new expiry (YYYY-MM-DD): today plus the organisation's validity days, 30 if unset. */
export function defaultReopenDate(validityDays, now = new Date()) {
  const days = Number(validityDays) > 0 ? Number(validityDays) : 30;
  return new Date(now.getTime() + days * 86400000).toISOString().slice(0, 10);
}
