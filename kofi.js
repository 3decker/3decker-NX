// The project's Ko-fi: what follows ko-fi.com/ in its link. The only place of this site that names it.
// KOFI_USER means "not opened yet": then no page shows a button.
var KOFI_USER = "KOFI_USER";
var KOFI = KOFI_USER !== "KOFI_USER" && /^[A-Za-z0-9_]{1,50}$/.test(KOFI_USER) ? "https://ko-fi.com/" + KOFI_USER : "";
