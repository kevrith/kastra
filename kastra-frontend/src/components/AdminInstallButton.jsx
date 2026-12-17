import { Download } from "lucide-react";
import { isIos, isStandalone } from "../utils/pwaPlatform";

/** Sidebar entry for installing the super admin dashboard as its own app. */
export default function AdminInstallButton({ canInstall, onInstall }) {
  if (isStandalone()) return null;

  if (canInstall) {
    return (
      <button
        onClick={onInstall}
        className="w-full flex items-center gap-2 px-3 py-2 text-green-400 hover:text-green-300 text-sm font-medium rounded-lg hover:bg-gray-800"
      >
        <Download size={14} /> Install Kastra Admin
      </button>
    );
  }

  if (isIos()) {
    return (
      <p className="px-3 py-2 text-xs text-gray-500">
        To install Kastra Admin, tap Share, then Add to Home Screen.
      </p>
    );
  }

  return null;
}
