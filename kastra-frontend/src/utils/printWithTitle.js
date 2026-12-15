/**
 * Print the page with `title` as the document title. Browsers name "Save as PDF"
 * after the title, so this is how a printed invoice gets saved as INV-001.pdf.
 * Returns a function that puts the original title back (safe to call twice);
 * it also runs by itself when printing finishes.
 */
export function printWithTitle(title) {
  const original = document.title;
  let restored = false;
  const restore = () => {
    if (restored) return;
    restored = true;
    document.title = original;
    window.removeEventListener("afterprint", restore);
  };
  document.title = title;
  window.addEventListener("afterprint", restore);
  window.print();
  return restore;
}
