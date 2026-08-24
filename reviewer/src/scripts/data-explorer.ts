import Fuse from 'fuse.js';
import { animate, stagger } from 'motion';
import PhotoSwipe from 'photoswipe';
import 'photoswipe/style.css';
import { TabulatorFull as Tabulator, type CellComponent, type RowComponent } from 'tabulator-tables';
import 'tabulator-tables/dist/css/tabulator.min.css';

import { escapeCsv } from '../lib/csv';
import './components';
import { downloadText, showToast } from './storage';

type InventoryItem = {
  image_id: string; dataset: string; domain: string; source_split: string; source_path: string;
  original_label: string; normalized_label: string; mapping_status: string; width: number; height: number;
  file_format: string; file_size_bytes: number; parent_image_id: string; exact_duplicate_group: string;
  near_duplicate_group: string; review_status: string; usable: string;
};

type WaValueControl = HTMLElement & { value: string };
type WaTabEvent = CustomEvent<{ name: string }>;

const $ = <T extends Element>(selector: string) => document.querySelector<T>(selector);
const results = $('#inventory-results') as HTMLElement;
const search = $('#data-search') as WaValueControl;
const datasetFilter = $('#data-dataset') as WaValueControl;
const labelFilter = $('#data-label') as WaValueControl;
const duplicateFilter = $('#data-duplicates') as WaValueControl;
const pageSizeSelect = $('#page-size') as WaValueControl;
const viewActions = document.querySelector<HTMLElement>('.view-actions');
let inventory: InventoryItem[] = [];
let filtered: InventoryItem[] = [];
let inventorySearch: Fuse<InventoryItem> | undefined;
let table: Tabulator | undefined;
let activeView = 'specimens';
let page = 1;

const labelNames: Record<string, string> = { rust: 'Rust', gray_leaf_spot: 'Gray leaf spot', leaf_blight: 'Leaf blight', healthy: 'Healthy' };
const datasetNames: Record<string, string> = { plantvillage: 'PlantVillage', plantdoc: 'Cropped-PlantDoc' };
const filename = (path: string) => path.split('/').at(-1) ?? path;
const escapeHtml = (value: string) => value.replace(/[&<>'"]/g, (c) => ({ '&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;' })[c] ?? c);
const size = (bytes: number) => bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
const isDuplicate = (item: InventoryItem) => Boolean(item.exact_duplicate_group || item.near_duplicate_group);

function applyFilters(): void {
  const query = search.value.trim().toLowerCase();
  const fuzzyMatches = query && inventorySearch
    ? new Set(inventorySearch.search(query).map((result) => result.item.image_id))
    : undefined;
  filtered = inventory.filter((item) => {
    if (datasetFilter.value !== 'all' && item.dataset !== datasetFilter.value) return false;
    if (labelFilter.value !== 'all' && item.normalized_label !== labelFilter.value) return false;
    if (duplicateFilter.value === 'flagged' && !isDuplicate(item)) return false;
    if (duplicateFilter.value === 'clean' && isDuplicate(item)) return false;
    if (fuzzyMatches && !fuzzyMatches.has(item.image_id)) return false;
    return true;
  });
  page = 1;
  renderGrid();
  updateTable();
}

function renderGrid(): void {
  const perPage = Number(pageSizeSelect.value);
  const pages = Math.max(1, Math.ceil(filtered.length / perPage));
  page = Math.min(page, pages);
  const visible = filtered.slice((page - 1) * perPage, page * perPage);
  $('#result-count')!.textContent = `${filtered.length.toLocaleString()} image${filtered.length === 1 ? '' : 's'}`;
  $('#result-context')!.textContent = activeView === 'records'
    ? 'Virtualised evidence table · source records remain unchanged'
    : `Page ${page} of ${pages} · source records remain unchanged`;
  $('#table-row-count')!.textContent = `${filtered.length.toLocaleString()} rows`;
  results.innerHTML = visible.map((item) => `<button class="inventory-card" type="button" data-id="${item.image_id}">
    <span class="inventory-image"><img src="/api/image/${item.image_id}?w=520" loading="lazy" alt="${escapeHtml(labelNames[item.normalized_label] ?? item.normalized_label)} sample" /><span class="domain-tag">${escapeHtml(datasetNames[item.dataset] ?? item.dataset)}</span>${isDuplicate(item) ? '<span class="duplicate-tag" title="Duplicate candidate">!</span>' : ''}</span>
    <span class="inventory-copy"><h3>${escapeHtml(filename(item.source_path))}</h3><span>${escapeHtml(labelNames[item.normalized_label] ?? item.normalized_label)}</span><span class="inventory-meta"><b>${item.width.toLocaleString()} × ${item.height.toLocaleString()}</b><small>${size(item.file_size_bytes)}</small></span></span>
  </button>`).join('');
  results.querySelectorAll<HTMLButtonElement>('[data-id]').forEach((button) => button.addEventListener('click', () => openDialog(button.dataset.id ?? '')));
  if (activeView === 'specimens' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    animate('.inventory-card', { opacity: [0, 1], y: [8, 0] }, { delay: stagger(0.018), duration: 0.24 });
  }
  renderPagination(pages);
}

function renderPagination(pages: number): void {
  const pagination = $('#pagination') as HTMLElement;
  const values: Array<number | string> = [];
  for (let value = 1; value <= pages; value += 1) {
    if (value === 1 || value === pages || Math.abs(value - page) <= 2) values.push(value);
    else if (values.at(-1) !== '…') values.push('…');
  }
  pagination.innerHTML = `<button class="page-button" data-page="${page - 1}" ${page === 1 ? 'disabled' : ''} aria-label="Previous page">←</button>${values.map((value) => value === '…' ? '<span>…</span>' : `<button class="page-button ${value === page ? 'active' : ''}" data-page="${value}" ${value === page ? 'aria-current="page"' : ''}>${value}</button>`).join('')}<button class="page-button" data-page="${page + 1}" ${page === pages ? 'disabled' : ''} aria-label="Next page">→</button>`;
  pagination.querySelectorAll<HTMLButtonElement>('[data-page]').forEach((button) => button.addEventListener('click', () => {
    page = Number(button.dataset.page); renderGrid(); window.scrollTo({ top: results.offsetTop - 120, behavior: 'smooth' });
  }));
}

function tableItem(cell: CellComponent): InventoryItem {
  return cell.getRow().getData() as InventoryItem;
}

function ensureTable(): void {
  if (table) {
    table.redraw(true);
    return;
  }
  table = new Tabulator('#inventory-table', {
    data: filtered,
    index: 'image_id',
    height: 'min(70vh, 720px)',
    layout: 'fitColumns',
    responsiveLayout: 'collapse',
    responsiveLayoutCollapseStartOpen: false,
    pagination: true,
    paginationMode: 'local',
    paginationSize: 25,
    paginationSizeSelector: [25, 50, 100, 250],
    paginationCounter: 'rows',
    movableColumns: true,
    placeholder: 'No audited records match these filters.',
    initialSort: [{ column: 'dataset', dir: 'asc' }, { column: 'normalized_label', dir: 'asc' }],
    columns: [
      {
        title: 'Image', field: 'image_id', width: 70, minWidth: 62, headerSort: false, responsive: 0,
        formatter: (cell: CellComponent) => `<img class="table-thumb" src="/api/image/${encodeURIComponent(String(cell.getValue()))}?w=120" loading="lazy" alt="" />`,
      },
      {
        title: 'Source file', field: 'source_path', minWidth: 190, widthGrow: 2.1, responsive: 0, headerFilter: 'input', headerFilterPlaceholder: 'Filter filenames…',
        formatter: (cell: CellComponent) => `<span class="table-file" title="${escapeHtml(String(cell.getValue()))}">${escapeHtml(filename(String(cell.getValue())))}</span>`,
      },
      {
        title: 'Dataset', field: 'dataset', width: 138, minWidth: 120, responsive: 1, headerFilter: 'list',
        headerFilterParams: { values: { plantvillage: 'PlantVillage', plantdoc: 'Cropped-PlantDoc' }, clearable: true },
        formatter: (cell: CellComponent) => escapeHtml(datasetNames[String(cell.getValue())] ?? String(cell.getValue())),
      },
      {
        title: 'Label', field: 'normalized_label', width: 145, minWidth: 125, responsive: 1, headerFilter: 'list',
        headerFilterParams: { values: { rust: 'Rust', gray_leaf_spot: 'Gray leaf spot', leaf_blight: 'Leaf blight', healthy: 'Healthy' }, clearable: true },
        formatter: (cell: CellComponent) => `<span class="table-label">${escapeHtml(labelNames[String(cell.getValue())] ?? String(cell.getValue()))}</span>`,
      },
      {
        title: 'Dimensions', field: 'width', width: 116, minWidth: 105, hozAlign: 'right', responsive: 3,
        formatter: (cell: CellComponent) => { const item = tableItem(cell); return `${item.width.toLocaleString()} × ${item.height.toLocaleString()}`; },
      },
      { title: 'Source split', field: 'source_split', width: 130, minWidth: 110, responsive: 4, headerFilter: 'input' },
      { title: 'Mapping', field: 'mapping_status', width: 126, minWidth: 105, responsive: 5, headerFilter: 'input' },
      {
        title: 'Duplicate', field: 'exact_duplicate_group', width: 105, minWidth: 92, responsive: 2, hozAlign: 'center', headerSort: false,
        formatter: (cell: CellComponent) => isDuplicate(tableItem(cell)) ? '<span class="table-duplicate">Flagged</span>' : '—',
      },
      { title: 'Image ID', field: 'image_id', minWidth: 210, visible: false, download: true },
      { title: 'Original label', field: 'original_label', minWidth: 180, visible: false, download: true },
      { title: 'Parent group', field: 'parent_image_id', minWidth: 180, visible: false, download: true },
    ],
  });
  table.on('rowClick', (_event: UIEvent, row: RowComponent) => openDialog((row.getData() as InventoryItem).image_id));
}

function updateTable(): void {
  if (table) void table.replaceData(filtered);
}

function openDialog(id: string): void {
  const item = inventory.find((candidate) => candidate.image_id === id); if (!item) return;
  ($('#image-dialog') as HTMLDialogElement).dataset.imageId = id;
  ($('#dialog-image') as HTMLImageElement).src = `/api/image/${id}?w=1400`;
  ($('#dialog-image') as HTMLImageElement).alt = `${labelNames[item.normalized_label] ?? item.normalized_label} image ${filename(item.source_path)}`;
  $('#dialog-title')!.textContent = filename(item.source_path);
  $('#dialog-dataset')!.textContent = datasetNames[item.dataset] ?? item.dataset;
  $('#dialog-label')!.textContent = labelNames[item.normalized_label] ?? item.normalized_label;
  ($('#dialog-duplicate') as HTMLElement).hidden = !isDuplicate(item);
  const fields: Array<[string, string]> = [
    ['Image ID', item.image_id], ['Original label', item.original_label], ['Source split', item.source_split],
    ['Dimensions', `${item.width.toLocaleString()} × ${item.height.toLocaleString()} px`], ['File', `${item.file_format} · ${size(item.file_size_bytes)}`],
    ['Mapping status', item.mapping_status], ['Parent / leaf group', item.parent_image_id], ['Source path', item.source_path],
  ];
  $('#dialog-metadata')!.innerHTML = fields.map(([label, value]) => `<div><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value || '—')}</dd></div>`).join('');
  $('#dialog-original')!.setAttribute('href', `/api/image/${id}?original=1`);
  ($('#image-dialog') as HTMLDialogElement).showModal();
}

[datasetFilter, labelFilter, duplicateFilter].forEach((control) => control.addEventListener('change', applyFilters));
pageSizeSelect.addEventListener('change', () => { page = 1; renderGrid(); });
search.addEventListener('input', applyFilters);
$('#reset-data-filters')?.addEventListener('click', () => { search.value = ''; datasetFilter.value = 'all'; labelFilter.value = 'all'; duplicateFilter.value = 'all'; applyFilters(); });
$('#inventory-views')?.addEventListener('wa-tab-show', (event) => {
  activeView = (event as WaTabEvent).detail.name;
  if (viewActions) viewActions.hidden = activeView === 'records';
  renderGrid();
  if (activeView === 'records') window.setTimeout(ensureTable, 0);
});
$('#dialog-close')?.addEventListener('click', () => ($('#image-dialog') as HTMLDialogElement).close());
$('#dialog-zoom')?.addEventListener('click', () => {
  const dialog = $('#image-dialog') as HTMLDialogElement;
  const item = inventory.find((candidate) => candidate.image_id === dialog.dataset.imageId);
  if (!item) return;
  dialog.close();
  const lightbox = new PhotoSwipe({
    dataSource: [{
      src: `/api/image/${item.image_id}?original=1`,
      width: item.width,
      height: item.height,
      alt: `${labelNames[item.normalized_label] ?? item.normalized_label}: ${filename(item.source_path)}`,
    }],
    bgOpacity: 0.95,
    wheelToZoom: true,
    maxZoomLevel: 4,
  });
  lightbox.init();
});
($('#image-dialog') as HTMLDialogElement).addEventListener('click', (event) => { if (event.target === $('#image-dialog')) ($('#image-dialog') as HTMLDialogElement).close(); });
$('#export-filtered')?.addEventListener('click', () => {
  const fields: Array<keyof InventoryItem> = ['image_id','dataset','domain','source_split','source_path','original_label','normalized_label','mapping_status','width','height','file_format','file_size_bytes','parent_image_id','exact_duplicate_group','near_duplicate_group','review_status','usable'];
  const csv = [fields.join(','), ...filtered.map((item) => fields.map((field) => escapeCsv(item[field])).join(','))].join('\r\n') + '\r\n';
  downloadText(`audited_inventory_filtered_${new Date().toISOString().slice(0, 10)}.csv`, csv); showToast(`Exported ${filtered.length.toLocaleString()} records`);
});

fetch('/api/inventory.json')
  .then((response) => { if (!response.ok) throw new Error('Inventory request failed'); return response.json(); })
  .then((data: InventoryItem[]) => {
    inventory = data;
    inventorySearch = new Fuse(data, {
      keys: ['image_id', 'source_path', 'original_label', 'normalized_label', 'parent_image_id'],
      threshold: 0.3,
      ignoreLocation: true,
    });
    filtered = data;
    ($('#inventory-loading') as HTMLElement).hidden = true;
    renderGrid();
  })
  .catch(() => { ($('#inventory-loading') as HTMLElement).innerHTML = '<strong>Could not load the audited inventory.</strong><small>Check that the app was started from the reviewer directory.</small>'; });
