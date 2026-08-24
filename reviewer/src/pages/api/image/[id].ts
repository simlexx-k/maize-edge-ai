import { existsSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';

import type { APIRoute } from 'astro';
import sharp from 'sharp';

import { projectRoot, resolveSourcePath } from '../../../lib/data';

const MIME_TYPES: Record<string, string> = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.webp': 'image/webp',
};

export const GET: APIRoute = async ({ params, url }) => {
  const imageId = params.id ?? '';
  const sourcePath = resolveSourcePath(imageId);
  if (!sourcePath || !existsSync(sourcePath)) {
    return new Response('Image is not present in the audited manifest', { status: 404 });
  }

  if (url.searchParams.get('original') === '1') {
    const extension = extname(sourcePath).toLowerCase();
    return new Response(readFileSync(sourcePath), {
      headers: {
        'Content-Type': MIME_TYPES[extension] ?? 'application/octet-stream',
        'Content-Length': String(statSync(sourcePath).size),
        'Cache-Control': 'private, max-age=3600',
        'X-Content-Type-Options': 'nosniff',
      },
    });
  }

  const requestedWidth = Number(url.searchParams.get('w') ?? 960);
  const width = Math.min(1600, Math.max(240, Number.isFinite(requestedWidth) ? requestedWidth : 960));
  const cacheDirectory = join(projectRoot, 'reviewer/.cache/previews');
  const cachePath = join(cacheDirectory, `${imageId}-${width}.webp`);
  mkdirSync(cacheDirectory, { recursive: true });

  let preview: Buffer;
  if (existsSync(cachePath)) {
    preview = readFileSync(cachePath);
  } else {
    preview = await sharp(sourcePath)
      .rotate()
      .resize({ width, height: width, fit: 'inside', withoutEnlargement: true })
      .webp({ quality: 82, effort: 4 })
      .toFile(cachePath)
      .then(() => readFileSync(cachePath));
  }

  return new Response(new Uint8Array(preview), {
    headers: {
      'Content-Type': 'image/webp',
      'Content-Length': String(preview.length),
      'Cache-Control': 'private, max-age=86400',
      'X-Content-Type-Options': 'nosniff',
    },
  });
};
