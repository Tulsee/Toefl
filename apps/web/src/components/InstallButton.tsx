import { Download } from "lucide-react";
import { useState, useSyncExternalStore } from "react";
import { Button, Modal } from "./ui";

interface InstallPrompt extends Event {
  prompt(): Promise<{ outcome: "accepted" | "dismissed" }>;
}

// Capture the browser event even while the dashboard is loading.
let installState = { prompt: null as InstallPrompt | null, installed: false };
const listeners = new Set<() => void>();

function updateInstallState(next: typeof installState) {
  installState = next;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  updateInstallState({ prompt: event as InstallPrompt, installed: false });
});
window.addEventListener("appinstalled", () => updateInstallState({ prompt: null, installed: true }));

export function InstallButton() {
  const { prompt, installed } = useSyncExternalStore(subscribe, () => installState);
  const [showGuide, setShowGuide] = useState(false);
  const browser = navigator as Navigator & { standalone?: boolean };
  const appleMobile = /iPhone|iPad|iPod/i.test(browser.userAgent)
    || (browser.userAgent.includes("Macintosh") && browser.maxTouchPoints > 1);
  const android = /Android/i.test(browser.userAgent);

  if (installed || browser.standalone || window.matchMedia("(display-mode: standalone)").matches) return null;
  if (!prompt && !appleMobile && !android && !showGuide) return null;

  async function install() {
    if (!prompt) {
      setShowGuide(true);
      return;
    }
    updateInstallState({ prompt: null, installed: false });
    try {
      if ((await prompt.prompt()).outcome === "accepted") {
        updateInstallState({ prompt: null, installed: true });
      }
    } catch {
      setShowGuide(true);
    }
  }

  return (
    <>
      <Button variant="secondary" onClick={() => void install()}>
        <Download className="size-4" aria-hidden /> Install Bandwise
      </Button>
      <Modal open={showGuide} title="Add Bandwise to your home screen" onClose={() => setShowGuide(false)}>
        {appleMobile ? (
          <ol className="list-decimal space-y-2 pl-5">
            <li>Open Bandwise in Safari and tap <strong>Share</strong>.</li>
            <li>Tap <strong>Add to Home Screen</strong>.</li>
            <li>Turn on <strong>Open as Web App</strong> if shown, then tap <strong>Add</strong>.</li>
          </ol>
        ) : android ? (
          <ol className="list-decimal space-y-2 pl-5">
            <li>In Chrome, tap the <strong>⋮</strong> menu beside the address bar.</li>
            <li>Tap <strong>Install and create shortcut</strong> or <strong>Add to Home screen</strong>.</li>
            <li>Choose <strong>Install</strong> if offered, or <strong>Create shortcut</strong>, and confirm.</li>
          </ol>
        ) : (
          <p>Open your browser’s menu and choose its install or create shortcut option.</p>
        )}
        <p className="mt-4 text-slate-500">The icon opens Bandwise over Wi-Fi while the app is running on your laptop.</p>
      </Modal>
    </>
  );
}
