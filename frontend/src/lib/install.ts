import { useSyncExternalStore } from "react";

/** Sent by Chrome and Edge when the site can become an application. Safari never sends it. */
interface InstallEvent extends Event {
  prompt: () => Promise<unknown>;
}

let offer: InstallEvent | null = null;
const listeners = new Set<() => void>();

function keep(event: InstallEvent | null) {
  offer = event;
  for (const notify of listeners) notify();
}

export function startInstall() {
  window.addEventListener("beforeinstallprompt", (event) => {
    // Our own button asks, at a moment the user chooses.
    event.preventDefault();
    keep(event as InstallEvent);
  });
  window.addEventListener("appinstalled", () => keep(null));
  // The development server changes its files too often to have one. The Android
  // application of the folder "mobile" has its own page for a lost connection.
  const isAndroidApp = navigator.userAgent.includes("TradingFloorApp");
  if (import.meta.env.PROD && !isAndroidApp && "serviceWorker" in navigator) {
    void navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }
}

/** Opens the installation window of the browser. Null when it has nothing to offer. */
export function useInstall(): (() => void) | null {
  const event = useSyncExternalStore((notify) => {
    listeners.add(notify);
    return () => listeners.delete(notify);
  }, () => offer);
  if (!event) return null;
  return () => {
    // The browser accepts each offer once.
    keep(null);
    void event.prompt();
  };
}
