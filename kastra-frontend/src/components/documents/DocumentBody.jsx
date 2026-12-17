import QRCode from "react-qr-code";
import { money, date, phone } from "../../utils/formatters";
import { resolvePaymentInstructions } from "../../utils/paymentInstructions";

const KRA_VERIFY_URL = "https://etims.kra.go.ke/etims-portal/searchDetails/";

// One type scale for every design: 13 body, 12 detail, 11 small, 10 labels.
const LABEL = { fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: 1.2 };
const NUM = { fontVariantNumeric: "tabular-nums" };
const WRAP = { overflowWrap: "anywhere" };

export function Logo({ org, theme, size = 56 }) {
  const l = theme.logo;
  if (org.logo_url) {
    return (
      <img
        src={org.logo_url}
        alt="logo"
        style={{ width: size, height: size, objectFit: "contain", borderRadius: l.radius, background: "#fff", border: theme.head ? "none" : "1px solid #e5e7eb", padding: theme.head ? 3 : 0, boxSizing: "border-box" }}
      />
    );
  }
  const initials = (org.name || "B").split(" ").filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
  return (
    <div style={{
      width: size, height: size, borderRadius: l.radius, background: l.bg, border: l.border, boxSizing: "border-box",
      display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
      fontSize: size * 0.38, fontWeight: 700, color: l.text,
    }}>
      {initials}
    </div>
  );
}

export function StatusBadge({ doc, type, theme, style }) {
  const label = type === "invoice" ? doc.payment_status : doc.status;
  const c = theme.badge[label] ?? theme.badge.draft;
  return (
    <span style={{
      display: "inline-block", padding: "4px 14px", borderRadius: theme.badgeRadius, background: c.bg, color: c.text,
      fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: 0.8, ...style,
    }}>{label}</span>
  );
}

function EtimsQr({ cuInvoiceNo, theme }) {
  const e = theme.etims;
  const url = `${KRA_VERIFY_URL}${cuInvoiceNo}`;
  return (
    <div style={{ display: "flex", alignItems: "flex-start", gap: 16, background: e.bg, border: `1px solid ${e.border}`, borderRadius: 8, padding: "12px 16px", marginBottom: 20, breakInside: "avoid" }}>
      <QRCode value={url} size={72} style={{ flexShrink: 0 }} fgColor={e.qr} />
      <div>
        <div style={{ ...LABEL, color: e.label, marginBottom: 4 }}>KRA eTIMS Verified Receipt</div>
        <div style={{ fontSize: 11, color: e.text }}>CU Invoice No: <strong style={{ fontFamily: "monospace" }}>{cuInvoiceNo}</strong></div>
        <div style={{ fontSize: 10, color: e.hint, marginTop: 4 }}>Scan QR code to verify on KRA portal</div>
        <div style={{ fontSize: 10, color: "#6b7280", marginTop: 2, wordBreak: "break-all" }}>{url}</div>
      </div>
    </div>
  );
}

function ItemsTable({ items, theme, fmt }) {
  const t = theme.table;
  const th = { padding: t.pad, fontWeight: t.upper ? 700 : 600, color: t.headText, fontSize: t.upper ? 10 : 13, textTransform: t.upper ? "uppercase" : "none", letterSpacing: t.upper ? 1 : 0 };
  return (
    <table style={{ width: "100%", borderCollapse: "collapse", marginBottom: 24, fontSize: 13 }}>
      <thead style={{ display: "table-header-group" }}>
        <tr style={{ background: t.headBg, borderBottom: t.headRule }}>
          <th style={{ ...th, textAlign: "left" }}>Description</th>
          <th style={{ ...th, textAlign: "right", width: 50 }}>Qty</th>
          <th style={{ ...th, textAlign: "right", width: 110 }}>Unit Price</th>
          <th style={{ ...th, textAlign: "right", width: 110 }}>{t.upper ? "Amount" : "Total"}</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item, i) => (
          <tr key={item.id ?? i} style={{ background: t.zebra && i % 2 === 1 ? t.zebra : "#fff", borderBottom: `1px solid ${t.rowLine}`, breakInside: "avoid" }}>
            <td style={{ padding: t.pad, color: theme.ink, ...WRAP }}>{item.description}</td>
            <td style={{ padding: t.pad, textAlign: "right", color: theme.muted, ...NUM }}>{item.quantity}</td>
            <td style={{ padding: t.pad, textAlign: "right", color: theme.muted, ...NUM }}>{fmt(item.unit_price)}</td>
            <td style={{ padding: t.pad, textAlign: "right", fontWeight: 600, color: theme.strong, ...NUM }}>{fmt(item.line_total)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// The rows of the totals block, in order. `kind` decides how each design styles a row.
function totalRows(doc, isInvoice, isPartial, fmt) {
  const rows = [{ kind: "subtotal", label: "Items subtotal", value: fmt(doc.subtotal) }];
  if (Number(doc.total_discount) > 0) rows.push({ kind: "discount", label: "Total discount", value: `− ${fmt(doc.total_discount)}` });
  const labour = doc.charges?.find((c) => c.description === "Labour");
  const other = Number(doc.charges_total) - (labour ? Number(labour.amount) : 0);
  if (labour) {
    const pct = Number(doc.subtotal) > 0 ? Math.round((Number(labour.amount) / Number(doc.subtotal)) * 10000) / 100 : 0;
    rows.push({ kind: "charge", label: `Labour (${pct}%)`, value: fmt(labour.amount) });
  }
  if (other > 0) rows.push({ kind: "charge", label: "Other charges", value: fmt(other) });
  if (Number(doc.vat_amount) > 0) rows.push({ kind: "vat", label: "VAT (16%)", value: fmt(doc.vat_amount) });
  rows.push({ kind: "grand", label: "Grand Total", value: fmt(doc.grand_total) });
  const deposit = isInvoice ? Number(doc.deposit_amount) : 0;
  if (Number(doc.wht_amount) > 0) rows.push({ kind: "wht", label: `WHT (${doc.wht_pct}%) — deducted by client`, value: `− ${fmt(doc.wht_amount)}` });
  if (deposit > 0) rows.push({ kind: "deposit", label: "Deposit received", value: `− ${fmt(deposit)}` });
  if (Number(doc.wht_amount) > 0 || deposit > 0) {
    rows.push({ kind: "payable", label: "Amount Payable", value: fmt(Number(doc.grand_total) - Number(doc.wht_amount) - deposit) });
  }
  if (isInvoice && isPartial) {
    rows.push({ kind: "paid", label: "Amount Paid", value: fmt(doc.amount_paid) });
    rows.push({ kind: "balance", label: "Balance Due", value: fmt(doc.balance_due) });
  }
  return rows;
}

function plainRow(kind, t) {
  const base = { display: "flex", justifyContent: "space-between", gap: 12, padding: "4px 0", color: t.muted };
  switch (kind) {
    case "discount": return { ...base, color: t.discount };
    case "vat": return { ...base, borderBottom: `1px solid ${t.line}` };
    case "grand": return { ...base, padding: "10px 0 6px", marginTop: 4, fontWeight: 800, fontSize: 16, color: t.strong };
    case "wht": return { ...base, color: t.warn, fontSize: 11 };
    case "deposit": return { ...base, color: "#15803d", fontSize: 11 };
    case "payable": return { ...base, padding: "8px 0 4px", marginTop: 4, borderTop: `1px solid ${t.line}`, fontWeight: 800, fontSize: 15, color: t.strong };
    case "paid": return { ...base, color: "#15803d", borderTop: `1px dashed ${t.line}`, marginTop: 2 };
    case "balance": return { ...base, color: "#b91c1c", fontWeight: 700, fontSize: 14 };
    default: return base;
  }
}

function boxRow(kind, t, first) {
  const o = t.totals;
  const base = { display: "flex", justifyContent: "space-between", gap: 12, padding: "9px 16px", color: t.muted, borderTop: first ? "none" : `1px solid ${o.border}` };
  switch (kind) {
    case "subtotal": return { ...base, background: o.subBg };
    case "discount": return { ...base, color: t.discount };
    case "grand": return { ...base, background: o.grandBg, color: o.grandText, fontWeight: 800, fontSize: 16, padding: "12px 16px" };
    case "wht": return { ...base, background: "#fffbeb", color: "#92400e", fontSize: 11, borderTop: "1px solid #fde68a", padding: "8px 16px" };
    case "deposit": return { ...base, background: "#f0fdf4", color: "#15803d", fontSize: 11, borderTop: "1px solid #bbf7d0", padding: "8px 16px" };
    case "payable": return { ...base, background: o.payBg, color: o.payText, fontWeight: 800, fontSize: 14, padding: "12px 16px" };
    case "paid": return { ...base, background: "#f0fdf4", color: "#15803d", borderTop: "1px solid #bbf7d0" };
    case "balance": return { ...base, background: "#fff1f2", color: "#b91c1c", fontWeight: 700, fontSize: 14, borderTop: "1px solid #fecdd3", padding: "10px 16px" };
    default: return base;
  }
}

function Totals({ doc, isInvoice, isPartial, theme, fmt }) {
  const rows = totalRows(doc, isInvoice, isPartial, fmt);
  const o = theme.totals;
  const box = o.variant === "box";
  const valueColor = (kind) => {
    if (kind === "grand") return box ? o.grandAccent : theme.accentText;
    if (kind === "payable") return box ? o.payAccent : theme.accentText;
    return undefined;
  };
  return (
    <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 28, breakInside: "avoid" }}>
      <div style={{ width: o.width, ...(box ? { border: `1px solid ${o.border}`, borderRadius: o.radius, overflow: "hidden" } : {}) }}>
        {rows.map((r, i) => (
          <div key={r.kind + i} style={box ? boxRow(r.kind, theme, i === 0) : plainRow(r.kind, theme)}>
            <span>{r.label}</span>
            <span style={{ ...NUM, whiteSpace: "nowrap", color: valueColor(r.kind) }}>{r.value}</span>
          </div>
        ))}
        {doc.currency && doc.currency !== "KES" && (
          <div style={{ padding: box ? "8px 16px" : "4px 0", fontSize: 11, color: theme.muted, display: "flex", justifyContent: "space-between", gap: 12 }}>
            <span>≈ KES equivalent (rate {doc.exchange_rate})</span><span style={NUM}>{money(doc.kes_equivalent, "KES")}</span>
          </div>
        )}
      </div>
    </div>
  );
}

const card = (c) => ({ background: c.bg, border: `1px solid ${c.border}`, borderRadius: 8, padding: "14px 16px", marginBottom: 20, breakInside: "avoid" });

function Footer({ isInvoice, org, theme }) {
  const f = theme.footer;
  const days = org.quotation_validity_days ?? org.payment_terms_days ?? 30;
  const text = isInvoice ? "Computer-generated tax invoice. No signature required." : `Valid for ${days} days from issue date.`;
  const name = org.name || "Your Business";
  if (f.variant === "center") {
    return (
      <div style={{ borderTop: `1px solid ${f.line}`, marginTop: 32, paddingTop: 16, textAlign: "center", fontSize: 11, color: f.text }}>
        <div>{text}</div>
        <div style={{ marginTop: 4, fontWeight: 600, color: f.strong, ...WRAP }}>{name}</div>
      </div>
    );
  }
  const split = { display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, fontSize: 11, color: f.text };
  if (f.variant === "band") {
    return (
      <div style={{ ...split, background: f.bg, borderRadius: 8, padding: "14px 20px", marginTop: 28 }}>
        <div>{text}</div><div style={{ fontWeight: 700, color: f.strong, ...WRAP }}>{name}</div>
      </div>
    );
  }
  return (
    <div style={{ ...split, borderTop: `1px solid ${f.line}`, marginTop: 32, paddingTop: 14 }}>
      <div>{text}</div><div style={{ fontWeight: 600, color: f.strong, ...WRAP }}>{name}</div>
    </div>
  );
}

/**
 * A whole document: optional full-width `masthead` (the design's header band), the padded body with an
 * optional in-body `header`, then Bill To down to the footer, all styled from `theme`.
 */
export default function DocumentBody({ doc, org, type, theme, masthead = null, header = null }) {
  const isInvoice = type === "invoice";
  const isPaid = isInvoice && doc.payment_status === "paid";
  const isPartial = isInvoice && doc.payment_status === "partial";
  const customInstructions = isInvoice ? resolvePaymentInstructions(doc) : null;
  const fmt = (v) => money(v, doc.currency);
  const label = { ...LABEL, color: theme.label };
  const pct = Number(doc.grand_total) > 0 ? (Number(doc.amount_paid) / Number(doc.grand_total)) * 100 : 0;

  const clientBlock = (
    <div style={{ ...WRAP }}>
      <div style={{ ...label, marginBottom: 8 }}>Bill To</div>
      <div style={{ fontWeight: 700, fontSize: 15, color: theme.strong }}>{doc.client.name}</div>
      {doc.client.email && <div style={{ color: theme.muted, marginTop: 2 }}>{doc.client.email}</div>}
      {doc.client.phone && <div style={{ color: theme.muted }}>{phone(doc.client.phone)}</div>}
      {doc.client.address && <div style={{ color: theme.muted }}>{doc.client.address}</div>}
    </div>
  );

  return (
    <div id="kastra-document" style={{
      fontFamily: theme.font, fontSize: 13, color: theme.ink, background: "#fff",
      maxWidth: 700, margin: "0 auto", lineHeight: 1.55,
    }}>
      {masthead}
      <div style={{ padding: theme.bodyPad }}>
        {header}

        {theme.billTo === "plain" && <div style={{ marginBottom: 28 }}>{clientBlock}</div>}
        {theme.billTo === "status" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, marginBottom: 32 }}>
            {clientBlock}
            <div style={{ textAlign: "right" }}>
              <div style={{ ...label, marginBottom: 8 }}>Status</div>
              <StatusBadge doc={doc} type={type} theme={theme} style={{ padding: "5px 16px", fontSize: 12 }} />
            </div>
          </div>
        )}
        {theme.billTo === "card" && (
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 20, margin: "12px 0 28px" }}>
            <div style={{ background: theme.billToCard.bg, borderRadius: 10, padding: "14px 20px", flex: 1 }}>{clientBlock}</div>
            <div style={{ textAlign: "center", minWidth: 100 }}>
              <div style={{ ...LABEL, color: theme.muted, marginBottom: 8 }}>Status</div>
              <StatusBadge doc={doc} type={type} theme={theme} style={{ padding: "6px 18px" }} />
            </div>
          </div>
        )}

        <ItemsTable items={doc.items} theme={theme} fmt={fmt} />

        {doc.charges?.length > 0 && (
          <div style={{ marginBottom: 14 }}>
            <div style={{ ...label, marginBottom: 6 }}>Charges</div>
            {doc.charges.map((c, i) => (
              <div key={c.id ?? i} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "4px 0", fontSize: 12, color: theme.muted, borderBottom: `1px solid ${theme.softLine}` }}>
                <span style={WRAP}>{c.description}</span><span style={NUM}>{fmt(c.amount)}</span>
              </div>
            ))}
          </div>
        )}

        <Totals doc={doc} isInvoice={isInvoice} isPartial={isPartial} theme={theme} fmt={fmt} />

        {doc.notes && (
          <div style={theme.notes.variant === "bar"
            ? { background: theme.notes.bg, borderLeft: `4px solid ${theme.notes.bar}`, padding: "12px 16px", marginBottom: 20, borderRadius: "0 6px 6px 0", breakInside: "avoid" }
            : card(theme.notes)}>
            <div style={{ ...LABEL, color: theme.notes.label, marginBottom: 6 }}>Notes</div>
            <div style={{ color: theme.notes.text, whiteSpace: "pre-line", ...WRAP }}>{doc.notes}</div>
          </div>
        )}

        {isInvoice && isPartial && (
          <div style={card({ bg: "#fff7ed", border: "#fed7aa" })}>
            <div style={{ ...LABEL, color: "#c2410c", marginBottom: 8 }}>Partial Payment Received</div>
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8, fontSize: 12 }}>
              <div style={{ color: "#15803d" }}><strong>Paid:</strong> {fmt(doc.amount_paid)}</div>
              <div style={{ color: "#b91c1c" }}><strong>Balance:</strong> {fmt(doc.balance_due)}</div>
            </div>
            <div style={{ background: "#fee2e2", borderRadius: 4, height: 6, overflow: "hidden" }}>
              <div style={{ background: "#16a34a", height: "100%", borderRadius: 4, width: `${Math.min(100, pct)}%` }} />
            </div>
            <div style={{ fontSize: 10, color: "#9a3412", marginTop: 4 }}>
              {Math.round(pct)}% paid — balance of {fmt(doc.balance_due)} outstanding
            </div>
          </div>
        )}
        {isInvoice && doc.payment_detail && (
          <div style={card(theme.received)}>
            <div style={{ ...LABEL, color: theme.received.label, marginBottom: 6 }}>{isPartial ? "Last Payment Detail" : "Payment Received"}</div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "4px 24px", color: theme.received.text, fontSize: 12 }}>
              <div><strong>Method:</strong> {doc.payment_detail.payment_method}</div>
              <div><strong>Date:</strong> {date(doc.payment_detail.payment_date)}</div>
              {doc.payment_detail.mpesa_receipt_number && <div><strong>M-Pesa Ref:</strong> <span>{doc.payment_detail.mpesa_receipt_number}</span></div>}
              {doc.payment_detail.transaction_id && !doc.payment_detail.mpesa_receipt_number && <div><strong>Reference:</strong> {doc.payment_detail.transaction_id}</div>}
            </div>
          </div>
        )}
        {isInvoice && !isPaid && (
          <div style={card(theme.instr)}>
            <div style={{ ...LABEL, color: theme.instr.label, marginBottom: 6 }}>Payment Instructions</div>
            <div style={{ color: theme.instr.text, fontSize: 12, whiteSpace: "pre-line", ...WRAP }}>
              {customInstructions ?? (isPartial
                ? <>Balance of <strong style={{ color: "#b91c1c" }}>{fmt(doc.balance_due)}</strong> remaining. Pay via M-Pesa, Bank Transfer, or Cash. Reference: <strong style={{ fontFamily: "monospace" }}>{doc.id}</strong></>
                : <>Pay via M-Pesa, Bank Transfer, or Cash. Use reference: <strong style={{ fontFamily: "monospace" }}>{doc.id}</strong></>)}
            </div>
          </div>
        )}

        {isInvoice && doc.etims_cu_invoice_no && <EtimsQr cuInvoiceNo={doc.etims_cu_invoice_no} theme={theme} />}

        {!isInvoice && org.authorised_by && (
          <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 36, marginBottom: 8, breakInside: "avoid" }}>
            <div style={{ textAlign: "center", minWidth: 220 }}>
              <div style={{ height: 40 }} />
              <div style={{ borderTop: `1.5px solid ${theme.sig.rule}`, paddingTop: 8 }}>
                <div style={{ fontWeight: 700, fontSize: 13, color: theme.sig.name }}>{org.authorised_by}</div>
                <div style={{ fontSize: 11, color: theme.sig.role, marginTop: 2 }}>Authorised Signatory</div>
                <div style={{ fontSize: 11, color: theme.sig.role }}>{org.name}</div>
              </div>
            </div>
          </div>
        )}

        <Footer isInvoice={isInvoice} org={org} theme={theme} />
      </div>
    </div>
  );
}
