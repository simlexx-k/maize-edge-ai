import Fuse from 'fuse.js';
import { animate, inView, stagger } from 'motion';
import tippy, { type Placement } from 'tippy.js';
import 'tippy.js/dist/tippy.css';
import 'tippy.js/animations/shift-away-subtle.css';
import './components';

type ReviewerPage = HTMLElement & {
  navOpen: boolean;
  view: 'mobile' | 'desktop';
  hideNavigation: () => void;
};

const reviewerShell = document.querySelector<ReviewerPage>('#reviewer-shell');
const menuToggle = document.querySelector<HTMLButtonElement>('.shell-menu-toggle');

function syncNavigationState(): void {
  const open = reviewerShell?.navOpen ?? false;
  menuToggle?.setAttribute('aria-expanded', String(open));
  menuToggle?.setAttribute('aria-label', open ? 'Close primary navigation' : 'Open primary navigation');
}

if (reviewerShell) {
  new MutationObserver(syncNavigationState).observe(reviewerShell, {
    attributes: true,
    attributeFilter: ['nav-open', 'view'],
  });
  reviewerShell.querySelectorAll<HTMLAnchorElement>('.shell-nav-link').forEach((link) => {
    link.addEventListener('click', () => reviewerShell.hideNavigation());
  });
  syncNavigationState();
}

document.querySelectorAll<HTMLElement>('[data-tooltip]').forEach((reference) => {
  tippy(reference, {
    content: reference.dataset.tooltip ?? '',
    placement: (reference.dataset.tooltipPlacement ?? 'top') as Placement,
    animation: 'shift-away-subtle',
    delay: [280, 0],
    theme: 'maize',
    touch: ['hold', 450],
  });
});

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
if (!reduceMotion) {
  const heading = document.querySelector('.page-heading');
  if (heading) animate(heading, { opacity: [0, 1], y: [12, 0] }, { duration: 0.42, ease: [0.22, 1, 0.36, 1] });

  const immediate = document.querySelectorAll('.page-shell > [data-reveal], .page-shell > section:not(.review-workspace):not(.compare-card)');
  if (immediate.length) {
    animate(immediate, { opacity: [0, 1], y: [10, 0] }, { delay: stagger(0.045), duration: 0.36, ease: 'easeOut' });
  }

  document.querySelectorAll<HTMLElement>('[data-reveal-on-scroll]').forEach((element) => {
    inView(element, () => {
      animate(element, { opacity: [0, 1], y: [14, 0] }, { duration: 0.4, ease: 'easeOut' });
    }, { margin: '-8% 0px' });
  });
}

type CommandItem = {
  title: string;
  description: string;
  href: string;
  group: string;
  keywords: string[];
  badge?: string;
};

const commands: CommandItem[] = [
  { title: 'Review command centre', description: 'Audit pulse, blockers, and session progress', href: '/', group: 'Navigate', keywords: ['overview', 'dashboard', 'status'] },
  { title: 'Continue PlantDoc review', description: 'Adjudicate image quality and disease evidence', href: '/review', group: 'Review', keywords: ['agronomist', 'label', 'quality'], badge: '376' },
  { title: 'Show pending field images', description: 'Open the review queue with pending decisions', href: '/review', group: 'Review', keywords: ['unreviewed', 'pending'] },
  { title: 'Resolve duplicate conflicts', description: 'Compare exact and perceptual candidate pairs', href: '/duplicates', group: 'Evidence integrity', keywords: ['hash', 'duplicate', 'conflict'], badge: '18' },
  { title: 'Inspect cross-label pairs', description: 'Prioritise four contradictory duplicate labels', href: '/duplicates', group: 'Evidence integrity', keywords: ['cross label', 'pathology'], badge: '4' },
  { title: 'Browse audited inventory', description: 'Search all 4,228 manifest records', href: '/data', group: 'Explore', keywords: ['data', 'images', 'manifest'], badge: '4,228' },
  { title: 'Read reviewer protocol', description: 'Scientific scope, morphology, and freeze rules', href: '/protocol', group: 'Reference', keywords: ['rules', 'guardrails', 'methods'] },
  { title: 'Open full protocol PDF', description: 'Primary study specification', href: '/api/document/protocol', group: 'Reference', keywords: ['pdf', 'research design'] },
];

const fuse = new Fuse(commands, {
  keys: [{ name: 'title', weight: 0.55 }, { name: 'description', weight: 0.25 }, { name: 'keywords', weight: 0.2 }],
  threshold: 0.34,
  ignoreLocation: true,
  includeScore: true,
});
const palette = document.querySelector<HTMLDialogElement>('#command-palette');
const commandInput = document.querySelector<HTMLInputElement>('#command-input');
const commandResults = document.querySelector<HTMLElement>('#command-results');
let selectedCommand = 0;
let visibleCommands = commands;

function renderCommands(): void {
  if (!commandResults) return;
  if (!visibleCommands.length) {
    commandResults.innerHTML = '<div class="command-empty"><strong>No evidence tool found</strong><span>Try “review”, “duplicate”, or “protocol”.</span></div>';
    return;
  }
  commandResults.innerHTML = visibleCommands.map((command, index) => `
    <a href="${command.href}" class="command-result ${index === selectedCommand ? 'selected' : ''}" data-command-index="${index}">
      <span class="command-result-mark">${String(index + 1).padStart(2, '0')}</span>
      <span><small>${command.group}</small><strong>${command.title}</strong><em>${command.description}</em></span>
      ${command.badge ? `<b>${command.badge}</b>` : '<i>↗</i>'}
    </a>`).join('');
  commandResults.querySelector('.selected')?.scrollIntoView({ block: 'nearest' });
}

function openPalette(): void {
  if (!palette) return;
  selectedCommand = 0;
  visibleCommands = commands;
  renderCommands();
  palette.showModal();
  window.setTimeout(() => commandInput?.focus(), 0);
  if (!reduceMotion) animate(palette, { opacity: [0, 1], scale: [0.985, 1], y: [-7, 0] }, { duration: 0.2, ease: 'easeOut' });
}

document.querySelectorAll('[data-command-trigger]').forEach((trigger) => trigger.addEventListener('click', openPalette));
commandInput?.addEventListener('input', () => {
  const query = commandInput.value.trim();
  visibleCommands = query ? fuse.search(query).map((result) => result.item) : commands;
  selectedCommand = 0;
  renderCommands();
});
palette?.addEventListener('click', (event) => {
  if (event.target === palette) palette.close();
});
document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    palette?.open ? palette.close() : openPalette();
    return;
  }
  if (!palette?.open) return;
  if (event.key === 'ArrowDown') {
    event.preventDefault(); selectedCommand = Math.min(visibleCommands.length - 1, selectedCommand + 1); renderCommands();
  } else if (event.key === 'ArrowUp') {
    event.preventDefault(); selectedCommand = Math.max(0, selectedCommand - 1); renderCommands();
  } else if (event.key === 'Enter' && document.activeElement === commandInput) {
    event.preventDefault(); const command = visibleCommands[selectedCommand]; if (command) window.location.href = command.href;
  }
});

renderCommands();
