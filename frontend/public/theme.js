// Before the first paint, so that the light theme never flashes dark.
// In its own file, because the pages refuse scripts written inside them.
try {
  if (localStorage.getItem("theme") === "light") document.documentElement.dataset.theme = "light";
} catch {}
