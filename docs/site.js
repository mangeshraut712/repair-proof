const cases = [
  [
    "solve(4)  →  6   /   expected 10",
    "return sum(range(n))",
    "return sum(range(n + 1))",
    "The final number is missing",
    "Python stops before the upper bound. The original loop adds 0 through 3. Including 4 brings the sum to 10.",
  ],
  [
    "solve([7, 2, 7], 7)  →  2   /   expected 0",
    "for i in range(1, len(items)):",
    "for i in range(len(items)):",
    "The first match is skipped",
    "Starting at 1 leaves index 0 unchecked. The second 7 gets returned even though the first item already matches.",
  ],
];
const $ = (s) => document.querySelector(s);
function reveal(open) {
  $("#reveal").setAttribute("aria-expanded", String(open));
  $("#result").hidden = !open;
  $("#reveal").textContent = open
    ? "Hide recorded result ↑"
    : "Show recorded result ↓";
  if (open) {
    // Reveal the result without pushing the button or its focus ring offscreen.
    const overflow = $("#result").getBoundingClientRect().bottom - window.innerHeight;
    const room = $("#reveal").getBoundingClientRect().top - 6;
    if (overflow > 0) window.scrollBy(0, Math.min(Math.ceil(overflow), Math.floor(room)));
  }
}
function load(i) {
  const [input, before, after, heading, reason] = cases[i];
  $("#example").textContent = input;
  $("#before").textContent = "− " + before;
  $("#after").textContent = "+ " + after;
  $("h2").textContent = heading;
  $("#cause").textContent = reason;
  reveal(false);
  document
    .querySelectorAll("nav button")
    .forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
}
document
  .querySelectorAll("nav button")
  .forEach((b, i) => (b.onclick = () => load(i)));
$("#reveal").onclick = () => reveal($("#result").hidden);
load(0);
