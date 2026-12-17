// The single list of document designs. InvoiceDocument, QuotationDocument and the Settings picker all read it.
// To add a design: a template component here, a theme in ../themes.js, document_<id>.html in the backend
// (app/templates), the id in pdf_service.DOCUMENT_TEMPLATES and in the plans' `templates` lists.
import ClassicTemplate from "./ClassicTemplate";
import ExecutiveTemplate from "./ExecutiveTemplate";
import VividTemplate from "./VividTemplate";

export const TEMPLATE_META = [
  { id: "classic", name: "Classic", description: "Clean green accent, timeless layout", minPlan: "free", Component: ClassicTemplate },
  { id: "executive", name: "Executive", description: "Slate header band with an amber strip", minPlan: "starter", Component: ExecutiveTemplate },
  { id: "vivid", name: "Vivid", description: "Bold green header with a soft wave", minPlan: "business", Component: VividTemplate },
];

export const TEMPLATES = Object.fromEntries(TEMPLATE_META.map((t) => [t.id, t.Component]));
export const DEFAULT_TEMPLATE = "classic";
