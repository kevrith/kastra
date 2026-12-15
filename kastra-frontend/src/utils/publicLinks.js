/**
 * Append the secret code (`t`) to a client-facing link. The code lets the client
 * download the PDF; links without it still open and pay, they just offer no PDF.
 */
export function withCode(path, code) {
  if (!code) return path;
  return `${path}${path.includes("?") ? "&" : "?"}t=${encodeURIComponent(code)}`;
}
