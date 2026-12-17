// One theme per document design. DocumentBody reads everything below the header from here, so a design is
// a set of values, not a copy of the layout. Every colour a design uses lives in its theme (and in the
// matching Jinja block in the backend's document_<id>.html). `pairs` lists the text/background combinations
// the design relies on; themes.test.js checks each one is readable.

const SEGOE = "'Segoe UI', system-ui, sans-serif";
const WHITE = "#ffffff";

const STATUS_ON_LIGHT = {
  paid:     { bg: "#dcfce7", text: "#15803d" },
  partial:  { bg: "#ffedd5", text: "#c2410c" },
  unpaid:   { bg: "#fee2e2", text: "#b91c1c" },
  accepted: { bg: "#dcfce7", text: "#15803d" },
  pending:  { bg: "#ffedd5", text: "#c2410c" },
  declined: { bg: "#fee2e2", text: "#b91c1c" },
  expired:  { bg: "#fee2e2", text: "#b91c1c" },
  draft:    { bg: "#f3f4f6", text: "#374151" },
};

const statusPairs = (badge) => Object.entries(badge).map(([k, v]) => [v.text, v.bg, 4.5, `status ${k}`]);

const classic = {
  id: "classic",
  font: SEGOE,
  bodyPad: "44px 52px",
  ink: "#1f2937", strong: "#111827", muted: "#6b7280", label: "#6b7280",
  line: "#e5e7eb", softLine: "#f3f4f6",
  accent: "#16a34a", accentText: "#15803d", discount: "#dc2626", warn: "#92400e",
  logo: { bg: "#f0fdf4", border: "2px solid #16a34a", text: "#15803d", radius: 8 },
  billTo: "plain",
  table: { headBg: "#f9fafb", headText: "#374151", headRule: "2px solid #16a34a", upper: false, pad: "10px 12px", zebra: "#f9fafb", rowLine: "#f3f4f6" },
  totals: { variant: "plain", width: 260 },
  notes: { variant: "card", bg: "#f9fafb", border: "#e5e7eb", label: "#6b7280", text: "#4b5563" },
  instr: { bg: "#f9fafb", border: "#e5e7eb", label: "#6b7280", text: "#4b5563" },
  received: { bg: "#f0fdf4", border: "#bbf7d0", label: "#15803d", text: "#166534" },
  etims: { bg: "#f0fdf4", border: "#bbf7d0", label: "#15803d", text: "#166534", hint: "#15803d", qr: "#15803d" },
  footer: { variant: "center", text: "#6b7280", strong: "#6b7280", line: "#e5e7eb" },
  sig: { rule: "#374151", name: "#111827", role: "#6b7280" },
  badge: STATUS_ON_LIGHT, badgeRadius: 20,
};
classic.pairs = [
  [classic.ink, WHITE, 7, "body text on white"],
  [classic.muted, WHITE, 4.5, "muted text on white"],
  [classic.label, WHITE, 4.5, "labels on white"],
  [classic.accentText, WHITE, 4.5, "accent text on white"],
  [classic.table.headText, classic.table.headBg, 7, "table head"],
  [classic.notes.text, classic.notes.bg, 4.5, "notes"],
  [classic.received.text, classic.received.bg, 4.5, "payment received"],
  ...statusPairs(classic.badge),
];

const executive = {
  id: "executive",
  font: SEGOE,
  bodyPad: "32px 44px",
  ink: "#334155", strong: "#0f172a", muted: "#475569", label: "#64748b",
  line: "#e2e8f0", softLine: "#f1f5f9",
  accent: "#f59e0b", accentText: "#92400e", discount: "#dc2626", warn: "#92400e",
  head: { bg: "#1e293b", text: "#f8fafc", muted: "#94a3b8", faint: "#94a3b8", accent: "#f59e0b" },
  logo: { bg: "rgba(255,255,255,0.15)", border: "1.5px solid rgba(255,255,255,0.35)", text: "#ffffff", radius: 6 },
  billTo: "status",
  table: { headBg: "transparent", headText: "#0f172a", headRule: "2px solid #1e293b", upper: true, pad: "11px 8px", zebra: null, rowLine: "#f1f5f9" },
  totals: { variant: "box", width: 270, border: "#e2e8f0", radius: 8, subBg: "#f8fafc", grandBg: "#1e293b", grandText: "#ffffff", grandAccent: "#f59e0b", payBg: "#1e293b", payText: "#ffffff", payAccent: "#f59e0b" },
  notes: { variant: "bar", bg: "#f8fafc", bar: "#1e293b", label: "#64748b", text: "#475569" },
  instr: { bg: "#fffbeb", border: "#fde68a", label: "#92400e", text: "#78350f" },
  received: { bg: "#f0fdf4", border: "#bbf7d0", label: "#15803d", text: "#166534" },
  etims: { bg: "#fffbeb", border: "#fde68a", label: "#92400e", text: "#78350f", hint: "#92400e", qr: "#1e293b" },
  footer: { variant: "split", text: "#64748b", strong: "#475569", line: "#e2e8f0" },
  sig: { rule: "#0f172a", name: "#0f172a", role: "#475569" },
  badge: { ...STATUS_ON_LIGHT, unpaid: { bg: "#fef3c7", text: "#92400e" }, pending: { bg: "#fef3c7", text: "#92400e" }, partial: { bg: "#ffedd5", text: "#c2410c" } },
  badgeRadius: 4,
};
executive.pairs = [
  [executive.ink, WHITE, 7, "body text on white"],
  [executive.muted, WHITE, 4.5, "muted text on white"],
  [executive.label, WHITE, 4.5, "labels on white"],
  [executive.accentText, WHITE, 4.5, "accent text on white"],
  [executive.head.text, executive.head.bg, 7, "header text"],
  [executive.head.muted, executive.head.bg, 4.5, "header detail"],
  [executive.head.accent, executive.head.bg, 4.5, "header accent"],
  [executive.totals.grandText, executive.totals.grandBg, 7, "grand total"],
  [executive.totals.grandAccent, executive.totals.grandBg, 4.5, "grand total amount"],
  [executive.instr.text, executive.instr.bg, 7, "instructions"],
  ...statusPairs(executive.badge),
];

const vivid = {
  id: "vivid",
  font: SEGOE,
  bodyPad: "4px 48px 40px",
  ink: "#1f2937", strong: "#111827", muted: "#6b7280", label: "#15803d",
  line: "#dcfce7", softLine: "#dcfce7",
  accent: "#15803d", accentText: "#15803d", discount: "#dc2626", warn: "#92400e",
  head: { bg: "#15803d", bg2: "#166534", text: "#ffffff", muted: "#ffffff", faint: "#ffffff", accent: "#fde68a" },
  logo: { bg: "#ffffff", border: "none", text: "#15803d", radius: 10 },
  billTo: "card", billToCard: { bg: "#f0fdf4", label: "#15803d" },
  table: { headBg: "#15803d", headText: "#ffffff", headRule: "none", upper: true, pad: "11px 14px", zebra: "#f0fdf4", rowLine: "#dcfce7" },
  totals: { variant: "box", width: 270, border: "#dcfce7", radius: 10, subBg: "#f9fafb", grandBg: "#15803d", grandText: "#ffffff", grandAccent: "#ffffff", payBg: "#166534", payText: "#ffffff", payAccent: "#ffffff" },
  notes: { variant: "card", bg: "#f0fdf4", border: "#dcfce7", label: "#15803d", text: "#374151" },
  instr: { bg: "#f0fdf4", border: "#dcfce7", label: "#15803d", text: "#374151" },
  received: { bg: "#f0fdf4", border: "#dcfce7", label: "#166534", text: "#166534" },
  etims: { bg: "#f0fdf4", border: "#86efac", label: "#15803d", text: "#166534", hint: "#15803d", qr: "#15803d" },
  footer: { variant: "band", bg: "#f0fdf4", text: "#4b5563", strong: "#15803d" },
  sig: { rule: "#166534", name: "#111827", role: "#4b5563" },
  badge: { ...STATUS_ON_LIGHT, pending: { bg: "#fef3c7", text: "#92400e" }, draft: { bg: "#f3f4f6", text: "#374151" } },
  badgeRadius: 20,
};
vivid.pairs = [
  [vivid.ink, WHITE, 7, "body text on white"],
  [vivid.muted, WHITE, 4.5, "muted text on white"],
  [vivid.label, WHITE, 4.5, "labels on white"],
  [vivid.label, vivid.billToCard.bg, 4.5, "bill-to label"],
  [vivid.head.text, vivid.head.bg, 4.5, "header text"],
  [vivid.table.headText, vivid.table.headBg, 4.5, "table head"],
  [vivid.totals.grandText, vivid.totals.grandBg, 4.5, "grand total"],
  [vivid.footer.text, vivid.footer.bg, 4.5, "footer"],
  ...statusPairs(vivid.badge),
];

export const THEMES = { classic, executive, vivid };
