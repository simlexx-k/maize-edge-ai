import { escapeCsv, parseCsv } from '../lib/csv';
import type { DuplicateRow, ReviewQueueRow } from '../lib/types';

export type ImageDecision = {
  image_quality_review: string;
  disease_label_review: string;
  usable_decision: string;
  review_notes: string;
  reviewer: string;
  updated_at: string;
};

export type DuplicateDecision = {
  review_status: string;
  review_notes: string;
  updated_at: string;
};

export type ReviewSession = {
  version: 1;
  reviewer: string;
  imageDecisions: Record<string, ImageDecision>;
  duplicateDecisions: Record<string, DuplicateDecision>;
  updatedAt: string;
};

const STORAGE_KEY = 'maize-evidence-review:v1';

export function emptySession(): ReviewSession {
  return {
    version: 1,
    reviewer: '',
    imageDecisions: {},
    duplicateDecisions: {},
    updatedAt: new Date().toISOString(),
  };
}

export function loadSession(): ReviewSession {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (!stored) return emptySession();
    const parsed = JSON.parse(stored) as Partial<ReviewSession>;
    return {
      ...emptySession(),
      ...parsed,
      imageDecisions: parsed.imageDecisions ?? {},
      duplicateDecisions: parsed.duplicateDecisions ?? {},
    };
  } catch {
    return emptySession();
  }
}

export function saveSession(session: ReviewSession): void {
  session.updatedAt = new Date().toISOString();
  localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  window.dispatchEvent(new CustomEvent('maize-review-updated', { detail: session }));
}

export function isComplete(decision?: ImageDecision): boolean {
  return Boolean(
    decision &&
      decision.image_quality_review &&
      decision.image_quality_review !== 'pending' &&
      decision.disease_label_review &&
      decision.disease_label_review !== 'pending' &&
      decision.usable_decision &&
      decision.usable_decision !== 'pending',
  );
}

export function showToast(message: string): void {
  const toast = document.querySelector<HTMLElement>('#global-toast');
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add('visible');
  window.setTimeout(() => toast.classList.remove('visible'), 2600);
}

export function downloadText(filename: string, content: string, type = 'text/csv;charset=utf-8'): void {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function exportReviewCsv(queue: ReviewQueueRow[], session: ReviewSession): string {
  const fields: Array<keyof ReviewQueueRow> = [
    'image_id',
    'source_path',
    'original_label',
    'proposed_normalized_label',
    'mapping_status',
    'image_quality_review',
    'disease_label_review',
    'usable_decision',
    'reviewer',
    'review_notes',
  ];
  const lines = [fields.join(',')];
  for (const original of queue) {
    const decision = session.imageDecisions[original.image_id];
    const merged = {
      ...original,
      ...(decision
        ? {
            image_quality_review: decision.image_quality_review,
            disease_label_review: decision.disease_label_review,
            usable_decision: decision.usable_decision,
            reviewer: decision.reviewer || session.reviewer,
            review_notes: decision.review_notes,
          }
        : {}),
    };
    lines.push(fields.map((field) => escapeCsv(merged[field])).join(','));
  }
  return `${lines.join('\r\n')}\r\n`;
}

export function importReviewCsv(content: string, session: ReviewSession): number {
  const rows = parseCsv<ReviewQueueRow>(content);
  let imported = 0;
  for (const row of rows) {
    if (!row.image_id || row.disease_label_review === 'pending') continue;
    session.imageDecisions[row.image_id] = {
      image_quality_review: row.image_quality_review,
      disease_label_review: row.disease_label_review,
      usable_decision: row.usable_decision,
      reviewer: row.reviewer,
      review_notes: row.review_notes,
      updated_at: new Date().toISOString(),
    };
    if (!session.reviewer && row.reviewer) session.reviewer = row.reviewer;
    imported += 1;
  }
  saveSession(session);
  return imported;
}

export function exportDuplicateCsv(candidates: DuplicateRow[], session: ReviewSession): string {
  const fields: Array<keyof DuplicateRow> = [
    'candidate_id', 'left_image_id', 'right_image_id', 'left_dataset', 'right_dataset',
    'left_label', 'right_label', 'left_path', 'right_path', 'hash_type', 'hamming_distance',
    'cross_dataset', 'cross_label', 'review_status', 'review_notes',
  ];
  const lines = [fields.join(',')];
  for (const original of candidates) {
    const decision = session.duplicateDecisions[original.candidate_id];
    const merged = decision
      ? { ...original, review_status: decision.review_status, review_notes: decision.review_notes }
      : original;
    lines.push(fields.map((field) => escapeCsv(merged[field])).join(','));
  }
  return `${lines.join('\r\n')}\r\n`;
}
