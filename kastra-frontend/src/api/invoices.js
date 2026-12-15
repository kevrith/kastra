import api from "./axios";

export const getInvoices = (params) => api.get("/api/invoices", { params });
export const getInvoice = (id) => api.get(`/api/invoices/${id}`);
export const createInvoice = (data) => api.post("/api/invoices", data);
export const markPaid = (id, data) => api.patch(`/api/invoices/${id}/mark-paid`, data);
export const mpesaPay = (id, phone_number) =>
  api.post(`/api/invoices/${id}/mpesa-pay`, { phone_number });
export const sendReminder = (id) => api.post(`/api/invoices/${id}/remind`);
export const submitEtims = (id) => api.post(`/api/invoices/${id}/etims-submit`, {});
export const testEtimsConnection = () => api.post("/api/organization/etims-test");
export const downloadInvoicePdf = (id) =>
  api.get(`/api/invoices/${id}/pdf`, { responseType: "blob" });
export const sendInvoiceEmail = (id) => api.post(`/api/invoices/${id}/email`);
export const deleteInvoice = (id) => api.delete(`/api/invoices/${id}`);

// Releases an invoice held by the org's approval threshold. Admin-only, and the
// API refuses if the caller raised it.
export const approveInvoice = (id) => api.post(`/api/invoices/${id}/approve`);
