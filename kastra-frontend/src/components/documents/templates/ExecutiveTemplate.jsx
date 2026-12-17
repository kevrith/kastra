import DocumentBody, { Logo } from "../DocumentBody";
import { THEMES } from "../themes";
import { date, phone } from "../../../utils/formatters";

const theme = THEMES.executive;
const H = theme.head;

export default function ExecutiveTemplate({ org, doc, type }) {
  const isInvoice = type === "invoice";
  const isPaid = isInvoice && doc.payment_status === "paid";

  const masthead = (
    <>
      <div style={{ background: H.bg, padding: "32px 44px 28px", display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16 }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: 16, minWidth: 0 }}>
          <Logo org={org} theme={theme} size={52} />
          <div style={{ minWidth: 0, overflowWrap: "anywhere" }}>
            <div style={{ fontSize: 20, fontWeight: 700, color: H.text, letterSpacing: -0.3 }}>{org.name || "Your Business"}</div>
            {org.address && <div style={{ fontSize: 11, color: H.muted, marginTop: 4 }}>{org.address}</div>}
            <div style={{ fontSize: 11, color: H.muted, marginTop: 2 }}>
              {[org.phone && phone(org.phone), org.email].filter(Boolean).join("  ·  ")}
            </div>
            {org.kra_pin && <div style={{ fontSize: 11, color: H.muted, marginTop: 2 }}>KRA PIN: {org.kra_pin}</div>}
          </div>
        </div>
        <div style={{ textAlign: "right", flexShrink: 0 }}>
          <div style={{ fontSize: 10, color: H.muted, textTransform: "uppercase", letterSpacing: 2, marginBottom: 6 }}>{isInvoice ? "Tax Invoice" : "Quotation"}</div>
          <div style={{ fontSize: 26, fontWeight: 800, color: H.text, fontFamily: "monospace", letterSpacing: -0.5 }}>{doc.id}</div>
          <div style={{ fontSize: 11, color: H.muted, marginTop: 6 }}>Issued: {date(doc.created_at)}</div>
          {isInvoice && doc.due_date && (
            <div style={{ fontSize: 11, color: isPaid ? H.muted : H.accent, marginTop: 2, fontWeight: 600 }}>Due: {date(doc.due_date)}</div>
          )}
          {isInvoice && doc.quotation_id && <div style={{ fontSize: 11, color: H.muted, marginTop: 2 }}>Ref: {doc.quotation_id}</div>}
          {isInvoice && doc.lpo_number && <div style={{ fontSize: 11, color: H.muted, marginTop: 2 }}>LPO: {doc.lpo_number}</div>}
        </div>
      </div>
      <div style={{ height: 4, background: theme.accent }} />
    </>
  );

  return <DocumentBody doc={doc} org={org} type={type} theme={theme} masthead={masthead} />;
}
