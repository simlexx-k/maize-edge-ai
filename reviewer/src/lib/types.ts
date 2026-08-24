export type InventoryRow = {
  image_id: string;
  dataset: string;
  dataset_version: string;
  domain: string;
  source_split: string;
  source_path: string;
  parent_image_id: string;
  group_source: string;
  original_label: string;
  normalized_label: string;
  mapping_status: string;
  width: string;
  height: string;
  mode: string;
  file_format: string;
  file_size_bytes: string;
  sha256: string;
  dhash: string;
  exact_duplicate_group: string;
  near_duplicate_group: string;
  review_status: string;
  usable: string;
  exclusion_reason: string;
  notes: string;
  split?: string;
};

export type ReviewQueueRow = {
  image_id: string;
  source_path: string;
  original_label: string;
  proposed_normalized_label: string;
  mapping_status: string;
  image_quality_review: string;
  disease_label_review: string;
  usable_decision: string;
  reviewer: string;
  review_notes: string;
};

export type DuplicateRow = {
  candidate_id: string;
  left_image_id: string;
  right_image_id: string;
  left_dataset: string;
  right_dataset: string;
  left_label: string;
  right_label: string;
  left_path: string;
  right_path: string;
  hash_type: string;
  hamming_distance: string;
  cross_dataset: string;
  cross_label: string;
  review_status: string;
  review_notes: string;
};

export type SplitSummary = {
  status: string;
  seed: number;
  blockers: string[];
  counts: Array<{ split: string; normalized_label: string; images: number }>;
};

export type DatasetSummary = {
  total_images: number;
  unreadable_images: number;
  unresolved_group_images: number;
  class_counts: Array<{ dataset: string; normalized_label: string; images: number }>;
};

export type DuplicateSummary = {
  duplicate_candidates: number;
  cross_label_candidates: number;
  cross_dataset_candidates: number;
  exact_duplicate_groups: number;
  near_duplicate_candidates: number;
};
