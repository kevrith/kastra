import { TEMPLATES, DEFAULT_TEMPLATE } from "./templates";

export default function QuotationDocument({ quotation, org = {} }) {
  const Template = TEMPLATES[org.document_template] ?? TEMPLATES[DEFAULT_TEMPLATE];
  return <Template org={org} doc={quotation} type="quotation" />;
}
