import axios from "axios";
import { withCode } from "../utils/publicLinks";

const baseURL = import.meta.env.VITE_API_URL || "http://localhost:8080";
const payApi = axios.create({ baseURL });

export const getPublicInvoice = (id) => payApi.get(`/api/pay/${id}`);
// A plain URL, not a blob: the server names the file after the invoice number (Content-Disposition).
export const publicInvoicePdfUrl = (id, code) => withCode(`${baseURL}/api/pay/${id}/pdf`, code);
export const publicMpesaPay = (id, phone_number, amount = null) =>
  payApi.post(`/api/pay/${id}/mpesa`, { phone_number, ...(amount ? { amount } : {}) });
