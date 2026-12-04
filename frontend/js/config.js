// Runtime API base configuration for local development and Vercel production.
// For Vercel production, set window.APP_CONFIG = { API_BASE: "https://your-render-backend.onrender.com" }
// or add <meta name="api-base" content="https://your-render-backend.onrender.com"> in HTML <head>.
(function () {
    const metaTag = document.querySelector('meta[name="api-base"]');
    const metaApiBase = metaTag ? metaTag.getAttribute("content")?.trim() : "";
    const globalApiBase = window.APP_CONFIG && window.APP_CONFIG.API_BASE ? window.APP_CONFIG.API_BASE.trim() : "";

    const isLocalHost =
        window.location.protocol === "file:" ||
        window.location.hostname === "localhost" ||
        window.location.hostname === "127.0.0.1";

    const resolvedBase = globalApiBase || metaApiBase || (isLocalHost ? "http://127.0.0.1:8000" : "");
    window.APP_API_BASE = resolvedBase.replace(/\/+$/, "");
})();
