// On-screen keyboard for the kiosk station (issue #380, block 2): no system keyboard,
// one button per key. Calls onKey(<character>) or onKey("Backspace").
const ROWS = ["1234567890", "QWERTYUIOP", "ASDFGHJKL-", "ZXCVBNM"];

export function createKeyboard(container, { onKey, labels }) {
  const rows = ROWS.map((row) => [...row]);
  rows.push([" ", "Backspace"]);
  container.replaceChildren(...rows.map((row) => {
    const line = document.createElement("div");
    line.className = "key-row";
    for (const key of row) {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.key = key;
      button.textContent = key === " " ? labels.space : key === "Backspace" ? labels.backspace : key;
      button.addEventListener("click", () => onKey(key));
      line.append(button);
    }
    return line;
  }));
}
