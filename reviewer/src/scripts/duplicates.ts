import { animate } from 'motion';
import PhotoSwipe from 'photoswipe';
import 'photoswipe/style.css';
import './components';

import type { DuplicateRow } from '../lib/types';
import { downloadText, exportDuplicateCsv, loadSession, saveSession, showToast } from './storage';

const dataElement = document.querySelector<HTMLScriptElement>('#duplicate-data');
type DuplicateItem = DuplicateRow & {
  left_width: number;
  left_height: number;
  right_width: number;
  right_height: number;
};
const candidates = JSON.parse(dataElement?.textContent ?? '[]') as DuplicateItem[];
let session = loadSession();
let filtered = candidates;
let activeId = candidates[0]?.candidate_id ?? '';
const $ = <T extends Element>(selector: string) => document.querySelector<T>(selector);
type WaValueControl = HTMLElement & { value: string; disabled: boolean };
type WaProgress = HTMLElement & { value: number };
const form = $('#duplicate-form') as HTMLFormElement;
const notes = $('#duplicate-notes') as WaValueControl;
const filter = $('#duplicate-filter') as WaValueControl;
const statusGroup = $('#duplicate-status-group') as WaValueControl;

const labelNames: Record<string, string> = {
  gray_leaf_spot: 'Gray leaf spot', leaf_blight: 'Leaf blight', rust: 'Rust', healthy: 'Healthy',
};
const filename = (path: string) => path.split('/').at(-1) ?? path;
const resolved = (id: string) => Boolean(session.duplicateDecisions[id]?.review_status && session.duplicateDecisions[id].review_status !== 'pending');

function setText(selector: string, value: string): void {
  const element = $(selector); if (element) element.textContent = value;
}

function applyFilter(): void {
  filtered = candidates.filter((candidate) => {
    if (filter.value === 'cross-label') return candidate.cross_label === 'true';
    if (filter.value === 'exact') return candidate.hash_type === 'sha256';
    if (filter.value === 'near') return candidate.hash_type !== 'sha256';
    if (filter.value === 'pending') return !resolved(candidate.candidate_id);
    return true;
  });
  if (!filtered.some((candidate) => candidate.candidate_id === activeId)) activeId = filtered[0]?.candidate_id ?? '';
  renderChips(); renderActive();
}

function renderChips(): void {
  const container = $('#candidate-chips') as HTMLElement;
  container.innerHTML = filtered.map((candidate, index) =>
    `<button type="button" class="candidate-chip ${candidate.candidate_id === activeId ? 'active' : ''} ${resolved(candidate.candidate_id) ? 'resolved' : ''} ${candidate.cross_label === 'true' ? 'conflict' : ''}" data-id="${candidate.candidate_id}" title="Candidate ${index + 1}">${index + 1}</button>`,
  ).join('');
  container.querySelectorAll<HTMLButtonElement>('[data-id]').forEach((button) => button.addEventListener('click', () => {
    activeId = button.dataset.id ?? ''; renderChips(); renderActive();
  }));
}

function setImage(side: 'left' | 'right', imageId: string, path: string, label: string): void {
  setText(`#${side}-label`, labelNames[label] ?? label);
  setText(`#${side}-filename`, filename(path));
  setText(`#${side}-image-id`, imageId);
  const image = $(`#${side}-image`) as HTMLImageElement;
  image.classList.remove('loaded');
  image.src = `/api/image/${imageId}?w=1200`;
  image.alt = `${side === 'left' ? 'Image A' : 'Image B'}, labelled ${labelNames[label] ?? label}`;
  image.onload = () => image.classList.add('loaded');
  ($(`#${side}-original`) as HTMLAnchorElement).href = `/api/image/${imageId}?original=1`;
}

function renderActive(): void {
  const candidate = candidates.find((row) => row.candidate_id === activeId);
  if (!candidate) return;
  const index = filtered.findIndex((row) => row.candidate_id === activeId);
  setText('#candidate-position', `Candidate ${index + 1} of ${filtered.length}`);
  setText('#candidate-id', candidate.candidate_id);
  setText('#hash-badge', candidate.hash_type === 'sha256' ? 'Exact · SHA-256' : `Near · dHash ${candidate.hamming_distance}`);
  setText('#distance-marker', candidate.hash_type === 'sha256' ? 'identical bytes' : `distance ${candidate.hamming_distance}`);
  ($('#cross-label-badge') as HTMLElement).hidden = candidate.cross_label !== 'true';
  ($('#cross-label-callout') as HTMLElement).hidden = candidate.cross_label !== 'true';
  setImage('left', candidate.left_image_id, candidate.left_path, candidate.left_label);
  setImage('right', candidate.right_image_id, candidate.right_path, candidate.right_label);
  if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    animate('.evidence-pane', { opacity: [0.62, 1], scale: [0.995, 1] }, { duration: 0.22 });
  }
  const decision = session.duplicateDecisions[candidate.candidate_id];
  statusGroup.value = decision?.review_status ?? '';
  notes.value = decision?.review_notes ?? '';
  setText('#duplicate-validation', '');
  renderProgress();
}

function renderProgress(): void {
  const count = candidates.filter((candidate) => resolved(candidate.candidate_id)).length;
  const percent = Math.round((count / candidates.length) * 100);
  setText('#resolved-count', String(count)); setText('#resolved-percent', String(percent));
  ($('#duplicate-progress') as WaProgress).value = percent;
}

function navigate(offset: number): void {
  if (!filtered.length) return;
  const index = Math.max(0, filtered.findIndex((candidate) => candidate.candidate_id === activeId));
  activeId = filtered[Math.min(filtered.length - 1, Math.max(0, index + offset))].candidate_id;
  renderChips(); renderActive();
}

function save(advance: boolean): void {
  const status = statusGroup.value;
  if (!status) { setText('#duplicate-validation', 'Select a duplicate decision before saving.'); return; }
  session.duplicateDecisions[activeId] = { review_status: status, review_notes: notes.value.trim(), updated_at: new Date().toISOString() };
  saveSession(session); showToast('Duplicate decision saved');
  if (advance) {
    if (filter.value === 'pending') applyFilter(); else { renderProgress(); navigate(1); }
  } else { applyFilter(); }
}

filter.addEventListener('change', applyFilter);
$('#previous-pair')?.addEventListener('click', () => navigate(-1));
$('#next-pair')?.addEventListener('click', () => navigate(1));
function openInspection(startIndex: number): void {
  const candidate = candidates.find((row) => row.candidate_id === activeId);
  if (!candidate) return;
  const lightbox = new PhotoSwipe({
    dataSource: [
      { src: `/api/image/${candidate.left_image_id}?original=1`, width: candidate.left_width, height: candidate.left_height, alt: `Image A: ${filename(candidate.left_path)}` },
      { src: `/api/image/${candidate.right_image_id}?original=1`, width: candidate.right_width, height: candidate.right_height, alt: `Image B: ${filename(candidate.right_path)}` },
    ],
    index: startIndex,
    bgOpacity: 0.95,
    wheelToZoom: true,
    maxZoomLevel: 4,
  });
  lightbox.init();
}
(['left', 'right'] as const).forEach((side, index) => {
  const image = $(`#${side}-image`) as HTMLImageElement;
  image.addEventListener('click', () => openInspection(index));
  image.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') openInspection(index);
  });
});
form.addEventListener('submit', (event) => { event.preventDefault(); save(false); });
$('#save-next-pair')?.addEventListener('click', () => save(true));
$('#export-duplicates')?.addEventListener('click', () => {
  const date = new Date().toISOString().slice(0, 10);
  downloadText(`duplicate_candidates_reviewed_${date}.csv`, exportDuplicateCsv(candidates, session));
  showToast('Duplicate review CSV exported');
});

applyFilter();
