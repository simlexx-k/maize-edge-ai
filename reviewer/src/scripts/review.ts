import Fuse from 'fuse.js';
import { animate } from 'motion';
import PhotoSwipe from 'photoswipe';
import 'photoswipe/style.css';
import './components';

import type { ReviewQueueRow } from '../lib/types';
import {
  downloadText,
  exportReviewCsv,
  importReviewCsv,
  isComplete,
  loadSession,
  saveSession,
  showToast,
  type ImageDecision,
} from './storage';

type ReviewItem = ReviewQueueRow & {
  domain: string;
  source_split: string;
  width: number;
  height: number;
  file_size_bytes: number;
  parent_image_id: string;
  exact_duplicate_group: string;
  near_duplicate_group: string;
};

const dataElement = document.querySelector<HTMLScriptElement>('#review-data');
const items = JSON.parse(dataElement?.textContent ?? '[]') as ReviewItem[];
const reviewSearch = new Fuse(items, {
  keys: ['image_id', 'source_path', 'original_label', 'proposed_normalized_label', 'parent_image_id'],
  threshold: 0.3,
  ignoreLocation: true,
});
let session = loadSession();
let filteredItems: ReviewItem[] = [];
let activeId = '';

const $ = <T extends Element>(selector: string) => document.querySelector<T>(selector);
type WaValueControl = HTMLElement & { value: string | null; disabled: boolean; focus(options?: FocusOptions): void };
type WaProgress = HTMLElement & { value: number };
const reviewerInput = $('#reviewer-name') as WaValueControl;
const labelFilter = $('#filter-label') as WaValueControl;
const statusFilter = $('#filter-status') as WaValueControl;
const searchFilter = $('#filter-search') as WaValueControl;
const queueList = $('#queue-list') as HTMLElement;
const form = $('#decision-form') as HTMLFormElement;
const activeImage = $('#active-image') as HTMLImageElement;
const imageLoading = $('#image-loading') as HTMLElement;
const notes = $('#review-notes') as WaValueControl;
const qualityGroup = $('#quality-group') as WaValueControl;
const diseaseGroup = $('#disease-group') as WaValueControl;
const validation = $('#validation-message') as HTMLElement;

const labelNames: Record<string, string> = {
  gray_leaf_spot: 'Gray leaf spot',
  leaf_blight: 'Leaf blight',
  rust: 'Rust',
};

function filename(path: string): string {
  return path.split('/').at(-1) ?? path;
}

function formatBytes(value: number): string {
  if (!value) return '—';
  if (value < 1024 * 1024) return `${Math.round(value / 1024)} KB`;
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>'"]/g, (character) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;',
  })[character] ?? character);
}

function decisionFor(imageId: string): ImageDecision | undefined {
  return session.imageDecisions[imageId];
}

function isFlagged(decision?: ImageDecision): boolean {
  return decision?.disease_label_review === 'uncertain' ||
    decision?.disease_label_review === 'exclude' ||
    decision?.usable_decision === 'exclude';
}

function controlValue(control: WaValueControl): string {
  return control.value ?? '';
}

function applyFilters(): void {
  const query = controlValue(searchFilter).trim().toLowerCase();
  const fuzzyMatches = query
    ? new Set(reviewSearch.search(query).map((result) => result.item.image_id))
    : undefined;
  filteredItems = items.filter((item) => {
    const decision = decisionFor(item.image_id);
    if (controlValue(labelFilter) !== 'all' && item.proposed_normalized_label !== controlValue(labelFilter)) return false;
    if (controlValue(statusFilter) === 'pending' && isComplete(decision)) return false;
    if (controlValue(statusFilter) === 'reviewed' && !isComplete(decision)) return false;
    if (controlValue(statusFilter) === 'flagged' && !isFlagged(decision)) return false;
    if (fuzzyMatches && !fuzzyMatches.has(item.image_id)) return false;
    return true;
  });

  if (!filteredItems.some((item) => item.image_id === activeId)) {
    activeId = filteredItems[0]?.image_id ?? '';
  }
  renderQueue();
  renderActive();
}

function renderQueue(): void {
  $('#queue-count')!.textContent = `${filteredItems.length} image${filteredItems.length === 1 ? '' : 's'}`;
  $('#filtered-total')!.textContent = String(filteredItems.length);
  if (!filteredItems.length) {
    queueList.innerHTML = '<p class="queue-empty">No images match these filters.<br />Clear a filter to continue.</p>';
    return;
  }
  queueList.innerHTML = filteredItems.map((item) => {
    const decision = decisionFor(item.image_id);
    const state = isFlagged(decision) ? 'flagged' : isComplete(decision) ? 'complete' : '';
    return `<button class="queue-item ${item.image_id === activeId ? 'active' : ''}" type="button" data-image-id="${item.image_id}">
      <img class="queue-thumb" src="/api/image/${item.image_id}?w=240" loading="lazy" alt="" />
      <span class="queue-copy"><strong>${escapeHtml(filename(item.source_path))}</strong><span>${escapeHtml(labelNames[item.proposed_normalized_label] ?? item.proposed_normalized_label)}</span></span>
      <span class="queue-state ${state}" aria-label="${state || 'pending'}"></span>
    </button>`;
  }).join('');
  queueList.querySelectorAll<HTMLButtonElement>('[data-image-id]').forEach((button) => {
    button.addEventListener('click', () => {
      activeId = button.dataset.imageId ?? '';
      renderQueue();
      renderActive();
    });
  });
  queueList.querySelector('.queue-item.active')?.scrollIntoView({ block: 'nearest' });
}

function setText(selector: string, value: string): void {
  const element = $(selector);
  if (element) element.textContent = value;
}

function setRadio(name: string, value: string): void {
  const group = form.querySelector<WaValueControl>(`wa-radio-group[name="${name}"]`);
  if (group) group.value = value;
}

function renderActive(): void {
  const item = items.find((candidate) => candidate.image_id === activeId);
  if (!item) {
    form.querySelectorAll<WaValueControl>('wa-radio-group, wa-textarea, wa-button').forEach((control) => control.disabled = true);
    activeImage.removeAttribute('src');
    return;
  }
  form.querySelectorAll<WaValueControl>('wa-radio-group, wa-textarea, wa-button').forEach((control) => control.disabled = false);
  const position = filteredItems.findIndex((candidate) => candidate.image_id === activeId);
  setText('#active-position', String(position + 1));
  setText('#active-label', labelNames[item.proposed_normalized_label] ?? item.proposed_normalized_label);
  setText('#active-source-split', item.source_split.replace('official_', 'source '));
  setText('#active-filename', filename(item.source_path));
  setText('#active-id', item.image_id);
  setText('#active-dimensions', `${item.width.toLocaleString()} × ${item.height.toLocaleString()} px`);
  setText('#active-size', formatBytes(item.file_size_bytes));
  setText('#active-original-label', item.original_label);
  setText('#active-parent', item.parent_image_id.replace('pd_parent:', ''));
  const conflict = $('#active-conflict') as HTMLElement;
  conflict.hidden = !(item.exact_duplicate_group || item.near_duplicate_group);

  imageLoading.hidden = false;
  activeImage.classList.remove('loaded');
  activeImage.src = `/api/image/${item.image_id}?w=1200`;
  activeImage.alt = `${labelNames[item.proposed_normalized_label] ?? item.proposed_normalized_label} candidate, ${filename(item.source_path)}`;
  ($('#open-original') as HTMLAnchorElement).href = `/api/image/${item.image_id}?original=1`;

  const decision = decisionFor(item.image_id);
  setRadio('quality', decision?.image_quality_review ?? '');
  setRadio('disease', decision?.disease_label_review ?? '');
  setRadio('usable', decision?.usable_decision ?? '');
  notes.value = decision?.review_notes ?? '';
  setText('#decision-state', isComplete(decision) ? (isFlagged(decision) ? 'Reviewed · flagged' : 'Reviewed') : 'Pending');
  validation.textContent = '';
  renderProgress();
  if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    animate('.image-metadata', { opacity: [0.55, 1], y: [4, 0] }, { duration: 0.2 });
  }
}

function renderProgress(): void {
  const complete = items.filter((item) => isComplete(decisionFor(item.image_id))).length;
  const percentage = (complete / items.length) * 100;
  setText('#toolbar-reviewed', String(complete));
  ($('#toolbar-progress-bar') as WaProgress).value = percentage;
}

function selected(name: string): string {
  return form.querySelector<WaValueControl>(`wa-radio-group[name="${name}"]`)?.value ?? '';
}

function saveCurrent(advance: boolean): boolean {
  const item = items.find((candidate) => candidate.image_id === activeId);
  if (!item) return false;
  const quality = selected('quality');
  const disease = selected('disease');
  const usable = selected('usable');
  if (!controlValue(reviewerInput).trim()) {
    validation.textContent = 'Enter a reviewer identity or role before saving.';
    reviewerInput.focus();
    return false;
  }
  if (!quality || !disease || !usable) {
    validation.textContent = 'Complete image quality, disease label, and dataset decision.';
    return false;
  }
  if ((disease === 'uncertain' || disease === 'exclude') && usable !== 'exclude') {
    validation.textContent = 'Uncertain or excluded disease evidence must be excluded from the benchmark.';
    return false;
  }
  session.reviewer = controlValue(reviewerInput).trim();
  session.imageDecisions[item.image_id] = {
    image_quality_review: quality,
    disease_label_review: disease,
    usable_decision: usable,
    reviewer: session.reviewer,
    review_notes: controlValue(notes).trim(),
    updated_at: new Date().toISOString(),
  };
  saveSession(session);
  showToast(`Saved ${filename(item.source_path)}`);
  if (advance) {
    const nextIndex = filteredItems.findIndex((candidate) => candidate.image_id === activeId) + 1;
    // With "pending only", saving removes the item, so retain the same visible index.
    applyFilters();
    if (controlValue(statusFilter) !== 'pending' && filteredItems.length) {
      activeId = filteredItems[Math.min(nextIndex, filteredItems.length - 1)].image_id;
      renderQueue();
      renderActive();
    }
  } else {
    applyFilters();
  }
  return true;
}

function navigate(offset: number): void {
  if (!filteredItems.length) return;
  const currentIndex = Math.max(0, filteredItems.findIndex((item) => item.image_id === activeId));
  const nextIndex = Math.min(filteredItems.length - 1, Math.max(0, currentIndex + offset));
  activeId = filteredItems[nextIndex].image_id;
  renderQueue();
  renderActive();
}

activeImage.addEventListener('load', () => {
  imageLoading.hidden = true;
  activeImage.classList.add('loaded');
});
activeImage.addEventListener('error', () => {
  imageLoading.hidden = true;
  showToast('Could not load this source image');
});

[labelFilter, statusFilter].forEach((input) => input.addEventListener('change', applyFilters));
searchFilter.addEventListener('input', applyFilters);
$('#clear-filters')?.addEventListener('click', () => {
  labelFilter.value = 'all'; statusFilter.value = 'all'; searchFilter.value = ''; applyFilters();
});
reviewerInput.addEventListener('change', () => {
  session.reviewer = controlValue(reviewerInput).trim(); saveSession(session);
});
form.addEventListener('submit', (event) => { event.preventDefault(); saveCurrent(false); });
$('#save-next')?.addEventListener('click', () => saveCurrent(true));
$('#previous-image')?.addEventListener('click', () => navigate(-1));
$('#next-image')?.addEventListener('click', () => navigate(1));
$('#zoom-image')?.addEventListener('click', () => {
  const item = items.find((candidate) => candidate.image_id === activeId);
  if (!item) return;
  const lightbox = new PhotoSwipe({
    dataSource: [{
      src: `/api/image/${item.image_id}?original=1`,
      width: item.width,
      height: item.height,
      alt: `${labelNames[item.proposed_normalized_label] ?? item.proposed_normalized_label}: ${filename(item.source_path)}`,
    }],
    bgOpacity: 0.94,
    showHideAnimationType: 'zoom',
    wheelToZoom: true,
    maxZoomLevel: 4,
  });
  lightbox.init();
});

diseaseGroup.addEventListener('change', () => {
  if (controlValue(diseaseGroup) === 'uncertain' || controlValue(diseaseGroup) === 'exclude') setRadio('usable', 'exclude');
  else if (!selected('usable')) setRadio('usable', 'include');
});
qualityGroup.addEventListener('change', () => {
  if (['not_maize', 'diagram_or_non_photo', 'unusable'].includes(controlValue(qualityGroup))) setRadio('usable', 'exclude');
});

$('#export-review')?.addEventListener('click', () => {
  const date = new Date().toISOString().slice(0, 10);
  downloadText(`plantdoc_review_queue_${date}.csv`, exportReviewCsv(items, session));
  showToast('Review CSV exported');
});
$('#import-review')?.addEventListener('click', () => ($('#review-import') as HTMLInputElement).click());
$('#review-import')?.addEventListener('change', async (event) => {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  const count = importReviewCsv(await file.text(), session);
  session = loadSession();
  reviewerInput.value = session.reviewer;
  applyFilters();
  showToast(`Imported ${count} completed decision${count === 1 ? '' : 's'}`);
});

document.addEventListener('keydown', (event) => {
  const target = event.target as HTMLElement;
  if (target.matches('input[type="text"], input[type="search"], textarea, wa-input, wa-textarea')) return;
  const diseaseShortcuts: Record<string, string> = {
    '1': 'confirmed', '2': 'relabel:gray_leaf_spot', '3': 'relabel:leaf_blight',
    '4': 'relabel:rust', u: 'uncertain', x: 'exclude',
  };
  const key = event.key.toLowerCase();
  if (diseaseShortcuts[key]) {
    setRadio('disease', diseaseShortcuts[key]);
    setRadio('usable', ['uncertain', 'exclude'].includes(diseaseShortcuts[key]) ? 'exclude' : 'include');
  } else if (key === 'j') navigate(1);
  else if (key === 'k') navigate(-1);
  else if (key === 's') saveCurrent(true);
});

reviewerInput.value = session.reviewer;
applyFilters();
