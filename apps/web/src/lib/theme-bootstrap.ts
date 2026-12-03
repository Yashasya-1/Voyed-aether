// Server-safe (no "use client"): imported by the root layout.
export const PREFERENCES_KEY = "va-preferences";
/** Inline, render-blocking script for <head>: applies the stored theme before first paint (no flash). */
export const THEME_BOOTSTRAP = `try{var p=JSON.parse(localStorage.getItem("${PREFERENCES_KEY}")||"{}");var t=p.theme||"dark";var d=t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.dataset.theme=d?"dark":"light";if(p.reduceMotion)document.documentElement.dataset.reduceMotion="true"}catch(e){document.documentElement.dataset.theme="dark"}`;
