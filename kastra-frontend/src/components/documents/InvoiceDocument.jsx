import { TEMPLATES, DEFAULT_TEMPLATE } from "./templates";

export default function InvoiceDocument({ invoice, org = {} }) {
  const Template = TEMPLATES[org.document_template] ?? TEMPLATES[DEFAULT_TEMPLATE];
  return <Template org={org} doc={invoice} type="invoice" />;
}
