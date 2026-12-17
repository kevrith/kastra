import { money } from "./formatters";

// Fill {reference} and {balance}. Function replacers, so "$" in a value is never read as a pattern.
export const fillPaymentInstructions = (text, reference, balance) =>
  text.replace(/\{reference\}/g, () => reference).replace(/\{balance\}/g, () => balance);

// The text an invoice carries for its Payment Instructions block, with the reference and the
// current balance filled in. null means the invoice has no text of its own, so the template
// keeps its built-in wording.
export function resolvePaymentInstructions(doc) {
  const stored = typeof doc?.payment_instructions === "string" ? doc.payment_instructions.trim() : "";
  if (!stored) return null;
  return fillPaymentInstructions(stored, doc.id, money(doc.balance_due, doc.currency));
}
