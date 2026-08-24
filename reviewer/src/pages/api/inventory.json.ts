import type { APIRoute } from 'astro';

import { getInventory } from '../../lib/data';

export const GET: APIRoute = () => {
  const rows = getInventory().map((row) => ({
    image_id: row.image_id,
    dataset: row.dataset,
    domain: row.domain,
    source_split: row.source_split,
    source_path: row.source_path,
    original_label: row.original_label,
    normalized_label: row.normalized_label,
    mapping_status: row.mapping_status,
    width: Number(row.width),
    height: Number(row.height),
    file_format: row.file_format,
    file_size_bytes: Number(row.file_size_bytes),
    parent_image_id: row.parent_image_id,
    exact_duplicate_group: row.exact_duplicate_group,
    near_duplicate_group: row.near_duplicate_group,
    review_status: row.review_status,
    usable: row.usable,
  }));
  return Response.json(rows, {
    headers: {
      'Cache-Control': 'private, max-age=60',
      'X-Content-Type-Options': 'nosniff',
    },
  });
};
