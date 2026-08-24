import './components';

type WaCheckbox = HTMLElement & { checked: boolean };
type WaButton = HTMLElement & { disabled: boolean };

const storageKey = 'maize-evidence-review:protocol:v1';
const checks = [...document.querySelectorAll<WaCheckbox>('[data-protocol-check]')];
const beginButton = document.querySelector<WaButton>('#begin-review');
const count = document.querySelector<HTMLElement>('#checklist-progress');
const state = document.querySelector<HTMLElement>('#checklist-state');

let saved: Record<string, boolean> = {};
try { saved = JSON.parse(localStorage.getItem(storageKey) ?? '{}') as Record<string, boolean>; } catch { saved = {}; }

function render(): void {
  const completed = checks.filter((check) => check.checked).length;
  const ready = completed === checks.length;
  if (count) count.textContent = `${completed} / ${checks.length}`;
  if (beginButton) beginButton.disabled = !ready;
  if (state) {
    state.textContent = ready ? 'Protocol acknowledged. The review queue is available.' : 'Complete all five acknowledgements to continue.';
    state.classList.toggle('complete', ready);
  }
}

checks.forEach((check) => {
  const key = check.dataset.protocolCheck ?? '';
  check.checked = saved[key] === true;
  check.addEventListener('change', () => {
    saved[key] = check.checked;
    localStorage.setItem(storageKey, JSON.stringify(saved));
    render();
  });
});

render();
