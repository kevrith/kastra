import { useEffect, useRef, useState } from "react";
import { FileDown, Loader } from "lucide-react";

const PREPARING_MS = 4000;

/**
 * "Download PDF" for pages where the client is not signed in. It is a plain link so the
 * server names the file (INV-001.pdf), which a blob download loses in in-app browsers.
 * A link cannot report when the browser has finished, so after the tap it shows
 * "Preparing PDF…" with a spinner for a few seconds, then goes back to normal.
 */
export default function DownloadPdfLink({ href, filename, className = "", iconSize = 15, children = "Download PDF" }) {
  const [preparing, setPreparing] = useState(false);
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const handleClick = (e) => {
    if (preparing) {
      e.preventDefault(); // already on its way; a second tap must not start a second download
      return;
    }
    setPreparing(true);
    timer.current = setTimeout(() => setPreparing(false), PREPARING_MS);
  };

  return (
    <a
      href={href}
      download={filename}
      onClick={handleClick}
      aria-busy={preparing}
      className={`${className} transition-opacity ${preparing ? "opacity-70 cursor-wait" : ""}`}
    >
      {preparing ? <Loader size={iconSize} className="animate-spin" /> : <FileDown size={iconSize} />}
      {preparing ? "Preparing PDF…" : children}
    </a>
  );
}
