// Lint for the extension files (CI): catches undefined names and similar slips. No packages needed besides eslint itself.
const g = (names) => Object.fromEntries(names.split(" ").map((n) => [n, "readonly"]));
export default [{
  files: ["extension/*.js"],
  languageOptions: {
    ecmaVersion: 2022, sourceType: "script",
    globals: g("chrome window document location sessionStorage localStorage setTimeout clearTimeout setInterval clearInterval fetch URL console innerWidth innerHeight getComputedStyle MouseEvent PointerEvent KeyboardEvent Event MutationObserver NodeFilter HTMLElement Node Element requestAnimationFrame performance navigator history"),
  },
  rules: { "no-undef": "error", "no-unreachable": "error", "no-dupe-keys": "error", "no-redeclare": "error", "no-const-assign": "error", "no-dupe-else-if": "error", "no-func-assign": "error" },
}];
