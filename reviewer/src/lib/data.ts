import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { parseCsv } from './csv';
import type {
  DatasetSummary,
  DuplicateRow,
  DuplicateSummary,
  InventoryRow,
  ReviewQueueRow,
  SplitSummary,
} from './types';

function locateProjectRoot(): string {
  const configured = process.env.MAIZE_PROJECT_ROOT;
  if (configured && existsSync(join(configured, 'pyproject.toml'))) return resolve(configured);

  let candidate = process.cwd();
  while (dirname(candidate) !== candidate) {
    if (existsSync(join(candidate, 'pyproject.toml'))) return candidate;
    candidate = dirname(candidate);
  }

  // The source-relative fallback also works during Astro's development transform.
  candidate = resolve(dirname(fileURLToPath(import.meta.url)), '../../../..');
  if (existsSync(join(candidate, 'pyproject.toml'))) return candidate;
  throw new Error('Could not locate the maize-edge-ai project root');
}

export const projectRoot = locateProjectRoot();

function readProjectText(relativePath: string): string {
  return readFileSync(join(projectRoot, relativePath), 'utf8');
}

function readJson<T>(relativePath: string): T {
  return JSON.parse(readProjectText(relativePath)) as T;
}

let inventoryCache: InventoryRow[] | undefined;
let reviewCache: ReviewQueueRow[] | undefined;
let duplicateCache: DuplicateRow[] | undefined;

export function getInventory(): InventoryRow[] {
  inventoryCache ??= parseCsv<InventoryRow>(
    readProjectText('data/manifests/audited_inventory.csv'),
  );
  return inventoryCache;
}

export function getReviewQueue(): ReviewQueueRow[] {
  reviewCache ??= parseCsv<ReviewQueueRow>(
    readProjectText('data/manifests/plantdoc_review_queue.csv'),
  );
  return reviewCache;
}

export function getDuplicateCandidates(): DuplicateRow[] {
  duplicateCache ??= parseCsv<DuplicateRow>(
    readProjectText('data/manifests/duplicate_candidates.csv'),
  );
  return duplicateCache;
}

export function getDatasetSummary(): DatasetSummary {
  return readJson<DatasetSummary>('data/manifests/dataset_summary.json');
}

export function getDuplicateSummary(): DuplicateSummary {
  return readJson<DuplicateSummary>('data/manifests/duplicate_summary.json');
}

export function getSplitSummary(): SplitSummary {
  return readJson<SplitSummary>('data/splits/draft/split_summary.json');
}

export function getInventoryById(): Map<string, InventoryRow> {
  return new Map(getInventory().map((row) => [row.image_id, row]));
}

export function resolveSourcePath(imageId: string): string | undefined {
  const row = getInventoryById().get(imageId);
  if (!row) return undefined;
  const absolutePath = resolve(projectRoot, row.source_path);
  const rawRoot = resolve(projectRoot, 'data/raw');
  if (!absolutePath.startsWith(`${rawRoot}/`)) return undefined;
  return absolutePath;
}
