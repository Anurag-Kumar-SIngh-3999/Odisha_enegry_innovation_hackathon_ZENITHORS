import { apiGet, apiUpload } from "./api";

export interface UploadPreview {
  filename: string;
  row_count: number;
  valid_count: number;
  invalid_count: number;
  duplicate_count: number;
  missing_values: Record<string, number>;
  issues: Array<{ row: number; reasons: string[] }>;
  issues_truncated: boolean;
  preview: Array<Record<string, string | number | null>>;
}

export interface UploadResult extends UploadPreview {
  import_id: number;
  imported_count: number;
  status: string;
  is_synthetic_demo: boolean;
}

export interface DatasetImport {
  id: number;
  filename: string;
  record_count: number;
  valid_count: number;
  invalid_count: number;
  status: string;
  created_at: string;
}

export const previewCsv = (file: File) =>
  apiUpload<UploadPreview>("/api/v1/uploads/preview", file);

export const importCsv = (file: File, isSyntheticDemo: boolean) =>
  apiUpload<UploadResult>("/api/v1/uploads", file, {
    is_synthetic_demo: String(isSyntheticDemo),
  });

export const getUploadHistory = () =>
  apiGet<DatasetImport[]>("/api/v1/uploads/history");
