import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";

// Hata izleme (Sentry): yalnizca DSN tanimliyken ve yalnizca prod'da yuklenir.
const sentryDsn = import.meta.env.VITE_SENTRY_DSN as string | undefined;
if (sentryDsn) {
  import("@sentry/react")
    .then((Sentry) => {
      Sentry.init({
        dsn: sentryDsn,
        tracesSampleRate: 0.1,
      });
    })
    .catch(() => undefined);
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // PWA kaydı başarısız olursa uygulama normal çalışmaya devam eder.
    });
  });
}
