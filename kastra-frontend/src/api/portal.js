import axios from "axios";
import { withCode } from "../utils/publicLinks";

const baseURL = import.meta.env.VITE_API_URL || "http://localhost:8080";
const portalApi = axios.create({ baseURL });

export const getClientPortal = (token, sessionToken) =>
  portalApi.get(`/api/portal/c/${token}`, sessionToken ? { headers: { Authorization: `Bearer ${sessionToken}` } } : undefined);

export const verifyPortalPin = (token, pin) =>
  portalApi.post(`/api/portal/c/${token}/verify`, { pin });

export const getPublicQuotation = (id) => portalApi.get(`/api/portal/q/${id}`);
// A plain URL, not a blob: the server names the file after the quotation (Content-Disposition), which
// survives in-app browsers (WhatsApp etc.) that ignore a blob's download name.
export const publicQuotationPdfUrl = (id, code) => withCode(`${baseURL}/api/portal/q/${id}/pdf`, code);
export const respondToQuotation = (id, action, decline_reason = "") =>
  portalApi.post(`/api/portal/q/${id}/respond`, { action, decline_reason: decline_reason || null });

export const initializePaystack = (invoice_id, email, amount = null) =>
  portalApi.post("/api/paystack/initialize", { invoice_id, email, ...(amount ? { amount } : {}) });

export const verifyPaystackPayment = (reference) =>
  portalApi.get(`/api/paystack/verify/${reference}`);
