import { existsSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

import type { APIRoute } from 'astro';

import { projectRoot } from '../../../lib/data';

const DOCUMENTS: Record<string, string> = {
  protocol: 'mscp/protocol.pdf',
  roadmap: 'mscp/roadmap.pdf',
};

export const GET: APIRoute = ({ params }) => {
  const documentName = params.name ?? '';
  const relativePath = DOCUMENTS[documentName];
  if (!relativePath) return new Response('Unknown document', { status: 404 });
  const documentPath = join(projectRoot, relativePath);
  if (!existsSync(documentPath)) return new Response('Document not found', { status: 404 });

  return new Response(readFileSync(documentPath), {
    headers: {
      'Content-Type': 'application/pdf',
      'Content-Length': String(statSync(documentPath).size),
      'Content-Disposition': `inline; filename="${documentName}.pdf"`,
      'Cache-Control': 'private, max-age=3600',
      'X-Content-Type-Options': 'nosniff',
    },
  });
};
