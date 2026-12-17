import DocumentBody, { Logo, StatusBadge } from "../DocumentBody";
import { THEMES } from "../themes";
import { date, phone } from "../../../utils/formatters";

const theme = THEMES.classic;

export default function ClassicTemplate({ org, doc, type }) {
  const isInvoice = type === "invoice";
  const isPaid = isInvoice && doc.payment_status === "paid";

  const header = (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 32 }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: 16, minWidth: 0 }}>
          <Logo org={org} theme={theme} size={56} />
          <div style={{ minWidth: 0, overflowWrap: "anywhere" }}>
            <div style={{ fontSize: 20, fontWeight: 700, color: theme.accentText, letterSpacing: -0.5 }}>{org.name || "Your Business"}</div>
            {org.address && <div style={{ fontSize: 11, color: theme.muted, marginTop: 2 }}>{org.address}</div>}
            {org.phone && <div style={{ fontSize: 11, color: theme.muted }}>{phone(org.phone)}</div>}
            {org.email && <div style={{ fontSize: 11, color: theme.muted }}>{org.email}</div>}
            {org.kra_pin && <div style={{ fontSize: 11, color: theme.muted, marginTop: 2 }}>KRA PIN: {org.kra_pin}</div>}
          </div>
        </div>
        <div style={{ textAlign: "right", flexShrink: 0 }}>
          <div style={{ fontSize: 11, color: theme.label, textTransform: "uppercase", letterSpacing: 1.5, marginBottom: 4 }}>
            {isInvoice ? "Tax Invoice" : "Quotation"}
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: theme.strong, letterSpacing: -0.5, fontFamily: "monospace" }}>{doc.id}</div>
          <div style={{ fontSize: 11, color: theme.muted, marginTop: 6 }}>Date: {date(doc.created_at)}</div>
          {isInvoice && doc.due_date && (
            <div style={{ fontSize: 11, color: isPaid ? theme.muted : "#b91c1c", marginTop: 2, fontWeight: 600 }}>Due: {date(doc.due_date)}</div>
          )}
          {isInvoice && doc.quotation_id && <div style={{ fontSize: 11, color: theme.muted, marginTop: 2 }}>Ref: {doc.quotation_id}</div>}
          {isInvoice && doc.lpo_number && <div style={{ fontSize: 11, color: theme.muted, marginTop: 2 }}>LPO: {doc.lpo_number}</div>}
          <StatusBadge doc={doc} type={type} theme={theme} style={{ marginTop: 8 }} />
        </div>
      </div>
      <div style={{ borderTop: `3px solid ${theme.accent}`, marginBottom: 28 }} />
    </>
  );

  return <DocumentBody doc={doc} org={org} type={type} theme={theme} header={header} />;
}
