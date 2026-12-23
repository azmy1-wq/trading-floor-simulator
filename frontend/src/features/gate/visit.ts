const RUNG = "bell-rung";

/** The bell opens a visit once: it does not come back on every page of the same visit. */
export const hasRung = () => sessionStorage.getItem(RUNG) === "yes";
export const markRung = () => sessionStorage.setItem(RUNG, "yes");
