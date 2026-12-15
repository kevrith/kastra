import { useCallback, useState } from "react";
import { downloadBlob } from "../utils/downloadBlob";

export const PDF_ERROR_MESSAGE = "Could not download the PDF. Please try again.";

/** Wraps a "fetch the PDF as a blob" call with busy and error state and saves the result. */
export function usePdfDownload(fetcher, filename) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const download = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const { data } = await fetcher();
      downloadBlob(data, filename);
    } catch {
      setError(PDF_ERROR_MESSAGE);
    } finally {
      setBusy(false);
    }
  }, [fetcher, filename]);

  return { download, busy, error };
}
